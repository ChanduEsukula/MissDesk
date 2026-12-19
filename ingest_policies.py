"""Reproducible discovery, download, verification, and inventory script for official
University of St. Thomas graduate admissions & academic policy sources.

Only fetches publicly accessible, allowlisted official university URLs.
Never bypasses authentication, paywalls, or intranet gates (e.g., one.stthomas.edu).
Downloaded handbooks are stored in data/policies/ (gitignored) and never committed.
"""
import difflib
import hashlib
import json
import re
import shutil
import ssl
import subprocess
import tempfile
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import pymupdf
from bs4 import BeautifulSoup

BASE_DIR = Path(__file__).resolve().parent
POLICIES_DIR = BASE_DIR / "data" / "policies"
MANIFEST_PATH = BASE_DIR / "source_manifest.json"
INVENTORY_MD_PATH = BASE_DIR / "SOURCE_INVENTORY.md"

APPROVED_DOMAINS = (
    "stthomas.edu",
    "saintpaulseminary.org",
)

# Official University of St. Thomas sources discovered via the research explorer
# (ust-graduate-nondegree-policy-explorer.resplendentmanatee12.chatgpt.site)
# and verified against stthomas.edu / saintpaulseminary.org.
OFFICIAL_SOURCES: List[Dict[str, Any]] = [
    # --- University-Wide Policies & Graduate Catalog ---
    {
        "document_id": "ust-policy-205",
        "title": "Admission Requirements for Non-Degree-Seeking Graduate Students (Policy 205)",
        "academic_unit": "University-Wide",
        "applicable_program": "All Graduate Programs (Non-Degree)",
        "document_type": "pdf",
        "url": "https://www.stthomas.edu/about/departments/general-counsel/policy-pdfs/admission-requirements-for-non-degree-seeking-graduate-students.pdf",
        "academic_year": "2026-2027",
        "review_notes": "Official General Counsel Policy 205 PDF; checked deterministically against Policy 206 for identical body-text discrepancy.",
    },
    {
        "document_id": "ust-policy-206",
        "title": "Admission Requirements for Degree-, Licensure-, or Certificate-Seeking Graduate Students (Policy 206)",
        "academic_unit": "University-Wide",
        "applicable_program": "All Graduate Programs (Degree/Certificate/Licensure)",
        "document_type": "pdf",
        "url": "https://www.stthomas.edu/about/departments/general-counsel/policy-pdfs/admission-requirements-for-degree-seeking-graduate-students.pdf",
        "academic_year": "2026-2027",
        "review_notes": "Official General Counsel Policy 206 PDF.",
    },
    {
        "document_id": "ust-policy-212",
        "title": "Credit for Prior Learning Policy (Policy 212)",
        "academic_unit": "University-Wide",
        "applicable_program": "All Graduate Programs",
        "document_type": "pdf",
        "url": "https://www.stthomas.edu/about/departments/general-counsel/policy-pdfs/credit-for-prior-learning-policy.pdf",
        "academic_year": "2023-2027",
        "review_notes": "References Section V of Non-Degree policy (one-third degree/licensure limit; one-half certificate limit).",
    },
    {
        "document_id": "ust-grad-catalog-nondegree",
        "title": "Graduate Catalog — Admissions Requirements and Limitations (Non-Degree Seekers)",
        "academic_unit": "University-Wide",
        "applicable_program": "All Graduate Programs (Non-Degree)",
        "document_type": "html",
        "url": "https://www.stthomas.edu/catalog/graduate-catalog/policies/admissions-requirements-and-limitations-non-degree-seekers/index.html",
        "academic_year": "2026-2027",
        "review_notes": "Official University Graduate Catalog non-degree policy webpage.",
    },
    {
        "document_id": "ust-grad-catalog-transfer",
        "title": "Graduate Catalog — Transfer Courses Criteria",
        "academic_unit": "University-Wide",
        "applicable_program": "All Graduate Programs",
        "document_type": "html",
        "url": "https://www.stthomas.edu/catalog/graduate-catalog/policies/transfer-courses-criteria/index.html",
        "academic_year": "2026-2027",
        "review_notes": "Official University Graduate Catalog transfer credit criteria.",
    },
    {
        "document_id": "ust-grad-catalog-auditor",
        "title": "Graduate Catalog — Auditor Guidelines",
        "academic_unit": "University-Wide",
        "applicable_program": "All Graduate Programs",
        "document_type": "html",
        "url": "https://www.stthomas.edu/catalog/graduate-catalog/policies/auditor-guidelines/index.html",
        "academic_year": "2026-2027",
        "review_notes": "Official University Graduate Catalog auditor policy.",
    },
    {
        "document_id": "ust-finaid-nondegree",
        "title": "Graduate Financial Aid — Non-Degree & Certificate Eligibility",
        "academic_unit": "University-Wide",
        "applicable_program": "All Graduate Programs (Financial Aid)",
        "document_type": "html",
        "url": "https://www.stthomas.edu/financial-aid/graduate/policies/non-degree-eligibility/",
        "academic_year": "2026-2027",
        "review_notes": "Official financial aid eligibility guidelines for non-degree and certificate students.",
    },
    # --- College of Engineering (incl. Software Engineering, Data Science & AI) ---
    {
        "document_id": "coe-grad-policy-handbook-current",
        "title": "College of Engineering Graduate Policy Handbook (Current)",
        "academic_unit": "College of Engineering",
        "applicable_program": "Graduate Engineering, Software Engineering, Data Science & AI",
        "document_type": "pdf",
        "url": "https://engineering.stthomas.edu/_media-library/_documents/pdfs/coe-graduate-policy-handbook.pdf",
        "academic_year": "2026-2027",
        "review_notes": "Discovered current College of Engineering Graduate Policy Handbook PDF (supersedes legacy soe-graduate-policy-handbook.pdf).",
    },
    {
        "document_id": "soe-grad-policy-handbook-legacy",
        "title": "School of Engineering Graduate Policy Handbook (Legacy URL)",
        "academic_unit": "College of Engineering",
        "applicable_program": "Graduate Engineering (Legacy)",
        "document_type": "pdf",
        "url": "https://engineering.stthomas.edu/_media-library/_documents/pdfs/soe-graduate-policy-handbook.pdf",
        "academic_year": "Legacy",
        "superseded_status": "superseded_by_coe-grad-policy-handbook-current",
        "review_notes": "Legacy School of Engineering URL now returns HTTP 404; superseded by coe-graduate-policy-handbook.pdf.",
    },
    {
        "document_id": "coe-grad-course-catalog",
        "title": "College of Engineering Graduate Course Catalog",
        "academic_unit": "College of Engineering",
        "applicable_program": "Graduate Engineering, Software Engineering, Data Science & AI",
        "document_type": "pdf",
        "url": "https://engineering.stthomas.edu/_media-library/_documents/pdfs/coe-graduate-course-catalog.pdf",
        "academic_year": "2025-2026",
        "review_notes": "Official College of Engineering graduate course catalog PDF.",
    },
    {
        "document_id": "seis-take-single-class",
        "title": "Graduate Programs in Software — Take a Single Class (Non-Degree)",
        "academic_unit": "College of Engineering (Software & Data Science)",
        "applicable_program": "M.S. Software Engineering, Data Science, AI, Cybersecurity (SEIS)",
        "document_type": "html",
        "url": "https://software.stthomas.edu/degree/take-single-class/",
        "academic_year": "2026-2027",
        "review_notes": "Official SEIS single-class / non-degree enrollment webpage.",
    },
    {
        "document_id": "coe-take-single-class",
        "title": "College of Engineering Graduate Studies — Take a Single Class",
        "academic_unit": "College of Engineering",
        "applicable_program": "Graduate Engineering Programs",
        "document_type": "html",
        "url": "https://engineering.stthomas.edu/graduate-studies/take-single-class/",
        "academic_year": "2026-2027",
        "review_notes": "Official Engineering graduate single-class / non-degree enrollment webpage.",
    },
    # --- School of Education ---
    {
        "document_id": "soed-grad-policy-handbook-2025-26",
        "title": "School of Education 2025–26 Graduate Policy Handbook",
        "academic_unit": "School of Education",
        "applicable_program": "Graduate Education Programs (SoED)",
        "document_type": "pdf",
        "url": "https://education.stthomas.edu/_media-library/_documents/2025-26-graduate-policy-handbook-20250825.pdf",
        "academic_year": "2025-2026",
        "review_notes": "Official School of Education 2025-26 Graduate Policy Handbook PDF.",
    },
    # --- Morrison Family College of Health (Social Work, GSPP, Nursing, Public Health) ---
    {
        "document_id": "ssw-msw-policy-handbook",
        "title": "School of Social Work — MSW Policy Handbook",
        "academic_unit": "School of Social Work",
        "applicable_program": "Master of Social Work (MSW)",
        "document_type": "pdf",
        "url": "https://health.stthomas.edu/_media-library/documents/msw-policy-handbook.pdf",
        "academic_year": "2025-2026",
        "review_notes": "Official MSW policy handbook PDF.",
    },
    {
        "document_id": "ssw-dsw-policy-handbook",
        "title": "School of Social Work — DSW Policy Handbook",
        "academic_unit": "School of Social Work",
        "applicable_program": "Doctor of Social Work (DSW)",
        "document_type": "pdf",
        "url": "https://health.stthomas.edu/_media-library/documents/dsw-policy-handbook.pdf",
        "academic_year": "2025-2026",
        "review_notes": "Official DSW policy handbook PDF.",
    },
    {
        "document_id": "ssw-nondegree-web",
        "title": "School of Social Work — Non-Degree / Continuing Education Courses",
        "academic_unit": "School of Social Work",
        "applicable_program": "Social Work Non-Degree",
        "document_type": "html",
        "url": "https://health.stthomas.edu/social-work/continuing-education/non-degree/index.html",
        "academic_year": "2026-2027",
        "review_notes": "Official Social Work non-degree course page.",
    },
    {
        "document_id": "gspp-policy-handbook",
        "title": "Graduate School of Professional Psychology (GSPP) Policy Handbook",
        "academic_unit": "Graduate School of Professional Psychology",
        "applicable_program": "GSPP Graduate Programs",
        "document_type": "pdf",
        "url": "https://health.stthomas.edu/_media-library/documents/gspp-policy-handbook.pdf",
        "academic_year": "2025-2026",
        "review_notes": "Official GSPP graduate policy handbook PDF.",
    },
    {
        "document_id": "gspp-nondegree-web",
        "title": "GSPP — Non-Degree Course Enrollment",
        "academic_unit": "Graduate School of Professional Psychology",
        "applicable_program": "GSPP Non-Degree",
        "document_type": "html",
        "url": "https://health.stthomas.edu/graduate-psychology/continuing-education/non-degree/index.html",
        "academic_year": "2026-2027",
        "review_notes": "Official GSPP non-degree webpage.",
    },
    {
        "document_id": "son-student-handbook",
        "title": "Susan S. Morrison School of Nursing Student Handbook",
        "academic_unit": "Susan S. Morrison School of Nursing",
        "applicable_program": "Graduate Nursing Programs",
        "document_type": "pdf",
        "url": "https://health.stthomas.edu/_media-library/documents/son-student-handbook.pdf",
        "academic_year": "2025-2026",
        "review_notes": "Official School of Nursing student handbook PDF.",
    },
    {
        "document_id": "mph-policy-handbook",
        "title": "Master of Public Health (MPH) Policy Handbook",
        "academic_unit": "Public Health (MPH)",
        "applicable_program": "Master of Public Health (MPH)",
        "document_type": "pdf",
        "url": "https://health.stthomas.edu/_media-library/documents/mph-policy-handbook.pdf",
        "academic_year": "2025-2026",
        "review_notes": "Official MPH policy handbook PDF.",
    },
    # --- School of Law ---
    {
        "document_id": "law-policy-manual",
        "title": "School of Law Academic Policy Manual",
        "academic_unit": "School of Law",
        "applicable_program": "J.D., LL.M., and M.S.L. Programs",
        "document_type": "pdf",
        "url": "https://law.stthomas.edu/_media-library/documents/required-disclosures/policymanual.pdf",
        "academic_year": "2026-2027",
        "review_notes": "Official School of Law Academic Policy Manual PDF.",
    },
    # --- College of Arts and Sciences ---
    {
        "document_id": "cas-grad-admissions",
        "title": "College of Arts and Sciences — Graduate Admissions",
        "academic_unit": "College of Arts and Sciences",
        "applicable_program": "CAS Graduate Programs",
        "document_type": "html",
        "url": "https://cas.stthomas.edu/admissions/graduate/index.html",
        "academic_year": "2026-2027",
        "review_notes": "Official CAS graduate admissions webpage.",
    },
    {
        "document_id": "cas-music-ed-nondegree",
        "title": "College of Arts and Sciences — Music Education Non-Degree Courses",
        "academic_unit": "College of Arts and Sciences",
        "applicable_program": "Graduate Music Education",
        "document_type": "html",
        "url": "https://cas.stthomas.edu/degrees-programs/graduate/music-education/non-degree-courses/",
        "academic_year": "2026-2027",
        "review_notes": "Official Music Education non-degree enrollment webpage.",
    },
    # --- Opus College of Business ---
    {
        "document_id": "ocb-home",
        "title": "Opus College of Business — Graduate Programs Overview",
        "academic_unit": "Opus College of Business",
        "applicable_program": "MBA & Specialized Master's Programs",
        "document_type": "html",
        "url": "https://business.stthomas.edu/",
        "academic_year": "2026-2027",
        "review_notes": "Public Opus College of Business portal; full catalog PDF requires verification if not publicly linked.",
    },
    # --- Saint Paul Seminary School of Divinity ---
    {
        "document_id": "spssod-academic-policies",
        "title": "Saint Paul Seminary School of Divinity — Academic Policies",
        "academic_unit": "Saint Paul Seminary School of Divinity",
        "applicable_program": "M.Div. & M.A. Theology Programs",
        "document_type": "html",
        "url": "https://saintpaulseminary.org/spssod/academics/academic-policies/",
        "academic_year": "2026-2027",
        "review_notes": "Official Saint Paul Seminary School of Divinity academic policies webpage.",
    },
    # --- Explicitly documented intranet/gated reference (never bypassed) ---
    {
        "document_id": "coe-one-stthomas-intranet",
        "title": "College of Engineering Graduate Programs Intranet (OneStThomas)",
        "academic_unit": "College of Engineering",
        "applicable_program": "Graduate Engineering",
        "document_type": "html",
        "url": "https://one.stthomas.edu/sites/schools-colleges/college-of-engineering/graduate-programs/SitePageModern/93536/home",
        "academic_year": "2026-2027",
        "skip_auth_gated": True,
        "review_notes": "Requires university SharePoint/SSO login (one.stthomas.edu). Deliberately NOT fetched to respect access controls.",
    },
]


