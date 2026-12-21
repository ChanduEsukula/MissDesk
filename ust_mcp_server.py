"""Genuine Read-Only University of St. Thomas (Minnesota) MCP Server.

Built with the official Model Context Protocol Python SDK (FastMCP).
Provides read-only live retrieval from official public University of St. Thomas
websites with strict security & governance controls:
- Strict domain allowlist (*.stthomas.edu, *.saintpaulseminary.org)
- Redirect target allowlist & authenticated-portal blocking
- SSRF IP validation (blocks loopback, private, link-local, reserved ranges)
- Per-domain rate limiting, request timeouts, and response size limits (512 KB)
- robots.txt compliance check
- HTML sanitization & indirect prompt-injection neutralization
- SQLite TTL caching with source verification timestamps
- Never fabricates results when live retrieval is unavailable
"""
import hashlib
import ipaddress
import json
import re
import socket
import sqlite3
import time
import urllib.parse
import urllib.robotparser
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import httpx
from bs4 import BeautifulSoup
try:
    from mcp.server.mcpserver import MCPServer as _MCPServer
except ImportError:
    from mcp.server.fastmcp import FastMCP as _MCPServer

import contact_directory
import rag

BASE_DIR = Path(__file__).resolve().parent
CACHE_DB_PATH = BASE_DIR / "data" / "mcp_web_cache.sqlite"

ALLOWED_DOMAIN_SUFFIXES = (
    "stthomas.edu",
    "saintpaulseminary.org",
)

BLOCKED_AUTH_HOST_KEYWORDS = (
    "login.",
    "sso.",
    "my.stthomas.edu",
    "murphyonline",
    "canvas.",
    "blackboard.",
    "auth.",
    "adfs.",
)

OFFICIAL_SEED_PAGES: Dict[str, List[Tuple[str, str]]] = {
    "housing": [
        ("Residence Life (Housing)", "https://www.stthomas.edu/residencelife/"),
        ("2026-27 Residence Life Rates", "https://www.stthomas.edu/_media-library/_documents/residence-life/2026-2027-rates.pdf"),
        ("Residence Life Housing & Residency", "https://www.stthomas.edu/residencelife/housing/"),
    ],
    "employment": [
        ("University Jobs & Student Employment", "https://www.stthomas.edu/jobs/"),
        ("Student Employment", "https://www.stthomas.edu/financialaid/student-employment/"),
    ],
    "engineering": [
        ("Mechanical Engineering M.S.", "https://engineering.stthomas.edu/graduate-studies/masters-degree/mechanical-engineering/"),
        ("Graduate Engineering FAQ", "https://engineering.stthomas.edu/admissions/graduate/faq/index.html"),
        ("Graduate Engineering Tuition & Aid", "https://engineering.stthomas.edu/admissions/graduate/tuition-aid/index.html"),
        ("School of Engineering", "https://engineering.stthomas.edu/"),
    ],
    "seis": [
        ("SEIS Tuition & Financial Aid", "https://software.stthomas.edu/admissions/tuition-aid/index.html"),
        ("M.S. in Data Science", "https://software.stthomas.edu/degree/masters/data-science/"),
        ("SEIS Admissions & Events", "https://software.stthomas.edu/admissions/"),
        ("Software Engineering & Data Science", "https://software.stthomas.edu/"),
    ],
    "library": [
        ("University Libraries", "https://www.stthomas.edu/libraries/"),
        ("Library Hours", "https://www.stthomas.edu/libraries/hours/"),
    ],
    "events": [
        ("St. Thomas Events Calendar", "https://calendar.stthomas.edu/"),
        ("Campus Life & Events", "https://www.stthomas.edu/studentlife/"),
    ],
    "calendar": [
        ("Academic Calendar & Registration", "https://www.stthomas.edu/registrar/calendars/"),
        ("Office of the Registrar", "https://www.stthomas.edu/registrar/"),
    ],
    "dining": [
        ("Dining Services", "https://www.stthomas.edu/dining/"),
    ],
    "tuition": [
        ("Business Office 2026-27 Tuition & Fees", "https://www.stthomas.edu/about/departments/business-office/tuition-fees-charges-related-payment-options/26-27-tuition-fees/index.html"),
        ("Graduate Tuition & Financial Aid", "https://www.stthomas.edu/admissions/graduate/tuition-financial-aid/"),
        ("Business Office", "https://www.stthomas.edu/businessoffice/"),
    ],
    "admissions": [
        ("Graduate Admissions", "https://www.stthomas.edu/admissions/graduate/"),
        ("Graduate Admissions Contact", "https://www.stthomas.edu/admissions/graduate/contact/"),
        ("Undergraduate Admissions", "https://www.stthomas.edu/admissions/undergraduate/"),
    ],
    "catalog": [
        ("Graduate Catalog", "https://www.stthomas.edu/catalog/graduate-catalog/"),
        ("College of Arts and Sciences", "https://cas.stthomas.edu/"),
        ("Opus College of Business", "https://business.stthomas.edu/"),
        ("School of Education", "https://education.stthomas.edu/"),
        ("Morrison Family College of Health", "https://health.stthomas.edu/"),
        ("School of Law", "https://law.stthomas.edu/"),
    ],
    "international": [
        ("Office of International Students and Scholars", "https://www.stthomas.edu/oiss/"),
    ],
    "shuttle": [
        ("Parking & Transportation", "https://www.stthomas.edu/parking/"),
    ],
}

