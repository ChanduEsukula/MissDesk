"""Incremental, reproducible Document Intelligence Pipeline for MissDesk.

Discovers and ingests University of St. Thomas graduate catalogs and handbooks
from the local Catalogues directory alongside existing official policy sources.

Features:
- Never modifies or deletes original source PDFs.
- Exact SHA-256 deduplication against existing manifest entries.
- Automatic metadata detection (college, department, degree level, academic year,
  effective/publication dates, course codes, table count, version).
- Selective Tesseract OCR ONLY for scanned/image pages with < 80 extracted chars.
- Superseded edition detection (e.g., SoED 2026-2027 supersedes 2025-2026).
- Produces data/ingestion_quality_report.json and updates source_manifest.json.
"""
import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import pymupdf

BASE_DIR = Path(__file__).resolve().parent
POLICIES_DIR = BASE_DIR / "data" / "policies"
MANIFEST_PATH = BASE_DIR / "source_manifest.json"
REPORT_PATH = BASE_DIR / "data" / "ingestion_quality_report.json"
DEFAULT_CATALOGUES_DIR = Path(
    os.getenv("MISSDESK_CATALOGUES_DIR", "/Users/chanduesukula/Downloads/Catalogues")
)

COURSE_CODE_RE = re.compile(r"\b([A-Z]{3,4})\s+(\d{3}[A-Z]?)\b")
ACADEMIC_YEAR_RE = re.compile(r"\b(20\d{2})\s*[-–]\s*(20\d{2}|\d{2})\b")
DATE_RE = re.compile(
    r"\b(?:Updated|Date|Effective|Revised)?\s*:?\s*"
    r"((?:January|February|March|April|May|June|July|August|September|October|November|December)\s+\d{1,2},?\s+20\d{2})\b",
    re.I,
)