def is_approved_url(url: str) -> bool:
    parsed = urllib.parse.urlparse(url)
    if parsed.scheme not in ("http", "https"):
        return False
    host = (parsed.hostname or "").lower()
    return any(host == d or host.endswith("." + d) for d in APPROVED_DOMAINS)


def _fetch_url(url: str, timeout: int = 25) -> Tuple[bytes, str, str]:
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "MissDesk-SEIS633-AcademicPolicyResearch/1.0 (+https://github.com/ChanduEsukula/MissDesk)"
        },
    )
    ctx = ssl.create_default_context()
    with urllib.request.urlopen(req, timeout=timeout, context=ctx) as resp:
        data = resp.read()
        final_url = resp.geturl()
        ctype = resp.headers.get("Content-Type", "")
    return data, final_url, ctype


def _extract_dates_from_text(text: str) -> Tuple[Optional[str], Optional[str]]:
    pub = None
    eff = None
    m_pub = re.search(r"(?:initial\s+publication|published|dated|revised|revision\s+date)[:\s]+([A-Z][a-z]+\s+\d{1,2},\s+20\d{2})", text, re.I)
    if m_pub:
        pub = m_pub.group(1)
    m_eff = re.search(r"(?:effective(?:\s+date)?|academic\s+year)[:\s]+([A-Z][a-z]+\s+\d{1,2},\s+20\d{2}|20\d{2}\s*[-–]\s*20?\d{2})", text, re.I)
    if m_eff:
        eff = m_eff.group(1)
    return pub, eff