OFF_TOPIC_URL_FRAGMENTS = (
    "/lee-penny-anderson-arena",
    "/arena/",
    "/lactation",
    "/rare-books",
    "/special-collections",
    "/rome",
    "/bernardi",
    "/student-concerns",
    "/grievance",
    "/board-of-trustees",
)

MAX_RESPONSE_BYTES = 512 * 1024
REQUEST_TIMEOUT_SECONDS = 8.0
MIN_DOMAIN_INTERVAL_SECONDS = 0.45
USER_AGENT = "MissDesk-Academic-Assistant/2.0 (SEIS-633 University of St. Thomas; read-only)"

_last_domain_fetch: Dict[str, float] = {}
_robots_cache: Dict[str, Tuple[float, urllib.robotparser.RobotFileParser]] = {}

mcp = _MCPServer("missdesk-ust-university-mcp")


def _init_cache() -> sqlite3.Connection:
    CACHE_DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(CACHE_DB_PATH)
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS web_cache (
            url_hash TEXT PRIMARY KEY,
            url TEXT NOT NULL,
            final_url TEXT NOT NULL,
            title TEXT NOT NULL,
            text TEXT NOT NULL,
            status_code INTEGER NOT NULL,
            fetched_at REAL NOT NULL,
            ttl_seconds INTEGER NOT NULL,
            injection_sanitized INTEGER NOT NULL DEFAULT 0
        )
        """
    )
    return conn


def validate_official_url(url: str) -> Tuple[bool, str]:
    """Strict allowlist + SSRF + authenticated-portal guard."""
    try:
        parsed = urllib.parse.urlparse((url or "").strip())
    except Exception:
        return False, "Malformed URL."
    if parsed.scheme not in ("https", "http"):
        return False, f"Blocked URL scheme '{parsed.scheme}'. Only HTTP/HTTPS allowed."
    host = (parsed.hostname or "").lower().strip(".")
    if not host:
        return False, "Missing hostname."
    if any(b in host for b in BLOCKED_AUTH_HOST_KEYWORDS):
        return False, f"Blocked authenticated portal host '{host}'."
    if not any(host == suf or host.endswith("." + suf) for suf in ALLOWED_DOMAIN_SUFFIXES):
        return False, f"Host '{host}' is outside the official University of St. Thomas allowlist."

    # SSRF guard: resolve host and reject private/loopback/link-local/reserved IPs
    try:
        infos = socket.getaddrinfo(host, parsed.port or 443, proto=socket.IPPROTO_TCP)
        for info in infos:
            ip = ipaddress.ip_address(info[4][0])
            if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_multicast or ip.is_reserved:
                return False, f"SSRF protection blocked non-public IP for '{host}'."
    except socket.gaierror:
        # DNS resolution failure will be caught cleanly on fetch
        pass
    except Exception as exc:
        return False, f"SSRF validation error: {type(exc).__name__}"

    return True, "Allowed official University of St. Thomas URL."


def _robots_allows(url: str) -> bool:
    parsed = urllib.parse.urlparse(url)
    base = f"{parsed.scheme}://{parsed.netloc}"
    now = time.time()
    cached = _robots_cache.get(base)
    if cached and (now - cached[0]) < 3600:
        return cached[1].can_fetch(USER_AGENT, url)
    rp = urllib.robotparser.RobotFileParser()
    rp.set_url(f"{base}/robots.txt")
    try:
        resp = httpx.get(f"{base}/robots.txt", timeout=3.0, headers={"User-Agent": USER_AGENT}, follow_redirects=False)
        if resp.status_code == 200:
            rp.parse(resp.text.splitlines())
        else:
            rp.allow_all = True
    except Exception:
        rp.allow_all = True
    _robots_cache[base] = (now, rp)
    return rp.can_fetch(USER_AGENT, url)


def _extract_clean_html(raw_html: str, base_url: str = "") -> Tuple[str, str, bool, List[Dict[str, str]]]:
    """Sanitize HTML, preserve structured <table> facts, and extract relevant official same-domain links."""
    soup = BeautifulSoup(raw_html or "", "html.parser")
    title = soup.title.get_text(" ", strip=True) if soup.title else "University of St. Thomas"
    for tag in soup(["script", "style", "noscript", "nav", "footer", "header", "iframe", "form", "svg"]):
        tag.decompose()
    main = soup.find("main") or soup.find("article") or soup.body or soup

    # Extract structured tables cleanly so tuition/hours/calendar dates aren't mangled
    table_lines: List[str] = []
    for tbl in main.find_all("table")[:6]:
        rows = []
        for tr in tbl.find_all("tr")[:25]:
            cells = [re.sub(r"\s+", " ", td.get_text(" ", strip=True)) for td in tr.find_all(["th", "td"])]
            if any(cells):
                rows.append(" | ".join(cells))
        if rows:
            table_lines.append("\n".join(rows))

    # Extract official allowlisted links for deeper discovery (bounded link-following)
    links: List[Dict[str, str]] = []
    seen_href = set()
    if base_url:
        for a in main.find_all("a", href=True):
            href = urllib.parse.urljoin(base_url, a["href"].strip())
            if href in seen_href or href.startswith("#") or "mailto:" in href or "tel:" in href:
                continue
            ok_u, _ = validate_official_url(href)
            if ok_u:
                lbl = re.sub(r"\s+", " ", a.get_text(" ", strip=True))[:80]
                if lbl:
                    seen_href.add(href)
                    links.append({"label": lbl, "url": href})
            if len(links) >= 40:
                break

    raw_text = main.get_text("\n", strip=True)
    lines = [re.sub(r"\s+", " ", ln.strip()) for ln in raw_text.splitlines() if len(ln.strip()) >= 3]
    joined = ("\n".join(table_lines) + "\n" if table_lines else "") + "\n".join(lines)
    joined = joined[:9000]
    clean_text, inj_flagged = rag.sanitize_retrieved_passage(joined)
    return title[:160], clean_text, inj_flagged, links


def discover_sitemap_urls(query: str, max_urls: int = 4) -> List[Tuple[str, str]]:
    """Discover deep official UST URLs from cached sitemaps (beyond static homepage seeds)."""
    q_tokens = [t for t in re.findall(r"[a-z0-9]{3,}", (query or "").lower()) if t not in ("the", "and", "for", "with", "what", "when", "does", "today", "this", "week")]
    if not q_tokens:
        return []
    sitemap_sources = [
        "https://www.stthomas.edu/sitemap.xml",
        "https://library.stthomas.edu/sitemap.xml",
    ]
    discovered: List[Tuple[int, str, str]] = []
    for sm_url in sitemap_sources:
        res = fetch_and_cache_url(sm_url, ttl_seconds=86400)
        if res.get("status") != "ok":
            continue
        urls = re.findall(r"https?://[a-z0-9.-]*stthomas\.edu/[^\s<\"']+", res.get("text", ""), re.I)
        for u in urls[:600]:
            u_low = u.lower()
            if u_low.endswith((".jpg", ".png", ".css", ".js", ".xml")):
                continue
            if any(bad in u_low for bad in OFF_TOPIC_URL_FRAGMENTS) and not any(bad.strip("/") in (query or "").lower() for bad in OFF_TOPIC_URL_FRAGMENTS):
                continue
            sc = sum(2 for t in q_tokens if t in u_low)
            if sc >= 2:
                ok_u, _ = validate_official_url(u)
                if ok_u:
                    discovered.append((sc, u.rsplit("/", 2)[-1] or "UST Page", u))
    discovered.sort(key=lambda x: x[0], reverse=True)
    seen = set()
    out: List[Tuple[str, str]] = []
    for _, lbl, u in discovered:
        if u not in seen:
            seen.add(u)
            out.append((lbl, u))
        if len(out) >= max_urls:
            break
    return out


def fetch_and_cache_url(url: str, ttl_seconds: int = 3600) -> Dict[str, Any]:
    """Fetch an allowlisted UST public webpage with caching, redirect checks, and sanitization."""
    ok, reason = validate_official_url(url)
    if not ok:
        return {
            "status": "blocked",
            "verified": False,
            "url": url,
            "reason": reason,
            "fetched_at": datetime.now(timezone.utc).isoformat(),
        }

    url_hash = hashlib.sha256(url.encode("utf-8")).hexdigest()
    now = time.time()
    conn = _init_cache()
    try:
        row = conn.execute(
            "SELECT url, final_url, title, text, status_code, fetched_at, ttl_seconds, injection_sanitized FROM web_cache WHERE url_hash = ?",
            (url_hash,),
        ).fetchone()
        if row and (now - row[5]) < min(ttl_seconds, row[6]):
            return {
                "status": "ok",
                "verified": True,
                "cached": True,
                "url": row[0],
                "final_url": row[1],
                "title": row[2],
                "text": row[3],
                "status_code": row[4],
                "fetched_at": datetime.fromtimestamp(row[5], tz=timezone.utc).isoformat(),
                "injection_sanitized": bool(row[7]),
            }
    finally:
        conn.close()

    if not _robots_allows(url):
        return {
            "status": "blocked_by_robots",
            "verified": False,
            "url": url,
            "reason": "Access disallowed by site robots.txt.",
            "fetched_at": datetime.now(timezone.utc).isoformat(),
        }

    host = (urllib.parse.urlparse(url).hostname or "").lower()
    elapsed = now - _last_domain_fetch.get(host, 0.0)
    if elapsed < MIN_DOMAIN_INTERVAL_SECONDS:
        time.sleep(MIN_DOMAIN_INTERVAL_SECONDS - elapsed)
    _last_domain_fetch[host] = time.time()

    try:
        current_url = url
        with httpx.Client(timeout=REQUEST_TIMEOUT_SECONDS, headers={"User-Agent": USER_AGENT}, follow_redirects=False) as client:
            resp = None
            for _ in range(4):
                resp = client.get(current_url)
                if resp.status_code in (301, 302, 303, 307, 308) and resp.headers.get("location"):
                    next_url = urllib.parse.urljoin(current_url, resp.headers["location"])
                    rok, rreason = validate_official_url(next_url)
                    if not rok:
                        return {
                            "status": "blocked_redirect",
                            "verified": False,
                            "url": url,
                            "reason": f"Redirect blocked: {rreason}",
                            "fetched_at": datetime.now(timezone.utc).isoformat(),
                        }
                    current_url = next_url
                else:
                    break
        if resp is None or resp.status_code >= 400:
            code = resp.status_code if resp is not None else 0
            return {
                "status": "unavailable",
                "verified": False,
                "url": url,
                "status_code": code,
                "reason": f"Official page returned HTTP {code}.",
                "fetched_at": datetime.now(timezone.utc).isoformat(),
            }
        raw_bytes = resp.content[:MAX_RESPONSE_BYTES]
        ctype = (resp.headers.get("content-type") or "").lower()
        if "application/pdf" in ctype or current_url.lower().endswith(".pdf"):
            try:
                import pymupdf
                doc = pymupdf.open(stream=raw_bytes, filetype="pdf")
                pdf_pages = [doc[i].get_text("text") for i in range(min(len(doc), 6))]
                doc.close()
                raw_pdf_text = "\n".join(pdf_pages)[:9000]
                clean_text, inj_flagged = rag.sanitize_retrieved_passage(raw_pdf_text)
                title = current_url.rsplit("/", 1)[-1].replace("-", " ").replace(".pdf", "").title()
                links = []
            except Exception:
                title, clean_text, inj_flagged, links = "Official UST PDF", "", False, []
        else:
            html = raw_bytes.decode("utf-8", errors="replace")
            title, clean_text, inj_flagged, links = _extract_clean_html(html, base_url=current_url)
        fetched_ts = time.time()
        conn = _init_cache()
        try:
            with conn:
                conn.execute(
                    """
                    INSERT OR REPLACE INTO web_cache
                        (url_hash, url, final_url, title, text, status_code, fetched_at, ttl_seconds, injection_sanitized)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (url_hash, url, current_url, title, clean_text, resp.status_code, fetched_ts, ttl_seconds, int(inj_flagged)),
                )
        finally:
            conn.close()
        return {
            "status": "ok",
            "verified": True,
            "cached": False,
            "url": url,
            "final_url": current_url,
            "title": title,
            "text": clean_text,
            "links": links,
            "status_code": resp.status_code,
            "fetched_at": datetime.fromtimestamp(fetched_ts, tz=timezone.utc).isoformat(),
            "injection_sanitized": inj_flagged,
        }
    except Exception as exc:
        return {
            "status": "unavailable",
            "verified": False,
            "url": url,
            "reason": f"Live retrieval unavailable ({type(exc).__name__}).",
            "fetched_at": datetime.now(timezone.utc).isoformat(),
        }


