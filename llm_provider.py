"""Multi-provider LLM & Embedding layer for MissDesk.

Primary Cloud LLM:       gemini-helium (verified via authenticated SDK model discovery)
Alternative Cloud LLM:   gemini-4-hydrogen, gemini-3.8-flash, gemini-3.6-flash
Primary Cloud Embedding: gemini-embedding-2 (asymmetric retrieval instructions, independent Content vectors)
Local Offline Fallback:  llama3.2:3b (llama-server) + BAAI/bge-small-en-v1.5

Governance & Reliability:
- Uses official `google-genai` SDK; never exposes API keys in logs, telemetry, or responses.
- Never silently substitutes models during controlled benchmarking (`strict_model=True`).
- Reports unknown pricing explicitly as None/"unknown" rather than fabricating $0.00.
- Supports content-hash SQLite caching, exponential backoff with jitter, and independent vector validation.
"""
import hashlib
import json
import os
import random
import sqlite3
import time
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

import config

GEMINI_PRIMARY_MODEL = os.getenv("GEMINI_PRIMARY_MODEL", "gemini-helium").strip()
GEMINI_FALLBACK_MODELS = [
    m.strip()
    for m in os.getenv("GEMINI_FALLBACK_MODELS", "gemini-4-hydrogen,gemini-3.8-flash,gemini-3.6-flash").split(",")
    if m.strip()
]
GEMINI_EMBEDDING_MODEL = os.getenv("GEMINI_EMBEDDING_MODEL", "gemini-embedding-2").strip()
GEMINI_EMBEDDING_DIM = int(os.getenv("GEMINI_EMBEDDING_DIM", "768"))
LLM_PROVIDER_MODE = os.getenv("MISSDESK_LLM_PROVIDER", "auto").strip().lower()
EMBEDDING_PROVIDER_MODE = os.getenv("MISSDESK_EMBEDDING_PROVIDER", "auto").strip().lower()

EMBEDDING_CACHE_DB = config.BASE_DIR / "data" / "rag_index" / "gemini_embedding_cache.sqlite"

# Official standard list-price estimates (USD per 1M tokens, verified 2026-12-20).
# Free-tier actual billed cost may be $0.00; unknown models return None (never silently $0.00).
PRICING_UPDATED_AT = "2026-12-20"
ESTIMATED_PRICING_PER_1M: Dict[str, Dict[str, float]] = {
    "gemini-helium": {"input": 1.50, "output": 7.50},
    "gemini-4-hydrogen": {"input": 0.30, "output": 1.80},
    "gemini-3.8-flash": {"input": 0.30, "output": 2.50},
    "gemini-3.6-flash": {"input": 0.30, "output": 2.50},
    "gemini-embedding-2": {"input": 0.20, "output": 0.00},
    "gemini-embedding-2-batch": {"input": 0.10, "output": 0.00},
    "llama3.2:3b": {"input": 0.00, "output": 0.00},
}

_genai_client_cache: Optional[Tuple[str, Any]] = None
_verified_gemini_model: Optional[str] = None
_verified_embedding_ok: Optional[bool] = None
_last_telemetry: Dict[str, Any] = {
    "provider": "local_llama",
    "model": config.LLM_MODEL,
    "fallback_used": False,
    "input_tokens": 0,
    "output_tokens": 0,
    "thinking_tokens": 0,
    "total_tokens": 0,
    "estimated_cost_usd": 0.0,
    "pricing_known": True,
}


def get_gemini_api_key() -> str:
    return os.getenv("GEMINI_API_KEY", "").strip()


def is_gemini_configured() -> bool:
    return bool(get_gemini_api_key())


def _get_genai_client():
    """Reuse an authenticated Google Gen AI SDK client for lower latency."""
    global _genai_client_cache
    from google import genai

    key = get_gemini_api_key()
    if not key:
        raise RuntimeError("GEMINI_API_KEY is not configured.")
    key_fp = hashlib.sha256(key.encode("utf-8")).hexdigest()[:16]
    if _genai_client_cache is None or _genai_client_cache[0] != key_fp:
        _genai_client_cache = (key_fp, genai.Client(api_key=key))
    return _genai_client_cache[1]