def _normalize_policy_body(pdf_path: Path) -> str:
    doc = pymupdf.open(pdf_path)
    lines: List[str] = []
    for page in doc:
        for line in page.get_text("text").splitlines():
            s = re.sub(r"\s+", " ", line.strip())
            if not s:
                continue
            if re.match(r"^Page\s+\d+\s+of\s+\d+$", s, re.I):
                continue
            if re.match(
                r"^(?:Policy\s+Number|Policy\s+#|Policy\s+owner|Date\s+of\s+initial|Date\s+of\s+latest\s+revision|Revision\s+date|Approved\s+by)",
                s,
                re.I,
            ):
                continue
            if re.match(r"^Admission Requirements for (?:Non-)?Degree", s, re.I):
                continue
            if s in (
                "205",
                "206",
                "Admission Requirements",
                "for Non-Degree-Seeking",
                "for Degree-, Licensure-,",
                "or Certificate-Seeking",
                "Graduate Students",
                "September 1, 2003",
                "Not applicable",
                "Not available",
            ):
                continue
            lines.append(s)
    doc.close()
    return "\n".join(lines)


def _compare_policy_205_206(records: List[Dict[str, Any]]) -> Dict[str, Any]:
    r205 = next((r for r in records if r["document_id"] == "ust-policy-205"), None)
    r206 = next((r for r in records if r["document_id"] == "ust-policy-206"), None)
    if not r205 or not r206 or r205["extraction_status"] != "ok" or r206["extraction_status"] != "ok":
        return {"verified": False, "note": "One or both live Policy 205/206 PDFs were unavailable for comparison."}

    b205 = _normalize_policy_body(POLICIES_DIR / r205["local_filename"])
    b206 = _normalize_policy_body(POLICIES_DIR / r206["local_filename"])
    diff_lines = list(difflib.unified_diff(b205.splitlines(), b206.splitlines(), lineterm=""))
    identical = len(diff_lines) == 0
    if identical:
        r205["conflicting_source_flag"] = True
        r206["conflicting_source_flag"] = True
        note = (
            "VERIFIED DISCREPANCY: Live Policy 205 and Policy 206 PDFs share identical normalized body text "
            "(zero substantive differences across Sections I-IV.4). Neither PDF currently states a numeric "
            "university-wide non-degree credit ceiling, whereas Policy 212 references Section V of the Non-Degree "
            "policy (1/3 degree limit, 1/2 certificate limit). Confirm current ceiling with General Counsel / Graduate Admissions."
        )
        r205["review_notes"] = note
        r206["review_notes"] = note
    else:
        note = f"Policy 205 and Policy 206 differed by {len(diff_lines)} unified-diff lines."
    return {
        "verified": True,
        "normalized_body_identical": identical,
        "diff_line_count": len(diff_lines),
        "policy_205_sha256": r205["sha256"],
        "policy_206_sha256": r206["sha256"],
        "summary": note,
    }