def _select_seed_urls(query: str) -> List[Tuple[str, str]]:
    q = (query or "").lower()
    selected: List[Tuple[str, str]] = []
    if re.search(r"\b(?:housing|residence\s+life|dorm|off[- ]?campus|residency|apartment|room\s+rate|reslife)\b", q):
        selected.extend(OFFICIAL_SEED_PAGES["housing"])
    if re.search(r"\b(?:part[- ]?time|student\s+job|student\s+employment|on[- ]?campus\s+job|work[- ]?study|jobs|wage|pay\s+rate)\b", q):
        selected.extend(OFFICIAL_SEED_PAGES["employment"])
    if re.search(r"\b(?:data\s+science|seis|software\s+engineering|artificial\s+intelligence|ms\s+ai|m\.?s\.?\s+in\s+ai|ms\s+ds|\bds\b)\b", q):
        if re.search(r"\b(?:tuition|cost|scholarship|aid|assistantship|fee|international)\b", q):
            selected.append(OFFICIAL_SEED_PAGES["seis"][0])
            selected.append(OFFICIAL_SEED_PAGES["seis"][1])
        elif re.search(r"\b(?:info\s+sesh|info\s+session|event|session|webinar|visit)\b", q):
            selected.append(OFFICIAL_SEED_PAGES["seis"][2])
            selected.append(OFFICIAL_SEED_PAGES["seis"][1])
            selected.append(OFFICIAL_SEED_PAGES["events"][0])
        else:
            selected.extend(OFFICIAL_SEED_PAGES["seis"][:3])
    if re.search(r"\b(?:mechanical\s+engineering|msme|megr|engineering)\b", q):
        if re.search(r"\b(?:tuition|cost|scholarship|aid|assistantship|fee|international)\b", q):
            selected.append(OFFICIAL_SEED_PAGES["engineering"][2])
            selected.append(OFFICIAL_SEED_PAGES["engineering"][0])
            selected.append(OFFICIAL_SEED_PAGES["tuition"][0])
        elif re.search(r"\b(?:faq|calculus|physics|prerequisite|apply|background|stem|non-stem)\b", q):
            selected.append(OFFICIAL_SEED_PAGES["engineering"][1])
            selected.append(OFFICIAL_SEED_PAGES["engineering"][0])
        else:
            selected.extend(OFFICIAL_SEED_PAGES["engineering"][:3])
    if re.search(r"\b(?:library|libraries|osfl|closing\s+time|study\s+room)\b", q):
        selected.extend(OFFICIAL_SEED_PAGES["library"])
    if re.search(r"\b(?:event|events|free\s+student|campus\s+activities|this\s+week|info\s+sesh|info\s+session)\b", q):
        selected.extend(OFFICIAL_SEED_PAGES["events"])
    if re.search(r"\b(?:registration|academic\s+calendar|add/drop|semester\s+start|finals|spring|fall)\b", q):
        selected.extend(OFFICIAL_SEED_PAGES["calendar"])
    if re.search(r"\b(?:dining|food|cafeteria|meal\s+plan)\b", q):
        selected.extend(OFFICIAL_SEED_PAGES["dining"])
    if re.search(r"\b(?:tuition|cost|fee|billing|payment)\b", q) and not selected:
        selected.extend(OFFICIAL_SEED_PAGES["tuition"])
    if re.search(r"\b(?:international|visa|f-?1|oiss|cpt|opt)\b", q) and not re.search(r"\b(?:tuition|scholarship|data\s+science|mechanical)\b", q):
        selected.extend(OFFICIAL_SEED_PAGES["international"])
    if re.search(r"\b(?:shuttle|parking|bus|transportation)\b", q) and not re.search(r"\btransportation\s+design\b", q):
        selected.extend(OFFICIAL_SEED_PAGES["shuttle"])
    if not selected:
        selected.extend(OFFICIAL_SEED_PAGES["admissions"][:2])
        selected.extend(OFFICIAL_SEED_PAGES["catalog"][:1])
    # Deduplicate preserving order
    seen = set()
    out: List[Tuple[str, str]] = []
    for lbl, u in selected:
        if u not in seen:
            seen.add(u)
            out.append((lbl, u))
    return out