def estimate_cost_usd(model: str, input_tokens: int, output_tokens: int = 0) -> Optional[float]:
    """Return estimated list-price USD, or None if pricing for `model` is unknown."""
    rates = ESTIMATED_PRICING_PER_1M.get(model)
    if rates is None:
        return None
    cost = (input_tokens / 1_000_000.0) * rates["input"] + (output_tokens / 1_000_000.0) * rates["output"]
    return round(cost, 6)


def estimate_indexing_and_eval_cost(
    chunk_count: int,
    avg_tokens_per_chunk: int = 240,
    eval_turns: int = 100,
    avg_input_tokens_per_turn: int = 2200,
    avg_output_tokens_per_turn: int = 260,
    llm_calls_per_turn: float = 1.6,
    llm_model: Optional[str] = None,
) -> Dict[str, Any]:
    """Estimate indexing (`gemini-embedding-2`) and multi-call evaluation cost before billable runs."""
    model = llm_model or GEMINI_PRIMARY_MODEL
    idx_tokens = chunk_count * avg_tokens_per_chunk
    idx_cost_std = estimate_cost_usd(GEMINI_EMBEDDING_MODEL, idx_tokens, 0)
    idx_cost_batch = estimate_cost_usd("gemini-embedding-2-batch", idx_tokens, 0)

    eval_in = int(eval_turns * avg_input_tokens_per_turn * llm_calls_per_turn)
    eval_out = int(eval_turns * avg_output_tokens_per_turn * llm_calls_per_turn)
    eval_embed_tokens = eval_turns * 45
    eval_llm_cost = estimate_cost_usd(model, eval_in, eval_out)
    eval_embed_cost = estimate_cost_usd(GEMINI_EMBEDDING_MODEL, eval_embed_tokens, 0)
    total_std = (
        round((idx_cost_std or 0.0) + (eval_llm_cost or 0.0) + (eval_embed_cost or 0.0), 6)
        if (idx_cost_std is not None and eval_llm_cost is not None and eval_embed_cost is not None)
        else None
    )
    return {
        "pricing_timestamp": PRICING_UPDATED_AT,
        "rates_per_1m_usd": {
            model: ESTIMATED_PRICING_PER_1M.get(model, "unknown"),
            GEMINI_EMBEDDING_MODEL: ESTIMATED_PRICING_PER_1M.get(GEMINI_EMBEDDING_MODEL, "unknown"),
        },
        "note": "Estimated list-price USD (Standard API). Free-tier billed cost may be $0.00; Batch embeddings are 50% lower.",
        "embedding_model": GEMINI_EMBEDDING_MODEL,
        "embedding_dim": GEMINI_EMBEDDING_DIM,
        "llm_model": model,
        "indexing": {
            "chunks": chunk_count,
            "estimated_tokens": idx_tokens,
            "estimated_standard_cost_usd": idx_cost_std,
            "estimated_batch_cost_usd": idx_cost_batch,
        },
        "evaluation": {
            "turns": eval_turns,
            "avg_llm_calls_per_turn": llm_calls_per_turn,
            "estimated_input_tokens": eval_in,
            "estimated_output_tokens": eval_out,
            "estimated_llm_cost_usd": eval_llm_cost,
            "estimated_query_embed_cost_usd": eval_embed_cost,
        },
        "total_estimated_standard_cost_usd": total_std,
    }


# ==============================================================================
# Gemini Embedding 2 — Asymmetric Retrieval Instructions & Independent Vectors
# ==============================================================================
def format_gemini_query(query: str) -> str:
    """Documented asymmetric query formatting for gemini-embedding-2."""
    return f"task: search result | query: {(query or '').strip()}"


def format_gemini_document(title: str, content: str) -> str:
    """Documented asymmetric document formatting for gemini-embedding-2."""
    t = (title or "University of St. Thomas").strip()
    c = (content or "").strip()
    return f"title: {t} | text: {c}"