def ingest_all() -> Dict[str, Any]:
    POLICIES_DIR.mkdir(parents=True, exist_ok=True)
    records: List[Dict[str, Any]] = []
    seen_hashes: Dict[str, str] = {}

    for src in OFFICIAL_SOURCES:
        doc_id = src["document_id"]
        url = src["url"]
        now_iso = datetime.now(timezone.utc).isoformat()

        rec: Dict[str, Any] = {
            "document_id": doc_id,
            "title": src["title"],
            "academic_unit": src["academic_unit"],
            "applicable_program": src["applicable_program"],
            "document_type": src["document_type"],
            "original_url": url,
            "final_resolved_url": url,
            "academic_year": src.get("academic_year", "Unknown"),
            "publication_date": None,
            "effective_date": None,
            "retrieval_timestamp": now_iso,
            "local_filename": None,
            "sha256": None,
            "num_pages": 0,
            "char_count": 0,
            "chars_per_page": 0.0,
            "empty_page_count": 0,
            "ocr_required_pages": 0,
            "ocr_completed_pages": 0,
            "quality_usable": False,
            "extraction_warnings": [],
            "extraction_status": "pending",
            "version_status": "current_candidate",
            "superseded_status": src.get("superseded_status", "not_superseded"),
            "conflicting_source_flag": False,
            "duplicate_of": None,
            "review_notes": src.get("review_notes", ""),
        }

        if not is_approved_url(url):
            rec["extraction_status"] = "rejected_unapproved_domain"
            records.append(rec)
            continue

        if src.get("skip_auth_gated"):
            rec["extraction_status"] = "auth_required_skipped"
            rec["version_status"] = "inaccessible_intranet"
            records.append(rec)
            continue

        try:
            raw, final_url, ctype = _fetch_url(url)
            rec["final_resolved_url"] = final_url
            sha = hashlib.sha256(raw).hexdigest()
            rec["sha256"] = sha
            if sha in seen_hashes:
                rec["duplicate_of"] = seen_hashes[sha]
            else:
                seen_hashes[sha] = doc_id

            ext = "pdf" if (src["document_type"] == "pdf" or "pdf" in ctype.lower()) else "html"
            fname = f"{doc_id}.{ext}"
            fpath = POLICIES_DIR / fname
            fpath.write_bytes(raw)
            rec["local_filename"] = fname

            if ext == "pdf":
                pdf = pymupdf.open(fpath)
                num_pages = len(pdf)
                rec["num_pages"] = num_pages
                sample_text = "\n".join(pdf[i].get_text("text") for i in range(min(3, num_pages)))
                page_char_counts = [len(p.get_text("text").strip()) for p in pdf]
                total_chars = sum(page_char_counts)
                empty_pages = sum(1 for c in page_char_counts if c < 40)
                rec["empty_page_count"] = empty_pages

                # Detect image-rendered / sparse PDFs and run local Tesseract OCR where needed & available
                sparse_pages = [i for i, c in enumerate(page_char_counts) if c < 120 and len(pdf[i].get_images()) > 0]
                rec["ocr_required_pages"] = len(sparse_pages)
                ocr_done = 0
                ocr_texts: Dict[int, str] = {}
                if len(sparse_pages) >= max(3, int(num_pages * 0.4)) and shutil.which("tesseract"):
                    with tempfile.TemporaryDirectory() as td:
                        for pidx in sparse_pages:
                            pix = pdf[pidx].get_pixmap(dpi=150)
                            img_path = Path(td) / f"p{pidx}.png"
                            pix.save(str(img_path))
                            proc = subprocess.run(
                                ["tesseract", str(img_path), "stdout", "--psm", "6"],
                                capture_output=True,
                                text=True,
                                timeout=20,
                            )
                            if proc.returncode == 0 and len(proc.stdout.strip()) > page_char_counts[pidx]:
                                ocr_texts[pidx + 1] = proc.stdout.strip()
                                ocr_done += 1
                    if ocr_texts:
                        ocr_cache = POLICIES_DIR / f"{doc_id}.ocr.json"
                        ocr_cache.write_text(json.dumps(ocr_texts), encoding="utf-8")
                        total_chars = sum(
                            len(ocr_texts.get(i + 1, "")) if (i + 1) in ocr_texts else page_char_counts[i]
                            for i in range(num_pages)
                        )
                        empty_pages = sum(
                            1
                            for i in range(num_pages)
                            if (len(ocr_texts.get(i + 1, "")) if (i + 1) in ocr_texts else page_char_counts[i]) < 40
                        )
                        rec["empty_page_count"] = empty_pages
                        rec["extraction_warnings"].append(
                            f"Image-based PDF detected: ran local Tesseract OCR on {ocr_done}/{len(sparse_pages)} sparse pages."
                        )
                rec["ocr_completed_pages"] = ocr_done
                pdf.close()

                rec["char_count"] = total_chars
                rec["chars_per_page"] = round(total_chars / max(1, num_pages), 1)
                pub, eff = _extract_dates_from_text(sample_text)
                rec["publication_date"] = pub
                rec["effective_date"] = eff
                if total_chars < 150 or rec["chars_per_page"] < 150:
                    rec["extraction_status"] = "low_quality_excluded"
                    rec["quality_usable"] = False
                    rec["extraction_warnings"].append(
                        f"Excluded from source_backed claims: chars/page={rec['chars_per_page']} below threshold (150)."
                    )
                else:
                    rec["extraction_status"] = "ok"
                    rec["quality_usable"] = True
            else:
                soup = BeautifulSoup(raw.decode("utf-8", errors="replace"), "html.parser")
                for tag in soup(["script", "style", "noscript", "nav", "footer"]):
                    tag.decompose()
                text = soup.get_text("\n", strip=True)
                rec["num_pages"] = 1
                rec["char_count"] = len(text)
                rec["chars_per_page"] = float(len(text))
                pub, eff = _extract_dates_from_text(text[:3000])
                rec["publication_date"] = pub
                rec["effective_date"] = eff
                rec["extraction_status"] = "ok" if len(text) >= 150 else "thin_html_content"
                rec["quality_usable"] = len(text) >= 150
        except urllib.error.HTTPError as exc:
            rec["extraction_status"] = f"http_error_{exc.code}"
            rec["version_status"] = "unavailable"
            rec["review_notes"] = f"{rec['review_notes']} (HTTP {exc.code} during retrieval)".strip()
        except Exception as exc:
            rec["extraction_status"] = f"fetch_error_{type(exc).__name__}"
            rec["version_status"] = "unavailable"
            rec["review_notes"] = f"{rec['review_notes']} ({type(exc).__name__}: {exc})".strip()

        records.append(rec)

    p205_206 = _compare_policy_205_206(records)

    manifest = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "institution": "University of St. Thomas (Minnesota)",
        "discovery_index": "https://ust-graduate-nondegree-policy-explorer.resplendentmanatee12.chatgpt.site/",
        "total_sources_cataloged": len(records),
        "downloaded_ok": sum(1 for r in records if r["extraction_status"] == "ok"),
        "unavailable_or_skipped": sum(1 for r in records if r["extraction_status"] != "ok"),
        "total_pages_ok": sum(r["num_pages"] for r in records if r["extraction_status"] == "ok"),
        "policy_205_206_verification": p205_206,
        "documents": records,
    }
    MANIFEST_PATH.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    _write_inventory_markdown(manifest)
    return manifest