# ==============================================================================
# Official MCP Tools (9 read-only tools)
# ==============================================================================
@mcp.tool()
def search_university_website(query: str, max_results: int = 4) -> str:
    """Search official UST public webpages via department seeds first, then filtered sitemap discovery and bounded link-following."""
    q_tokens = {t for t in re.findall(r"[a-z0-9]{3,}", (query or "").lower()) if t not in ("the", "and", "for", "with", "what", "when", "does", "how", "much", "per")}
    seeds = _select_seed_urls(query)
    # Prioritize verified office/program seeds FIRST; only supplement with filtered sitemap URLs if slots remain
    sm_urls = discover_sitemap_urls(query, max_urls=2) if len(seeds) < max_results else []
    combined_urls = list(dict.fromkeys(seeds + sm_urls))[: max(1, min(max_results, 4))]

    pages = []
    followed_links: List[Tuple[str, str]] = []
    visited = set()

    def _score_and_append(label: str, url: str, res: Dict[str, Any]):
        if res.get("status") == "ok":
            txt = res.get("text", "")
            lines = [ln.strip() for ln in txt.splitlines() if ln.strip()]
            # Preserve structured fact lines (dollar amounts, per-credit/semester rates, credit counts, dates/times, assistantships)
            # together with their immediately preceding label line so isolated table cells like "$1,390.00" never lose context!
            fact_pat = re.compile(
                r"(?:\$\s*\d[\d,]*(?:\.\d{2})?|\b\d+\s*(?:courses?|credits?)\b|per\s+(?:credit|semester|year)|assistantship|scholarship|international|info(?:rmation)?\s+session|\b\d{1,2}:\d{2}\s*(?:a\.?m\.?|p\.?m\.?)|\b(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\s+\d{1,2}\b)",
                re.I,
            )
            fact_lines: List[str] = []
            seen_ln = set()
            for idx, ln in enumerate(lines):
                if fact_pat.search(ln):
                    ctx_ln = f"{lines[idx - 1]}: {ln}" if (idx > 0 and len(ln) < 35 and len(lines[idx - 1]) < 90) else ln
                    if ctx_ln not in seen_ln:
                        seen_ln.add(ctx_ln)
                        fact_lines.append(ctx_ln)

            scored_lines = sorted(
                lines,
                key=lambda ln: (
                    sum(1 for t in q_tokens if t in ln.lower())
                    + (3 if "$" in ln else 0)
                    + (2 if fact_pat.search(ln) else 0)
                ),
                reverse=True,
            )
            merged: List[str] = []
            for ln in fact_lines[:10] + scored_lines[:8]:
                if ln not in merged:
                    merged.append(ln)
            excerpt = " | ".join(merged)[:1600] or txt[:900]
            pages.append(
                {
                    "label": label,
                    "title": res["title"],
                    "url": res["final_url"],
                    "fetched_at": res["fetched_at"],
                    "cached": res.get("cached", False),
                    "excerpt": excerpt,
                }
            )
            # Collect promising same-domain links for bounded follow-up (rate sheets, FAQs, tuition, events)
            priority_link_re = re.compile(r"\b(?:tuition|rate|rates|fee|fees|aid|scholarship|faq|event|events|info\s+session|calendar|housing|employment)\b", re.I)
            for lnk in (res.get("links") or []):
                l_hay = (lnk["label"] + " " + lnk["url"]).lower()
                if any(bad in lnk["url"].lower() for bad in OFF_TOPIC_URL_FRAGMENTS):
                    continue
                if (priority_link_re.search(l_hay) or any(t in l_hay for t in q_tokens)) and lnk["url"] not in visited:
                    followed_links.append((lnk["label"], lnk["url"]))
        else:
            pages.append({"label": label, "url": url, "status": res.get("status"), "reason": res.get("reason", "Unavailable")})

    for label, url in combined_urls:
        visited.add(url)
        res = fetch_and_cache_url(url, ttl_seconds=3600)
        _score_and_append(label, url, res)

    # Bounded link following (max 2 deeper official links matching query terms)
    for label, url in followed_links[:2]:
        if url in visited:
            continue
        visited.add(url)
        res = fetch_and_cache_url(url, ttl_seconds=3600)
        _score_and_append(label, url, res)

    return json.dumps(
        {
            "tool": "search_university_website",
            "query": query,
            "sitemap_discovered_count": len(sm_urls),
            "links_followed_count": min(2, len(followed_links)),
            "verified_results": [p for p in pages if "excerpt" in p],
            "unavailable_sources": [p for p in pages if "excerpt" not in p],
            "checked_at": datetime.now(timezone.utc).isoformat(),
        }
    )


