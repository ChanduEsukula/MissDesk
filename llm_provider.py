"""Multi-provider LLM & Embedding layer for MissDesk.

Primary Cloud LLM:       gemini-helium (fallback: gemini-4-hydrogen, gemini-3.8-flash, gemini-3.6-flash)
Primary Cloud Embedding: gemini-embedding-2
Local Offline Fallback:  llama3.2:3b (llama-server) + BAAI/bge-small-en-v1.5

Uses the official `google-genai` SDK when GEMINI_API_KEY is configured.
Never exposes API keys in logs, telemetry, or responses.
Never fabricates connected status without authenticated verification.
"""
import json
import os
import time
import urllib.request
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
LLM_PROVIDER_MODE = os.getenv("MISSDESK_LLM_PROVIDER", "auto").strip().lower()
EMBEDDING_PROVIDER_MODE = os.getenv("MISSDESK_EMBEDDING_PROVIDER", "auto").strip().lower()

# Configurable list-price estimates (USD per 1M tokens, timestamped 2026-12-20; free-tier billed cost may be $0.00).
PRICING_UPDATED_AT = "2026-12-20"
ESTIMATED_PRICING_PER_1M: Dict[str, Dict[str, float]] = {
    "gemini-helium": {"input": 0.50, "output": 3.00},
    "gemini-4-hydrogen": {"input": 0.30, "output": 1.80},
    "gemini-3.8-flash": {"input": 0.30, "output": 2.50},
    "gemini-3.6-flash": {"input": 0.30, "output": 2.50},
    "gemini-embedding-2": {"input": 0.20, "output": 0.00},
    "llama3.2:3b": {"input": 0.00, "output": 0.00},
}

_verified_gemini_model: Optional[str] = None
_verified_embedding_ok: Optional[bool] = None
_last_telemetry: Dict[str, Any] = {
    "provider": "local_llama",
    "model": config.LLM_MODEL,
    "fallback_used": False,
    "estimated_cost_usd": 0.0,
}


def get_gemini_api_key() -> str:
    return os.getenv("GEMINI_API_KEY", "").strip()


def is_gemini_configured() -> bool:
    return bool(get_gemini_api_key())


def _get_genai_client():
    from google import genai

    key = get_gemini_api_key()
    if not key:
        raise RuntimeError("GEMINI_API_KEY is not configured.")
    return genai.Client(api_key=key)


def estimate_cost_usd(model: str, input_tokens: int, output_tokens: int = 0) -> float:
    rates = ESTIMATED_PRICING_PER_1M.get(model, {"input": 0.0, "output": 0.0})
    cost = (input_tokens / 1_000_000.0) * rates["input"] + (output_tokens / 1_000_000.0) * rates["output"]
    return round(cost, 6)


def estimate_indexing_and_eval_cost(
    chunk_count: int,
    avg_tokens_per_chunk: int = 240,
    eval_turns: int = 50,
    avg_input_tokens_per_turn: int = 1800,
    avg_output_tokens_per_turn: int = 220,
    llm_model: Optional[str] = None,
) -> Dict[str, Any]:
    """Estimate indexing (gemini-embedding-2) and 50-turn evaluation cost before billable cloud runs."""
    model = llm_model or GEMINI_PRIMARY_MODEL
    idx_tokens = chunk_count * avg_tokens_per_chunk
    idx_cost = estimate_cost_usd(GEMINI_EMBEDDING_MODEL, idx_tokens, 0)
    eval_in = eval_turns * avg_input_tokens_per_turn
    eval_out = eval_turns * avg_output_tokens_per_turn
    eval_embed_tokens = eval_turns * 35
    eval_llm_cost = estimate_cost_usd(model, eval_in, eval_out)
    eval_embed_cost = estimate_cost_usd(GEMINI_EMBEDDING_MODEL, eval_embed_tokens, 0)
    return {
        "pricing_timestamp": PRICING_UPDATED_AT,
        "note": "Estimated list-price USD; actual billed cost may be $0.00 on Google AI Studio free tier.",
        "embedding_model": GEMINI_EMBEDDING_MODEL,
        "llm_model": model,
        "indexing": {
            "chunks": chunk_count,
            "estimated_tokens": idx_tokens,
            "estimated_list_cost_usd": idx_cost,
        },
        "evaluation_50_turns": {
            "turns": eval_turns,
            "estimated_input_tokens": eval_in,
            "estimated_output_tokens": eval_out,
            "estimated_llm_cost_usd": eval_llm_cost,
            "estimated_query_embed_cost_usd": eval_embed_cost,
        },
        "total_estimated_list_cost_usd": round(idx_cost + eval_llm_cost + eval_embed_cost, 6),
    }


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
            # Fallback to any listed gemini-helium / gemini-4 / gemini-3 flash model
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
    max_tokens: int = 280,
    force_provider: Optional[str] = None,
) -> Tuple[str, int, Dict[str, Any]]:
    """Generate natural text using Gemini (primary when configured) with automatic fallback to Local Llama 3.2 3B."""
    global _last_telemetry
    t0 = time.monotonic()

    if _should_use_gemini_llm(force_provider):
        from google.genai import types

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
                resp = client.models.generate_content(
                    model=model_name,
                    contents=user_prompt,
                    config=types.GenerateContentConfig(
                        system_instruction=system_prompt,
                        max_output_tokens=max_tokens,
                    ),
                )
                text = (getattr(resp, "text", "") or "").strip()
                usage = getattr(resp, "usage_metadata", None)
                in_tok = int(getattr(usage, "prompt_token_count", 0) or 0)
                out_tok = int(getattr(usage, "candidates_token_count", 0) or 0)
                total_tok = int(getattr(usage, "total_token_count", in_tok + out_tok) or (in_tok + out_tok))
                meta = {
                    "provider": "gemini",
                    "model": model_name,
                    "fallback_used": idx > 0,
                    "input_tokens": in_tok,
                    "output_tokens": out_tok,
                    "total_tokens": total_tok,
                    "estimated_cost_usd": estimate_cost_usd(model_name, in_tok, out_tok),
                    "latency_ms": round((time.monotonic() - t0) * 1000.0, 1),
                }
                _last_telemetry = meta
                return text, total_tok, meta
            except Exception as exc:
                last_err = f"{model_name}: {type(exc).__name__}"
                continue
        if (force_provider or LLM_PROVIDER_MODE) == "gemini":
            raise RuntimeError(f"Gemini inference failed across candidates ({last_err}).")

    # Local Llama 3.2 3B fallback / local-only mode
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
    total_tok = int(data.get("usage", {}).get("total_tokens", 0))
    meta = {
        "provider": "local_llama",
        "model": config.LLM_MODEL,
        "fallback_used": _should_use_gemini_llm(force_provider),
        "total_tokens": total_tok,
        "estimated_cost_usd": 0.0,
        "latency_ms": round((time.monotonic() - t0) * 1000.0, 1),
    }
    _last_telemetry = meta
    return text, total_tok, meta