# Curated canonical metadata mapping for the 9 UST Catalogues PDFs (official URLs only when verified).
CATALOG_METADATA_HINTS: Dict[str, Dict[str, Any]] = {
    "2026-2027-SPSSOD-graduate-catalog_20260910-1.pdf": {
        "document_id": "spssod-grad-catalog-2026-27",
        "title": "Saint Paul Seminary School of Divinity Graduate Catalog (2026–2027)",
        "academic_unit": "Saint Paul Seminary School of Divinity",
        "department": "Theology & Divinity",
        "applicable_program": "Graduate Theology & Divinity Programs (M.Div., M.A., M.A.P.L.)",
        "degree_level": "Graduate / Master's",
        "academic_year": "2026-2027",
        "official_source_url": "https://www.stthomas.edu/catalog/graduate-catalog/",
        "local_filename": "spssod-grad-catalog-2026-27.pdf",
    },
    "CASGraduateStudentHandbookandCourseCatalog.pdf": {
        "document_id": "cas-grad-handbook-catalog-2026-27",
        "title": "College of Arts and Sciences Graduate Student Handbook and Course Catalog (2026–2027)",
        "academic_unit": "College of Arts and Sciences",
        "department": "Arts & Sciences (Music Education, Art History, English, Catholic Studies, Theology)",
        "applicable_program": "CAS Graduate Programs (M.A., M.A.M.E., Certificates)",
        "degree_level": "Graduate / Master's",
        "academic_year": "2026-2027",
        "official_source_url": "https://cas.stthomas.edu/academics/graduate-programs/",
        "local_filename": "cas-grad-handbook-catalog-2026-27.pdf",
    },
    "coe-graduate-course-catalog.pdf": {
        "document_id": "coe-grad-course-catalog-dup",
        "title": "College of Engineering Graduate Course Catalog",
        "academic_unit": "College of Engineering",
        "department": "Engineering & Software Engineering and Data Science (SEIS)",
        "applicable_program": "Engineering, Software Engineering, Data Science, AI, Mechanical Engineering",
        "degree_level": "Graduate / Master's",
        "academic_year": "2026-2027",
        "official_source_url": "https://engineering.stthomas.edu/",
        "local_filename": "coe-grad-course-catalog.pdf",
    },
    "coe-graduate-policy-handbook (1).pdf": {
        "document_id": "coe-grad-policy-handbook-dup",
        "title": "College of Engineering Graduate Policy Handbook",
        "academic_unit": "College of Engineering",
        "department": "Engineering & Software Engineering and Data Science (SEIS)",
        "applicable_program": "Engineering, Software Engineering, Data Science, AI, Mechanical Engineering",
        "degree_level": "Graduate / Master's",
        "academic_year": "2026-2027",
        "official_source_url": "https://engineering.stthomas.edu/",
        "local_filename": "coe-grad-policy-handbook-current.pdf",
    },
    "mfcoh-grad-course-catalog.pdf": {
        "document_id": "mfcoh-grad-course-catalog-2026-27",
        "title": "Morrison Family College of Health Graduate Programs Catalog (2026–2027)",
        "academic_unit": "Morrison Family College of Health",
        "department": "Health, Nursing, Public Health, Social Work & Professional Psychology",
        "applicable_program": "MFCoH Graduate Programs (MSN, MPH, MSW, DSW, Psy.D., M.A. Counseling Psychology)",
        "degree_level": "Graduate / Master's & Doctoral",
        "academic_year": "2026-2027",
        "official_source_url": "https://health.stthomas.edu/",
        "local_filename": "mfcoh-grad-course-catalog-2026-27.pdf",
    },
    "ocb-graduate-programs-catalog-26-27.pdf": {
        "document_id": "ocb-grad-programs-catalog-2026-27",
        "title": "Opus College of Business Graduate Programs Catalog (2026–2027)",
        "academic_unit": "Opus College of Business",
        "department": "Business, MBA, Accountancy, Business Analytics, Health Care MBA",
        "applicable_program": "Opus College of Business Graduate Programs (MBA, M.S., Certificates)",
        "degree_level": "Graduate / Master's",
        "academic_year": "2026-2027",
        "official_source_url": "https://business.stthomas.edu/",
        "local_filename": "ocb-grad-programs-catalog-2026-27.pdf",
    },
    "soed-2026-27-graduate-catalog-20260823.pdf": {
        "document_id": "soed-grad-catalog-2026-27",
        "title": "School of Education Graduate Catalog (2026–2027)",
        "academic_unit": "School of Education",
        "department": "Teacher Education, Leadership, Special Education",
        "applicable_program": "School of Education Graduate Programs (M.A., M.A.T., Ed.S., Ed.D., Licensure)",
        "degree_level": "Graduate / Master's & Doctoral",
        "academic_year": "2026-2027",
        "official_source_url": "https://education.stthomas.edu/",
        "local_filename": "soed-grad-catalog-2026-27.pdf",
    },
    "soed-2026-27-graduate-policy-handbook-20260823.pdf": {
        "document_id": "soed-grad-policy-handbook-2026-27",
        "title": "School of Education Graduate Policy Handbook (2026–2027)",
        "academic_unit": "School of Education",
        "department": "School of Education Graduate Programs",
        "applicable_program": "School of Education Graduate Programs (M.A., M.A.T., Ed.S., Ed.D.)",
        "degree_level": "Graduate / Master's & Doctoral",
        "academic_year": "2026-2027",
        "official_source_url": "https://education.stthomas.edu/",
        "local_filename": "soed-grad-policy-handbook-2026-27.pdf",
        "supersedes": "soed-grad-policy-handbook-2025-26",
    },
    "sol-graduate-catalog.pdf": {
        "document_id": "sol-grad-catalog-2026-27",
        "title": "School of Law Graduate Catalogue (2026–2027)",
        "academic_unit": "School of Law",
        "department": "School of Law",
        "applicable_program": "School of Law Programs (J.D., LL.M., M.S.L.)",
        "degree_level": "Graduate / Professional (J.D., LL.M., M.S.L.)",
        "academic_year": "2026-2027",
        "official_source_url": "https://law.stthomas.edu/",
        "local_filename": "sol-grad-catalog-2026-27.pdf",
    },
}


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for block in iter(lambda: fh.read(65536), b""):
            h.update(block)
    return h.hexdigest()


def _detect_academic_year(text: str, fallback: str = "2026-2027") -> str:
    m = ACADEMIC_YEAR_RE.search(text or "")
    if not m:
        return fallback
    y1, y2 = m.group(1), m.group(2)
    if len(y2) == 2:
        y2 = y1[:2] + y2
    return f"{y1}-{y2}"


def _detect_pub_date(text: str) -> Optional[str]:
    m = DATE_RE.search(text or "")
    return m.group(1).strip() if m else None