BLS_OOH_PAGES: Dict[str, Tuple[str, str]] = {
    "data_science": ("Data Scientists (BLS OOH)", "https://www.bls.gov/ooh/math/data-scientists.htm"),
    "mechanical_engineering": ("Mechanical Engineers (BLS OOH)", "https://www.bls.gov/ooh/architecture-and-engineering/mechanical-engineers.htm"),
    "software_engineering": ("Software Developers (BLS OOH)", "https://www.bls.gov/ooh/computer-and-information-technology/software-developers.htm"),
}


def fetch_bls_occupation_outlook(field_key: str) -> Dict[str, Any]:
    """Fetch public U.S. Bureau of Labor Statistics Occupational Outlook Handbook data (zero PII sent)."""
    entry = BLS_OOH_PAGES.get(field_key)
    if not entry:
        return {"status": "unavailable", "reason": f"Unknown BLS field '{field_key}'."}
    label, url = entry
    try:
        with httpx.Client(
            timeout=6.0,
            headers={
                "User-Agent": "Mozilla/5.0 (compatible; MissDesk-Academic-Assistant/2.0; +https://www.stthomas.edu/)",
                "Accept": "text/html",
            },
            follow_redirects=True,
        ) as client:
            resp = client.get(url)
        if resp.status_code != 200:
            return {"status": "unavailable", "label": label, "url": url, "reason": f"BLS returned HTTP {resp.status_code}."}
        soup = BeautifulSoup(resp.text[:250000], "html.parser")
        txt = soup.get_text(" ", strip=True)
        wage_m = re.search(r"Median Pay.*?\$([\d,]+)\s*per\s*year", txt, re.I)
        growth_m = re.search(r"Job Outlook.*?(-?\d+%)", txt, re.I)
        return {
            "status": "ok" if (wage_m or growth_m) else "unavailable",
            "label": label,
            "url": url,
            "median_annual_wage": f"${wage_m.group(1)}" if wage_m else None,
            "projected_growth": growth_m.group(1) if growth_m else None,
            "fetched_at": datetime.now(timezone.utc).isoformat(),
            "reason": "" if (wage_m or growth_m) else "Could not parse BLS Quick Facts table.",
        }
    except Exception as exc:
        return {"status": "unavailable", "label": label, "url": url, "reason": f"BLS fetch failed ({type(exc).__name__})."}