def _init_embedding_cache(cache_db: Path = EMBEDDING_CACHE_DB) -> sqlite3.Connection:
    cache_db.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(cache_db)
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS embedding_cache (
            content_hash TEXT PRIMARY KEY,
            model TEXT NOT NULL,
            dim INTEGER NOT NULL,
            vector_blob BLOB NOT NULL,
            created_at REAL NOT NULL
        )
        """
    )
    return conn


def validate_embedding_matrix(
    mat: np.ndarray,
    expected_count: int,
    expected_dim: Optional[int] = None,
) -> Dict[str, Any]:
    """Validate count, dimensionality, finiteness, nonzero norms, and L2 unit normalization."""
    if mat.ndim != 2:
        raise ValueError(f"Expected 2D embedding matrix, got shape {mat.shape}.")
    if mat.shape[0] != expected_count:
        raise ValueError(f"Embedding count mismatch: requested {expected_count}, got {mat.shape[0]}.")
    if expected_dim and mat.shape[1] != expected_dim:
        raise ValueError(f"Embedding dimension mismatch: expected {expected_dim}, got {mat.shape[1]}.")
    if not np.isfinite(mat).all():
        raise ValueError("Non-finite (NaN/Inf) values detected in embedding matrix.")
    norms = np.linalg.norm(mat, axis=1)
    if not (norms > 1e-6).all():
        raise ValueError("Zero-norm vector detected in embedding matrix.")
    return {
        "count": int(mat.shape[0]),
        "dim": int(mat.shape[1]),
        "all_finite": True,
        "min_norm": round(float(norms.min()), 6),
        "max_norm": round(float(norms.max()), 6),
        "unit_normalized": bool(np.allclose(norms, 1.0, atol=1e-3)),
    }


def _build_independent_contents(formatted_texts: List[str]) -> List[Any]:
    """Wrap each formatted text in its own independent google.genai.types.Content object.

    Prevents the SDK from aggregating multiple documents into a single combined embedding vector.
    """
    from google.genai import types

    return [types.Content(parts=[types.Part.from_text(text=t)]) for t in formatted_texts]


def embed_texts_gemini(
    texts: List[str],
    mode: str = "document",
    titles: Optional[List[str]] = None,
    batch_size: int = 16,
    output_dimensionality: int = GEMINI_EMBEDDING_DIM,
    use_cache: bool = True,
    max_retries: int = 4,
    cache_db: Path = EMBEDDING_CACHE_DB,
) -> Tuple[np.ndarray, Dict[str, Any]]:
    """Embed texts independently with `gemini-embedding-2` using asymmetric retrieval instructions.

    - Uses `task: search result | query: {query}` for queries and `title: {title} | text: {content}` for docs.
    - Does NOT pass legacy `task_type` (incompatible with gemini-embedding-2).
    - Passes separate `types.Content` objects per item and validates 1:1 count, finiteness, and norms.
    - Uses SQLite content-hash caching and exponential backoff with jitter on rate limits.
    """
    from google.genai import types

    if not texts:
        return np.zeros((0, output_dimensionality), dtype="float32"), {"count": 0, "cache_hits": 0, "api_calls": 0}

    formatted: List[str] = []
    if mode == "query":
        formatted = [format_gemini_query(t) for t in texts]
    else:
        t_list = titles if (titles and len(titles) == len(texts)) else ["University of St. Thomas"] * len(texts)
        formatted = [format_gemini_document(ttl, txt) for ttl, txt in zip(t_list, texts)]

    hashes = [
        hashlib.sha256(f"{GEMINI_EMBEDDING_MODEL}|{output_dimensionality}|{f}".encode("utf-8")).hexdigest()
        for f in formatted
    ]

    vectors: List[Optional[np.ndarray]] = [None] * len(formatted)
    cache_hits = 0
    if use_cache:
        conn = _init_embedding_cache(cache_db)
        try:
            for idx, h in enumerate(hashes):
                row = conn.execute(
                    "SELECT vector_blob, dim FROM embedding_cache WHERE content_hash = ?",
                    (h,),
                ).fetchone()
                if row and int(row[1]) == output_dimensionality:
                    vectors[idx] = np.frombuffer(row[0], dtype="float32").copy()
                    cache_hits += 1
        finally:
            conn.close()

    missing_indices = [i for i, v in enumerate(vectors) if v is None]
    api_calls = 0
    retries_used = 0
    estimated_tokens = 0

    if missing_indices:
        client = _get_genai_client()
        for start in range(0, len(missing_indices), batch_size):
            batch_idx = missing_indices[start : start + batch_size]
            batch_formatted = [formatted[i] for i in batch_idx]
            estimated_tokens += sum(max(1, int(len(s.split()) * 1.3)) for s in batch_formatted)
            contents = _build_independent_contents(batch_formatted)
            cfg = types.EmbedContentConfig(output_dimensionality=output_dimensionality)

            resp = None
            for attempt in range(max_retries):
                try:
                    api_calls += 1
                    resp = client.models.embed_content(
                        model=GEMINI_EMBEDDING_MODEL,
                        contents=contents,
                        config=cfg,
                    )
                    break
                except Exception as exc:
                    retries_used += 1
                    if attempt >= max_retries - 1:
                        raise RuntimeError(f"gemini-embedding-2 batch failed after {max_retries} attempts: {type(exc).__name__}: {exc}") from exc
                    # Respect server-provided retryDelay on 429 RESOURCE_EXHAUSTED rate limits
                    err_s = str(exc)
                    m_delay = None
                    import re as _re
                    m_delay = _re.search(r"retry\s+in\s+(\d+(?:\.\d+)?)s", err_s, _re.I)
                    if m_delay:
                        backoff = min(65.0, float(m_delay.group(1)) + random.uniform(1.0, 2.5))
                    else:
                        backoff = (2.0 ** attempt) + random.uniform(0.3, 1.0)
                    time.sleep(backoff)

            embs = list(getattr(resp, "embeddings", []) or [])
            if len(embs) != len(batch_idx):
                raise RuntimeError(
                    f"gemini-embedding-2 returned {len(embs)} embeddings for {len(batch_idx)} independent documents."
                )

            to_cache: List[Tuple[str, str, int, bytes, float]] = []
            now = time.time()
            for orig_i, emb_obj in zip(batch_idx, embs):
                vec = np.asarray(list(emb_obj.values), dtype="float32")
                norm = float(np.linalg.norm(vec))
                if not np.isfinite(vec).all() or norm <= 1e-8:
                    raise ValueError(f"Invalid vector returned at index {orig_i} (norm={norm}).")
                vec = vec / norm
                vectors[orig_i] = vec
                to_cache.append((hashes[orig_i], GEMINI_EMBEDDING_MODEL, int(vec.shape[0]), vec.tobytes(), now))

            if use_cache and to_cache:
                conn = _init_embedding_cache(cache_db)
                try:
                    with conn:
                        conn.executemany(
                            "INSERT OR REPLACE INTO embedding_cache (content_hash, model, dim, vector_blob, created_at) VALUES (?, ?, ?, ?, ?)",
                            to_cache,
                        )
                finally:
                    conn.close()

    mat = np.vstack([v for v in vectors if v is not None]).astype("float32")
    val_report = validate_embedding_matrix(mat, expected_count=len(formatted), expected_dim=output_dimensionality)
    meta = {
        **val_report,
        "model": GEMINI_EMBEDDING_MODEL,
        "mode": mode,
        "cache_hits": cache_hits,
        "api_calls": api_calls,
        "retries": retries_used,
        "estimated_tokens": estimated_tokens,
        "estimated_cost_usd": estimate_cost_usd(GEMINI_EMBEDDING_MODEL, estimated_tokens, 0),
    }
    return mat, meta


def run_gemini_embedding_smoke_test() -> Dict[str, Any]:
    """Three-document semantic smoke test verifying 3 independent vectors and 3/3 top-1 retrieval."""
    if not is_gemini_configured():
        return {"passed": False, "skipped": True, "reason": "GEMINI_API_KEY not configured."}

    docs = [
        ("SEIS 633 Agentic AI", "SEIS 633 AGENTIC AI [3 Credits] Prerequisite: None. Covers autonomous AI agents and tool calling."),
        ("Graduate Transfer Credit Criteria", "Transfer coursework must be graded B- or above; Pass/Fail courses are not accepted for transfer."),
        ("Music Education Non-Degree Policy", "Up to 10 credits of graduate Music Education non-degree coursework may be applied toward the M.A. degree."),
    ]
    queries = [
        ("What are the prerequisites for SEIS 633 Agentic AI?", 0),
        ("Can pass/fail courses transfer to St. Thomas?", 1),
        ("How many Music Education non-degree credits apply to the MA degree?", 2),
    ]
    doc_mat, doc_meta = embed_texts_gemini(
        texts=[d[1] for d in docs],
        titles=[d[0] for d in docs],
        mode="document",
        use_cache=False,
    )
    q_mat, q_meta = embed_texts_gemini(
        texts=[q[0] for q in queries],
        mode="query",
        use_cache=False,
    )
    sims = q_mat @ doc_mat.T
    # Verify all 3 document vectors are genuinely distinct (pairwise cosine < 0.995)
    doc_sims = doc_mat @ doc_mat.T
    distinct = bool(doc_sims[0, 1] < 0.995 and doc_sims[0, 2] < 0.995 and doc_sims[1, 2] < 0.995)
    hits = []
    for qi, (_, exp_idx) in enumerate(queries):
        pred_idx = int(np.argmax(sims[qi]))
        hits.append({"query_idx": qi, "expected": exp_idx, "predicted": pred_idx, "top_score": round(float(sims[qi, pred_idx]), 4)})
    passed = distinct and all(h["expected"] == h["predicted"] for h in hits)
    return {
        "passed": passed,
        "skipped": False,
        "vectors_distinct": distinct,
        "doc_validation": doc_meta,
        "query_validation": q_meta,
        "retrieval_checks": hits,
    }


# ==============================================================================
# Authenticated Discovery & Unified Generation
# ==============================================================================
def verify_gemini_availability(run_probe: bool = False) -> Dict[str, Any]:
    """Authenticate with Google Gen AI SDK, list models, and optionally run a minimal inference probe."""
    global _verified_gemini_model, _verified_embedding_ok
    if not is_gemini_configured():
        return {
            "configured": False,
            "status": "not_configured",
            "active_llm_provider": "local_llama",
            "active_llm_model": config.LLM_MODEL,
            "active_embedding_provider": "local_bge",
            "active_embedding_model": "BAAI/bge-small-en-v1.5",
            "preferred_cloud_llm": GEMINI_PRIMARY_MODEL,
            "preferred_cloud_embedding": GEMINI_EMBEDDING_MODEL,
            "setup_url": "https://aistudio.google.com/apikey",
        }

    try:
        client = _get_genai_client()
        listed = [m.name.removeprefix("models/") for m in client.models.list() if getattr(m, "name", None)]
        listed_set = set(listed)
        candidates = [GEMINI_PRIMARY_MODEL] + [m for m in GEMINI_FALLBACK_MODELS if m != GEMINI_PRIMARY_MODEL]
        selected = next((c for c in candidates if c in listed_set), None)
        if not selected:
            selected = next(
                (m for m in listed if any(k in m for k in ("helium", "gemini-4-hydrogen", "gemini-3.8-flash", "gemini-3.6-flash"))),
                GEMINI_PRIMARY_MODEL,
            )
        emb_available = GEMINI_EMBEDDING_MODEL in listed_set or any("gemini-embedding-2" in m for m in listed)
        probe_ok = None
        probe_latency_ms = None
        if run_probe and selected:
            t0 = time.monotonic()
            resp = client.models.generate_content(model=selected, contents="Reply with OK.")
            probe_latency_ms = round((time.monotonic() - t0) * 1000.0, 1)
            probe_ok = bool((getattr(resp, "text", "") or "").strip())

        _verified_gemini_model = selected
        _verified_embedding_ok = emb_available
        return {
            "configured": True,
            "status": "connected",
            "selected_cloud_llm": selected,
            "primary_requested": GEMINI_PRIMARY_MODEL,
            "helium_available": GEMINI_PRIMARY_MODEL in listed_set,
            "embedding_2_available": emb_available,
            "models_discovered_count": len(listed),
            "probe_ok": probe_ok,
            "probe_latency_ms": probe_latency_ms,
        }
    except Exception as exc:
        return {
            "configured": True,
            "status": "unavailable",
            "error": f"{type(exc).__name__}: {exc}",
            "active_llm_provider": "local_llama",
            "active_llm_model": config.LLM_MODEL,
        }


def get_last_telemetry() -> Dict[str, Any]:
    return dict(_last_telemetry)


def _should_use_gemini_llm(force_provider: Optional[str] = None) -> bool:
    mode = (force_provider or LLM_PROVIDER_MODE).strip().lower()
    if mode == "local_llama":
        return False
    return is_gemini_configured()


def generate_text(
    system_prompt: str,
    user_prompt: str,
    max_tokens: int = 320,
    force_provider: Optional[str] = None,
    strict_model: Optional[str] = None,
) -> Tuple[str, int, Dict[str, Any]]:
    """Generate text via Gemini (primary when configured) or Local Llama 3.2 3B.

    When `strict_model` is provided (e.g., during controlled benchmarking), never silently substitutes another model.
    """
    global _last_telemetry
    t0 = time.monotonic()

    if _should_use_gemini_llm(force_provider):
        from google.genai import types

        if strict_model:
            candidates = [strict_model]
        else:
            candidates = [
                m
                for m in dict.fromkeys(
                    ([_verified_gemini_model] if _verified_gemini_model else [])
                    + [GEMINI_PRIMARY_MODEL]
                    + GEMINI_FALLBACK_MODELS
                )
                if m
            ]
        client = _get_genai_client()
        last_err = None
        for idx, model_name in enumerate(candidates):
            try:
                # Cap internal thinking tokens on thinking-enabled Gemini models (e.g. gemini-helium)
                # so visible replies never truncate mid-sentence and latency stays fast (~2-5s).
                is_thinking = "helium" in model_name or "gemini-4" in model_name
                effective_max_tokens = max(1600, max_tokens * 5) if is_thinking else max_tokens
                gen_cfg_kwargs: Dict[str, Any] = {
                    "system_instruction": system_prompt,
                    "max_output_tokens": effective_max_tokens,
                }
                if is_thinking and hasattr(types, "ThinkingConfig"):
                    gen_cfg_kwargs["thinking_config"] = types.ThinkingConfig(thinking_budget=256)
                resp = client.models.generate_content(
                    model=model_name,
                    contents=user_prompt,
                    config=types.GenerateContentConfig(**gen_cfg_kwargs),
                )
                text = (getattr(resp, "text", "") or "").strip()
                if not text:
                    raise ValueError(f"Empty visible text from {model_name} (possible thinking token exhaustion).")
                usage = getattr(resp, "usage_metadata", None)
                in_tok = int(getattr(usage, "prompt_token_count", 0) or 0)
                out_tok = int(getattr(usage, "candidates_token_count", 0) or 0)
                think_tok = int(getattr(usage, "thoughts_token_count", 0) or 0)
                total_tok = int(getattr(usage, "total_token_count", in_tok + out_tok + think_tok) or (in_tok + out_tok))
                est = estimate_cost_usd(model_name, in_tok, out_tok + think_tok)
                meta = {
                    "provider": "gemini",
                    "model": model_name,
                    "fallback_used": idx > 0,
                    "input_tokens": in_tok,
                    "output_tokens": out_tok,
                    "thinking_tokens": think_tok,
                    "total_tokens": total_tok,
                    "estimated_cost_usd": est,
                    "pricing_known": est is not None,
                    "latency_ms": round((time.monotonic() - t0) * 1000.0, 1),
                }
                _last_telemetry = meta
                return text, total_tok, meta
            except Exception as exc:
                last_err = f"{model_name}: {type(exc).__name__}: {exc}"
                if strict_model:
                    raise RuntimeError(f"Strict model '{strict_model}' failed: {last_err}") from exc
                continue
        if (force_provider or LLM_PROVIDER_MODE) == "gemini":
            raise RuntimeError(f"Gemini inference failed across candidates ({last_err}).")

    payload = {
        "model": config.LLM_MODEL,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        "temperature": 0,
        "repeat_penalty": 1.05,
        "max_tokens": max_tokens,
    }
    req = urllib.request.Request(
        config.LLM_BASE_URL,
        json.dumps(payload).encode("utf-8"),
        {"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=config.LLM_TIMEOUT_SECONDS) as resp:
        data = json.load(resp)
    text = data["choices"][0]["message"]["content"].strip()
    usage = data.get("usage", {})
    in_tok = int(usage.get("prompt_tokens", 0))
    out_tok = int(usage.get("completion_tokens", 0))
    total_tok = int(usage.get("total_tokens", in_tok + out_tok))
    meta = {
        "provider": "local_llama",
        "model": config.LLM_MODEL,
        "fallback_used": _should_use_gemini_llm(force_provider),
        "input_tokens": in_tok,
        "output_tokens": out_tok,
        "thinking_tokens": 0,
        "total_tokens": total_tok,
        "estimated_cost_usd": 0.0,
        "pricing_known": True,
        "latency_ms": round((time.monotonic() - t0) * 1000.0, 1),
    }
    _last_telemetry = meta
    return text, total_tok, meta


def generate_structured_step(
    messages: List[Dict[str, str]],
    schema: Dict[str, Any],
    force_provider: Optional[str] = None,
    strict_model: Optional[str] = None,
) -> Tuple[Dict[str, Any], int, Dict[str, Any]]:
    """Generate a JSON-schema-validated structured decision via Gemini or Local Llama 3.2 3B."""
    global _last_telemetry
    t0 = time.monotonic()

    if _should_use_gemini_llm(force_provider):
        from google.genai import types

        sys_msg = "\n".join(m["content"] for m in messages if m["role"] == "system")
        convo = "\n\n".join(f"{m['role'].upper()}: {m['content']}" for m in messages if m["role"] != "system")
        candidates = (
            [strict_model]
            if strict_model
            else [
                m
                for m in dict.fromkeys(
                    ([_verified_gemini_model] if _verified_gemini_model else [])
                    + [GEMINI_PRIMARY_MODEL]
                    + GEMINI_FALLBACK_MODELS
                )
                if m
            ]
        )
        client = _get_genai_client()
        for idx, model_name in enumerate(candidates):
            try:
                resp = client.models.generate_content(
                    model=model_name,
                    contents=convo,
                    config=types.GenerateContentConfig(
                        system_instruction=sys_msg,
                        response_mime_type="application/json",
                        response_json_schema=schema,
                        max_output_tokens=500,
                    ),
                )
                step = json.loads((getattr(resp, "text", "") or "{}").strip())
                usage = getattr(resp, "usage_metadata", None)
                in_tok = int(getattr(usage, "prompt_token_count", 0) or 0)
                out_tok = int(getattr(usage, "candidates_token_count", 0) or 0)
                think_tok = int(getattr(usage, "thoughts_token_count", 0) or 0)
                total_tok = int(getattr(usage, "total_token_count", in_tok + out_tok + think_tok) or (in_tok + out_tok))
                est = estimate_cost_usd(model_name, in_tok, out_tok + think_tok)
                meta = {
                    "provider": "gemini",
                    "model": model_name,
                    "fallback_used": idx > 0,
                    "input_tokens": in_tok,
                    "output_tokens": out_tok,
                    "thinking_tokens": think_tok,
                    "total_tokens": total_tok,
                    "estimated_cost_usd": est,
                    "pricing_known": est is not None,
                    "latency_ms": round((time.monotonic() - t0) * 1000.0, 1),
                }
                _last_telemetry = meta
                return step, total_tok, meta
            except Exception as exc:
                if strict_model:
                    raise RuntimeError(f"Strict model '{strict_model}' failed: {type(exc).__name__}: {exc}") from exc
                continue

    payload = {
        "model": config.LLM_MODEL,
        "messages": messages,
        "temperature": 0,
        "repeat_penalty": 1.05,
        "max_tokens": 350,
        "response_format": {
            "type": "json_schema",
            "json_schema": {"name": "react_step", "strict": True, "schema": schema},
        },
    }
    last_exc: Optional[Exception] = None
    for _ in range(2):
        req = urllib.request.Request(
            config.LLM_BASE_URL,
            json.dumps(payload).encode("utf-8"),
            {"Content-Type": "application/json"},
        )
        try:
            with urllib.request.urlopen(req, timeout=config.LLM_TIMEOUT_SECONDS) as resp:
                data = json.load(resp)
            step = json.loads(data["choices"][0]["message"]["content"])
            usage = data.get("usage", {})
            in_tok = int(usage.get("prompt_tokens", 0))
            out_tok = int(usage.get("completion_tokens", 0))
            total_tok = int(usage.get("total_tokens", in_tok + out_tok))
            meta = {
                "provider": "local_llama",
                "model": config.LLM_MODEL,
                "fallback_used": _should_use_gemini_llm(force_provider),
                "input_tokens": in_tok,
                "output_tokens": out_tok,
                "thinking_tokens": 0,
                "total_tokens": total_tok,
                "estimated_cost_usd": 0.0,
                "pricing_known": True,
                "latency_ms": round((time.monotonic() - t0) * 1000.0, 1),
            }
            _last_telemetry = meta
            return step, total_tok, meta
        except json.JSONDecodeError as exc:
            last_exc = exc
            payload["max_tokens"] = 900
    raise last_exc  # type: ignore[misc]