def _ocr_single_page(page: pymupdf.Page) -> str:
    """Run local Tesseract OCR on a single low-text PDF page containing raster images."""
    if not shutil.which("tesseract"):
        return ""
    try:
        pix = page.get_pixmap(dpi=220)
        with tempfile.NamedTemporaryFile(suffix=".png", delete=True) as tmp:
            pix.save(tmp.name)
            proc = subprocess.run(
                ["tesseract", tmp.name, "stdout", "--psm", "6"],
                capture_output=True,
                text=True,
                timeout=30,
            )
            return proc.stdout.strip() if proc.returncode == 0 else ""
    except Exception:
        return ""


def inspect_pdf_quality(pdf_path: Path, doc_id: str, run_ocr: bool = True) -> Dict[str, Any]:
    """Analyze extraction quality, tables, courses, and run selective OCR where needed."""
    doc = pymupdf.open(pdf_path)
    num_pages = len(doc)
    total_chars = 0
    empty_pages = 0
    ocr_required = 0
    ocr_completed = 0
    tables_count = 0
    courses_found: set = set()
    warnings: List[str] = []
    ocr_cache: Dict[str, str] = {}
    first_pages_text = ""

    ocr_cache_path = POLICIES_DIR / f"{doc_id}.ocr.json"
    if ocr_cache_path.exists():
        try:
            ocr_cache = json.loads(ocr_cache_path.read_text(encoding="utf-8"))
        except Exception:
            ocr_cache = {}

    for idx, page in enumerate(doc, start=1):
        txt = page.get_text("text", sort=True) or ""
        if idx <= 3:
            first_pages_text += "\n" + txt
        if len(txt.strip()) < 80:
            images = page.get_images(full=False)
            if images:
                ocr_required += 1
                cached = ocr_cache.get(str(idx))
                if cached:
                    txt = cached
                    ocr_completed += 1
                elif run_ocr:
                    ocr_txt = _ocr_single_page(page)
                    if len(ocr_txt.strip()) >= 30:
                        txt = ocr_txt
                        ocr_cache[str(idx)] = ocr_txt
                        ocr_completed += 1
                    else:
                        warnings.append(f"Page {idx}: image/cover page with <30 OCR chars.")
            else:
                empty_pages += 1
        total_chars += len(txt)
        for m in COURSE_CODE_RE.finditer(txt):
            courses_found.add(f"{m.group(1)} {m.group(2)}")
        # Count structured tables safely
        try:
            tabs = page.find_tables()
            if tabs and tabs.tables:
                tables_count += len(tabs.tables)
        except Exception:
            pass

    doc.close()

    if ocr_cache:
        POLICIES_DIR.mkdir(parents=True, exist_ok=True)
        ocr_cache_path.write_text(json.dumps(ocr_cache, indent=2), encoding="utf-8")

    chars_per_page = round(total_chars / max(1, num_pages), 1)
    quality_usable = chars_per_page >= 150.0
    if not quality_usable:
        warnings.append(f"Low average text density ({chars_per_page} chars/page).")

    return {
        "num_pages": num_pages,
        "char_count": total_chars,
        "chars_per_page": chars_per_page,
        "empty_page_count": empty_pages,
        "ocr_required_pages": ocr_required,
        "ocr_completed_pages": ocr_completed,
        "tables_extracted": tables_count,
        "courses_detected": len(courses_found),
        "sample_courses": sorted(courses_found)[:12],
        "detected_academic_year": _detect_academic_year(first_pages_text),
        "detected_pub_date": _detect_pub_date(first_pages_text),
        "quality_usable": quality_usable,
        "extraction_warnings": warnings,
    }


def _enrich_existing_doc_metadata(doc: Dict[str, Any]) -> Dict[str, Any]:
    """Ensure existing manifest entries have the new university-wide metadata schema."""
    doc.setdefault("university", "University of St. Thomas, Minnesota")
    doc.setdefault("department", doc.get("academic_unit", "University-Wide"))
    doc.setdefault("degree_level", "Graduate")
    doc.setdefault("document_version", doc.get("academic_year", "2026-2027"))
    doc.setdefault("tables_extracted", 0)
    doc.setdefault("courses_detected", 0)
    doc.setdefault("supersedes_document_id", None)
    doc.setdefault("superseded_by_document_id", None)
    return doc