def generate_structured_step(
    messages: List[Dict[str, str]],
    schema: Dict[str, Any],
    force_provider: Optional[str] = None,
) -> Tuple[Dict[str, Any], int, Dict[str, Any]]:
    """Generate a JSON-schema-validated ReAct step via Gemini or Local Llama 3.2 3B."""
    global _last_telemetry
    t0 = time.monotonic()

    if _should_use_gemini_llm(force_provider):
        from google.genai import types

        sys_msg = "\n".join(m["content"] for m in messages if m["role"] == "system")
        convo = "\n\n".join(f"{m['role'].upper()}: {m['content']}" for m in messages if m["role"] != "system")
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
        for idx, model_name in enumerate(candidates):
            try:
                resp = client.models.generate_content(
                    model=model_name,
                    contents=convo,
                    config=types.GenerateContentConfig(
                        system_instruction=sys_msg,
                        response_mime_type="application/json",
                        response_json_schema=schema,
                        max_output_tokens=450,
                    ),
                )
                step = json.loads((getattr(resp, "text", "") or "{}").strip())
                usage = getattr(resp, "usage_metadata", None)
                in_tok = int(getattr(usage, "prompt_token_count", 0) or 0)
                out_tok = int(getattr(usage, "candidates_token_count", 0) or 0)
                total_tok = int(getattr(usage, "total_token_count", in_tok + out_tok) or (in_tok + out_tok))
                meta = {
                    "provider": "gemini",
                    "model": model_name,
                    "fallback_used": idx > 0,
                    "total_tokens": total_tok,
                    "estimated_cost_usd": estimate_cost_usd(model_name, in_tok, out_tok),
                    "latency_ms": round((time.monotonic() - t0) * 1000.0, 1),
                }
                _last_telemetry = meta
                return step, total_tok, meta
            except Exception:
                continue

    # Local Llama 3.2 3B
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
            total_tok = int(data.get("usage", {}).get("total_tokens", 0))
            meta = {
                "provider": "local_llama",
                "model": config.LLM_MODEL,
                "fallback_used": _should_use_gemini_llm(force_provider),
                "total_tokens": total_tok,
                "estimated_cost_usd": 0.0,
                "latency_ms": round((time.monotonic() - t0) * 1000.0, 1),
            }
            _last_telemetry = meta
            return step, total_tok, meta
        except json.JSONDecodeError as exc:
            last_exc = exc
            payload["max_tokens"] = 900
    raise last_exc  # type: ignore[misc]


def embed_texts_gemini(
    texts: List[str],
    task_type: str = "RETRIEVAL_DOCUMENT",
    batch_size: int = 32,
) -> np.ndarray:
    """Embed texts using official Google Gen AI SDK `gemini-embedding-2` and L2-normalize."""
    from google.genai import types

    client = _get_genai_client()
    all_vecs: List[List[float]] = []
    for i in range(0, len(texts), batch_size):
        batch = texts[i : i + batch_size]
        resp = client.models.embed_content(
            model=GEMINI_EMBEDDING_MODEL,
            contents=batch,
            config=types.EmbedContentConfig(task_type=task_type),
        )
        for emb in resp.embeddings:
            all_vecs.append(list(emb.values))
    mat = np.asarray(all_vecs, dtype="float32")
    norms = np.linalg.norm(mat, axis=1, keepdims=True)
    norms[norms == 0] = 1.0
    return mat / norms