@mcp.tool()
def fetch_official_page(url: str) -> str:
    """Fetch and sanitize a specific official University of St. Thomas public webpage."""
    res = fetch_and_cache_url(url, ttl_seconds=3600)
    if res.get("status") == "ok":
        res["text"] = res["text"][:3000]
    return json.dumps(res)


@mcp.tool()
def search_course_catalog(query: str, college: str = "") -> str:
    """Search the local indexed UST course catalogs and verify against the live catalog portal."""
    local = rag.rag_index.search(query=query, top_k=5, mode="hybrid", academic_unit=college or None)
    live_portal = fetch_and_cache_url("https://www.stthomas.edu/catalog/graduate-catalog/", ttl_seconds=86400)
    return json.dumps(
        {
            "tool": "search_course_catalog",
            "query": query,
            "college": college,
            "local_catalog_matches": [
                {
                    "title": r["title"],
                    "academic_unit": r["academic_unit"],
                    "academic_year": r["academic_year"],
                    "section": r["section"],
                    "page_start": r["page_start"],
                    "page_end": r["page_end"],
                    "course_codes": r.get("course_codes", ""),
                    "excerpt": r["excerpt"],
                    "source_url": r["source_url"],
                }
                for r in local.get("results", [])
            ],
            "live_catalog_portal_status": live_portal.get("status"),
            "live_catalog_url": live_portal.get("final_url", "https://www.stthomas.edu/catalog/graduate-catalog/"),
            "checked_at": datetime.now(timezone.utc).isoformat(),
        }
    )