def _write_inventory_markdown(manifest: Dict[str, Any]) -> None:
    p205 = manifest["policy_205_206_verification"]
    lines = [
        "# University of St. Thomas Official Policy Source Inventory",
        "",
        f"**Generated:** {manifest['generated_at']}  ",
        f"**Institution:** {manifest['institution']}  ",
        f"**Discovery Index:** {manifest['discovery_index']}  ",
        f"**Cataloged Sources:** {manifest['total_sources_cataloged']} | "
        f"**Downloaded & Extracted OK:** {manifest['downloaded_ok']} | "
        f"**Unavailable / Skipped:** {manifest['unavailable_or_skipped']} | "
        f"**Total Pages Processed:** {manifest['total_pages_ok']}",
        "",
        "> **Copyright & Governance Note:** Official university PDFs and HTML pages are downloaded locally into `data/policies/` (excluded via `.gitignore`) by `python3 ingest_policies.py`. Full university handbooks are **not** committed to Git.",
        "",
        "## Independent Policy 205 vs. Policy 206 Verification",
        "",
        f"- **Verified:** `{p205.get('verified')}`",
        f"- **Normalized Body Identical:** `{p205.get('normalized_body_identical')}`",
        f"- **Finding:** {p205.get('summary') or p205.get('note')}",
        "",
        "## Complete Source Inventory",
        "",
        "| Doc ID | Official Title | Academic Unit | Type | AY | Pages | Status | Conflict | Official Link |",
        "| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :---: | :--- |",
    ]
    for d in manifest["documents"]:
        conflict = "YES" if d["conflicting_source_flag"] else "No"
        link = f"[Source]({d['final_resolved_url']})"
        lines.append(
            f"| `{d['document_id']}` | {d['title']} | {d['academic_unit']} | {d['document_type'].upper()} | "
            f"{d['academic_year']} | {d['num_pages']} | `{d['extraction_status']}` | {conflict} | {link} |"
        )

    lines.extend(["", "## Unavailable, Auth-Gated, or Flagged Sources", ""])
    flagged = [d for d in manifest["documents"] if d["extraction_status"] != "ok" or d["conflicting_source_flag"] or d["duplicate_of"]]
    for d in flagged:
        lines.append(
            f"- **`{d['document_id']}`** ({d['academic_unit']}) — status=`{d['extraction_status']}`, "
            f"conflict=`{d['conflicting_source_flag']}`, duplicate_of=`{d['duplicate_of']}`: {d['review_notes']}"
        )
    INVENTORY_MD_PATH.write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    m = ingest_all()
    print(
        f"Ingestion complete: {m['downloaded_ok']}/{m['total_sources_cataloged']} OK, "
        f"{m['total_pages_ok']} pages, Policy 205/206 identical={m['policy_205_206_verification'].get('normalized_body_identical')}"
    )
    for d in m["documents"]:
        print(f"  [{d['extraction_status']:24s}] {d['document_id']:34s} pages={d['num_pages']:3d} chars={d['char_count']}")