def run_ingestion(catalogues_dir: Path = DEFAULT_CATALOGUES_DIR, run_ocr: bool = True) -> Dict[str, Any]:
    """Incrementally ingest PDFs from catalogues_dir into data/policies/ and update source_manifest.json."""
    POLICIES_DIR.mkdir(parents=True, exist_ok=True)
    if MANIFEST_PATH.exists():
        manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    else:
        manifest = {"institution": "University of St. Thomas (Minnesota)", "documents": []}

    existing_docs: List[Dict[str, Any]] = [_enrich_existing_doc_metadata(d) for d in manifest.get("documents", [])]
    docs_by_id: Dict[str, Dict[str, Any]] = {d["document_id"]: d for d in existing_docs}
    docs_by_sha: Dict[str, str] = {
        d["sha256"]: d["document_id"]
        for d in existing_docs
        if d.get("sha256") and not d.get("duplicate_of")
    }

    discovered_pdfs = sorted(catalogues_dir.glob("*.pdf")) if catalogues_dir.exists() else []
    duplicates_found: List[Dict[str, Any]] = []
    newly_ingested: List[Dict[str, Any]] = []
    skipped_already_ingested: List[str] = []
    superseded_relations: List[Dict[str, str]] = []
    extraction_failures: List[Dict[str, Any]] = []
    missing_metadata: List[Dict[str, Any]] = []

    now_iso = datetime.now(timezone.utc).isoformat()

    for pdf_path in discovered_pdfs:
        fname = pdf_path.name
        checksum = sha256_file(pdf_path)
        hint = CATALOG_METADATA_HINTS.get(fname, {})
        doc_id = hint.get("document_id") or re.sub(r"[^a-z0-9]+", "-", pdf_path.stem.lower()).strip("-")

        # 1. Exact SHA-256 duplicate check against a DIFFERENT document_id
        if checksum in docs_by_sha and docs_by_sha[checksum] != doc_id:
            dup_target = docs_by_sha[checksum]
            duplicates_found.append(
                {
                    "source_filename": fname,
                    "sha256": checksum,
                    "duplicate_of": dup_target,
                    "action": "skipped_exact_duplicate",
                }
            )
            continue

        # 2. Incremental check: already ingested with identical checksum
        if doc_id in docs_by_id and docs_by_id[doc_id].get("sha256") == checksum:
            local_dest = POLICIES_DIR / docs_by_id[doc_id]["local_filename"]
            if local_dest.exists():
                skipped_already_ingested.append(doc_id)
                continue

        # 3. Copy untouched source PDF into gitignored data/policies/
        local_name = hint.get("local_filename") or f"{doc_id}.pdf"
        dest_path = POLICIES_DIR / local_name
        shutil.copy2(pdf_path, dest_path)

        try:
            q = inspect_pdf_quality(dest_path, doc_id, run_ocr=run_ocr)
        except Exception as exc:
            extraction_failures.append({"source_filename": fname, "document_id": doc_id, "error": str(exc)})
            continue

        academic_year = hint.get("academic_year") or q["detected_academic_year"]
        pub_date = q["detected_pub_date"]
        source_url = hint.get("official_source_url") or "https://www.stthomas.edu/catalog/graduate-catalog/"

        record: Dict[str, Any] = {
            "document_id": doc_id,
            "title": hint.get("title") or pdf_path.stem.replace("-", " ").replace("_", " ").title(),
            "university": "University of St. Thomas, Minnesota",
            "academic_unit": hint.get("academic_unit") or "University-Wide",
            "department": hint.get("department") or hint.get("academic_unit") or "University-Wide",
            "applicable_program": hint.get("applicable_program") or "Graduate Programs",
            "degree_level": hint.get("degree_level") or "Graduate",
            "document_type": "pdf",
            "original_url": source_url,
            "final_resolved_url": source_url,
            "source_origin": f"local_catalogues:{fname}",
            "academic_year": academic_year,
            "document_version": academic_year,
            "publication_date": pub_date,
            "effective_date": pub_date,
            "retrieval_timestamp": now_iso,
            "local_filename": local_name,
            "sha256": checksum,
            "num_pages": q["num_pages"],
            "char_count": q["char_count"],
            "chars_per_page": q["chars_per_page"],
            "empty_page_count": q["empty_page_count"],
            "ocr_required_pages": q["ocr_required_pages"],
            "ocr_completed_pages": q["ocr_completed_pages"],
            "tables_extracted": q["tables_extracted"],
            "courses_detected": q["courses_detected"],
            "quality_usable": q["quality_usable"],
            "extraction_warnings": q["extraction_warnings"],
            "extraction_status": "ok" if q["quality_usable"] else "extraction_warning",
            "version_status": "current_edition",
            "superseded_status": "not_superseded",
            "supersedes_document_id": hint.get("supersedes"),
            "superseded_by_document_id": None,
            "conflicting_source_flag": False,
            "duplicate_of": None,
            "review_notes": (
                f"Ingested from official UST catalog PDF ({fname}); "
                f"{q['num_pages']} pages, {q['courses_detected']} course codes, {q['tables_extracted']} tables detected."
            ),
        }

        if not pub_date:
            missing_metadata.append({"document_id": doc_id, "missing_fields": ["publication_date"]})

        docs_by_id[doc_id] = record
        docs_by_sha[checksum] = doc_id
        newly_ingested.append(record)

    # Apply superseded relationships cleanly
    for doc in docs_by_id.values():
        sup_target = doc.get("supersedes_document_id")
        if sup_target and sup_target in docs_by_id:
            old_doc = docs_by_id[sup_target]
            old_doc["superseded_status"] = "superseded"
            old_doc["version_status"] = "superseded_historical"
            old_doc["superseded_by_document_id"] = doc["document_id"]
            superseded_relations.append(
                {
                    "newer_document_id": doc["document_id"],
                    "newer_year": doc.get("academic_year", ""),
                    "superseded_document_id": sup_target,
                    "superseded_year": old_doc.get("academic_year", ""),
                }
            )

    # Rebuild ordered document list
    final_docs = list(docs_by_id.values())
    ok_docs = [d for d in final_docs if d.get("extraction_status") == "ok" and not d.get("duplicate_of")]
    unavail_docs = [d for d in final_docs if d.get("extraction_status") != "ok"]
    total_pages_ok = sum(int(d.get("num_pages") or 0) for d in ok_docs)

    manifest["generated_at"] = now_iso
    manifest["total_sources_cataloged"] = len(final_docs)
    manifest["downloaded_ok"] = len(ok_docs)
    manifest["unavailable_or_skipped"] = len(unavail_docs)
    manifest["total_pages_ok"] = total_pages_ok
    manifest["documents"] = final_docs
    MANIFEST_PATH.write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    # Compute academic year coverage and version conflicts
    year_coverage: Dict[str, int] = {}
    unit_years: Dict[str, set] = {}
    for d in ok_docs:
        yr = d.get("academic_year") or "unknown"
        year_coverage[yr] = year_coverage.get(yr, 0) + 1
        unit_years.setdefault(d.get("academic_unit", "University-Wide"), set()).add(yr)
    conflicting_versions = [
        {"academic_unit": u, "academic_years": sorted(yrs)}
        for u, yrs in sorted(unit_years.items())
        if len(yrs) > 1
    ]

    report = {
        "generated_at": now_iso,
        "catalogues_dir": str(catalogues_dir),
        "catalogues_pdfs_discovered": len(discovered_pdfs),
        "newly_ingested_count": len(newly_ingested),
        "already_ingested_skipped_count": len(skipped_already_ingested),
        "exact_duplicates_skipped": duplicates_found,
        "total_manifest_documents": len(final_docs),
        "total_usable_documents": len(ok_docs),
        "total_pages_processed": total_pages_ok,
        "total_tables_extracted": sum(int(d.get("tables_extracted") or 0) for d in ok_docs),
        "total_courses_detected": sum(int(d.get("courses_detected") or 0) for d in ok_docs),
        "total_ocr_pages_completed": sum(int(d.get("ocr_completed_pages") or 0) for d in ok_docs),
        "extraction_failures": extraction_failures,
        "superseded_relationships": superseded_relations,
        "academic_year_coverage": year_coverage,
        "conflicting_versions": conflicting_versions,
        "missing_metadata": missing_metadata,
        "newly_ingested_documents": [
            {
                "document_id": d["document_id"],
                "title": d["title"],
                "academic_unit": d["academic_unit"],
                "academic_year": d["academic_year"],
                "num_pages": d["num_pages"],
                "courses_detected": d["courses_detected"],
                "tables_extracted": d["tables_extracted"],
                "ocr_completed_pages": d["ocr_completed_pages"],
                "chars_per_page": d["chars_per_page"],
            }
            for d in newly_ingested
        ],
    }
    REPORT_PATH.write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Incremental UST Catalog & Policy Ingestion")
    parser.add_argument("--catalogues-dir", type=Path, default=DEFAULT_CATALOGUES_DIR)
    parser.add_argument("--no-ocr", action="store_true")
    args = parser.parse_args()
    rep = run_ingestion(catalogues_dir=args.catalogues_dir, run_ocr=not args.no_ocr)
    print(json.dumps(rep, indent=2))