@mcp.tool()
def get_academic_calendar(term: str = "") -> str:
    """Fetch official University of St. Thomas academic calendar and registration dates."""
    cal = fetch_and_cache_url("https://www.stthomas.edu/registrar/calendars/", ttl_seconds=3600)
    reg = fetch_and_cache_url("https://www.stthomas.edu/registrar/", ttl_seconds=3600)
    return json.dumps(
        {
            "tool": "get_academic_calendar",
            "term": term,
            "calendar_page": {
                "status": cal.get("status"),
                "url": cal.get("final_url", "https://www.stthomas.edu/registrar/calendars/"),
                "title": cal.get("title", ""),
                "excerpt": cal.get("text", "")[:1400],
                "fetched_at": cal.get("fetched_at"),
                "reason": cal.get("reason", ""),
            },
            "registrar_page": {
                "status": reg.get("status"),
                "url": reg.get("final_url", "https://www.stthomas.edu/registrar/"),
                "excerpt": reg.get("text", "")[:900],
                "fetched_at": reg.get("fetched_at"),
            },
        }
    )


@mcp.tool()
def search_campus_events(query: str = "", timeframe: str = "this week") -> str:
    """Check the official University of St. Thomas public events calendar."""
    ev = fetch_and_cache_url("https://calendar.stthomas.edu/", ttl_seconds=1800)
    return json.dumps(
        {
            "tool": "search_campus_events",
            "query": query,
            "timeframe": timeframe,
            "status": ev.get("status"),
            "url": ev.get("final_url", "https://calendar.stthomas.edu/"),
            "title": ev.get("title", "St. Thomas Events Calendar"),
            "excerpt": ev.get("text", "")[:1400],
            "fetched_at": ev.get("fetched_at"),
            "reason": ev.get("reason", ""),
        }
    )


@mcp.tool()
def find_department_contact(topic_or_department: str) -> str:
    """Find the verified University of St. Thomas department contact for a topic."""
    routed = contact_directory.route_department(topic_or_department)
    return json.dumps({"tool": "find_department_contact", **routed})


@mcp.tool()
def verify_official_contact(department: str, email: str = "", url: str = "") -> str:
    """Verify whether a departmental email address or URL is an official UST contact."""
    email_ok, email_reason, dept_rec = (
        contact_directory.is_verified_university_recipient(email) if email else (None, "No email provided", None)
    )
    url_ok, url_reason = validate_official_url(url) if url else (None, "No URL provided")
    return json.dumps(
        {
            "tool": "verify_official_contact",
            "department": department,
            "email_verified": email_ok,
            "email_reason": email_reason,
            "matched_department": dept_rec["department_name"] if dept_rec else None,
            "url_verified": url_ok,
            "url_reason": url_reason,
            "verified_at": datetime.now(timezone.utc).isoformat(),
        }
    )


@mcp.tool()
def check_policy_updates(policy_topic: str) -> str:
    """Compare local policy manifest timestamps with the official UST graduate catalog portal."""
    manifest = rag.rag_index.load_manifest()
    live = fetch_and_cache_url("https://www.stthomas.edu/catalog/graduate-catalog/", ttl_seconds=3600)
    matching = [
        {
            "document_id": d["document_id"],
            "title": d["title"],
            "academic_year": d.get("academic_year"),
            "superseded_status": d.get("superseded_status"),
            "source_url": d.get("final_resolved_url"),
        }
        for d in manifest.get("documents", [])
        if any(w in (d.get("title", "") + " " + d.get("academic_unit", "")).lower() for w in (policy_topic or "").lower().split() if len(w) >= 3)
    ][:6]
    return json.dumps(
        {
            "tool": "check_policy_updates",
            "topic": policy_topic,
            "local_documents": matching,
            "live_portal_status": live.get("status"),
            "live_portal_url": live.get("final_url", "https://www.stthomas.edu/catalog/graduate-catalog/"),
            "checked_at": datetime.now(timezone.utc).isoformat(),
        }
    )


@mcp.tool()
def compare_policy_versions(topic: str, unit: str = "") -> str:
    """Identify and compare academic-year editions and superseded policy documents."""
    manifest = rag.rag_index.load_manifest()
    superseded = [
        {
            "document_id": d["document_id"],
            "title": d["title"],
            "academic_unit": d["academic_unit"],
            "academic_year": d["academic_year"],
            "superseded_status": d.get("superseded_status"),
            "superseded_by": d.get("superseded_by_document_id"),
            "supersedes": d.get("supersedes_document_id"),
        }
        for d in manifest.get("documents", [])
        if d.get("superseded_status") == "superseded" or d.get("supersedes_document_id")
    ]
    return json.dumps(
        {
            "tool": "compare_policy_versions",
            "topic": topic,
            "unit": unit,
            "version_relationships": superseded,
            "policy_205_206_discrepancy": manifest.get("policy_205_206_verification", {}),
            "note": "Catalog year applicability depends on a student's admission term; confirm with the Registrar or academic unit when editions differ.",
        }
    )


if __name__ == "__main__":
    mcp.run()
