"""Verified University of St. Thomas (Minnesota) Department Contact Directory & Router.

Governance rules:
- Only stores verified official University of St. Thomas departmental contacts.
- Never fabricates or guesses email addresses; if a department uses an official
  contact webpage or phone line instead of a public inbox, official_email is None.
- Separates verified university departmental recipients from the student demo allowlist.
"""
import re
from typing import Any, Dict, List, Optional, Tuple

VERIFIED_TIMESTAMP = "2026-12-20T19:00:00+00:00"

DEPARTMENTS: List[Dict[str, Any]] = [
    {
        "department_id": "grad_admissions",
        "department_name": "Graduate Admissions",
        "supported_topics": [
            "graduate admissions", "non-degree", "application", "transfer credits",
            "policy 205", "policy 206", "policy 212", "master's", "doctoral", "certificate",
        ],
        "official_email": "gradadmissions@stthomas.edu",
        "official_phone": "(651) 962-6150",
        "office_location": "Murray-Herrick Campus Center, St. Paul Campus",
        "official_webpage": "https://www.stthomas.edu/admissions/graduate/",
        "appointment_url": "https://go.oncehub.com/USTGraduateAdmissions",
        "source_url": "https://www.stthomas.edu/admissions/graduate/",
        "last_verified_timestamp": VERIFIED_TIMESTAMP,
        "verification_status": "verified_official",
        "authorized_recipient": True,
    },
    {
        "department_id": "undergrad_admissions",
        "department_name": "Undergraduate Admissions",
        "supported_topics": [
            "undergraduate admissions", "first-year", "freshman", "transfer undergraduate",
            "campus visit", "bachelor's", "high school", "act", "sat",
        ],
        "official_email": "admissions@stthomas.edu",
        "official_phone": "(651) 962-6150",
        "office_location": "Murray-Herrick Campus Center 202, St. Paul Campus",
        "official_webpage": "https://www.stthomas.edu/admissions/undergraduate/",
        "appointment_url": "https://www.stthomas.edu/admissions/undergraduate/visit/",
        "source_url": "https://www.stthomas.edu/admissions/undergraduate/",
        "last_verified_timestamp": VERIFIED_TIMESTAMP,
        "verification_status": "verified_official",
        "authorized_recipient": True,
    },
    {
        "department_id": "engineering_grad",
        "department_name": "College of Engineering Graduate Programs",
        "supported_topics": [
            "engineering", "mechanical engineering", "megr", "electrical engineering",
            "manufacturing", "systems engineering", "civil engineering", "calculus prerequisite",
            "stem engineering", "msme",
        ],
        "official_email": "gradengineering@stthomas.edu",
        "official_phone": "(651) 962-5750",
        "office_location": "O'Shaughnessy Science Hall (OSS), St. Paul Campus",
        "official_webpage": "https://engineering.stthomas.edu/",
        "appointment_url": "https://go.oncehub.com/USTGraduateAdmissions",
        "source_url": "https://engineering.stthomas.edu/",
        "last_verified_timestamp": VERIFIED_TIMESTAMP,
        "verification_status": "verified_official",
        "authorized_recipient": True,
    },
    {
        "department_id": "seis",
        "department_name": "Department of Software Engineering & Data Science (SEIS)",
        "supported_topics": [
            "software engineering", "data science", "seis", "artificial intelligence",
            "cybersecurity", "information technology graduate", "single software class",
            "ds", "info session", "info sesh", "ms data science", "ms ai",
        ],
        "official_email": "gradsoftware@stthomas.edu",
        "official_phone": "(651) 962-5500",
        "office_location": "O'Shaughnessy Science Hall (OSS) 302, St. Paul Campus",
        "official_webpage": "https://software.stthomas.edu/",
        "appointment_url": "https://go.oncehub.com/USTGraduateAdmissions",
        "source_url": "https://software.stthomas.edu/",
        "last_verified_timestamp": VERIFIED_TIMESTAMP,
        "verification_status": "verified_official",
        "authorized_recipient": True,
    },
    {
        "department_id": "oiss",
        "department_name": "Office of International Students and Scholars (OISS)",
        "supported_topics": [
            "international student", "f-1", "j-1", "visa", "i-20", "sevis", "opt", "cpt",
            "immigration", "work authorization", "passport", "english proficiency",
        ],
        "official_email": "oiss@stthomas.edu",
        "official_phone": "(651) 962-6650",
        "office_location": "Murray-Herrick Campus Center 212, St. Paul Campus",
        "official_webpage": "https://www.stthomas.edu/oiss/",
        "appointment_url": "https://www.stthomas.edu/oiss/",
        "source_url": "https://www.stthomas.edu/oiss/",
        "last_verified_timestamp": VERIFIED_TIMESTAMP,
        "verification_status": "verified_official",
        "authorized_recipient": True,
    },
    {
        "department_id": "registrar",
        "department_name": "Office of the Registrar",
        "supported_topics": [
            "registration", "transcript", "enrollment verification", "add/drop",
            "academic calendar", "course schedule", "auditor", "withdraw", "grade change",
            "catalog year", "transfer evaluation",
        ],
        "official_email": "registrar@stthomas.edu",
        "official_phone": "(651) 962-6700",
        "office_location": "Aquinas Hall 106, St. Paul Campus",
        "official_webpage": "https://www.stthomas.edu/registrar/",
        "appointment_url": None,
        "source_url": "https://www.stthomas.edu/registrar/",
        "last_verified_timestamp": VERIFIED_TIMESTAMP,
        "verification_status": "verified_official",
        "authorized_recipient": True,
    },
    {
        "department_id": "financial_aid",
        "department_name": "Financial Aid Office",
        "supported_topics": [
            "financial aid", "fafsa", "scholarship", "grant", "federal loan",
            "student loans", "fellowship", "assistantship", "non-degree aid",
        ],
        "official_email": "financialaid@stthomas.edu",
        "official_phone": "(651) 962-6550",
        "office_location": "Murray-Herrick Campus Center 110, St. Paul Campus",
        "official_webpage": "https://www.stthomas.edu/financialaid/",
        "appointment_url": "https://www.stthomas.edu/financialaid/",
        "source_url": "https://www.stthomas.edu/financialaid/",
        "last_verified_timestamp": VERIFIED_TIMESTAMP,
        "verification_status": "verified_official",
        "authorized_recipient": True,
    },
    {
        "department_id": "business_office",
        "department_name": "Business Office (Student Accounts)",
        "supported_topics": [
            "tuition", "billing", "payment plan", "student account", "balance",
            "refund", "1098-t", "fees", "cost per credit",
        ],
        "official_email": "busoffice@stthomas.edu",
        "official_phone": "(651) 962-6600",
        "office_location": "Aquinas Hall 110, St. Paul Campus",
        "official_webpage": "https://www.stthomas.edu/businessoffice/",
        "appointment_url": None,
        "source_url": "https://www.stthomas.edu/businessoffice/",
        "last_verified_timestamp": VERIFIED_TIMESTAMP,
        "verification_status": "verified_official",
        "authorized_recipient": True,
    },
    {
        "department_id": "academic_advising",
        "department_name": "Academic Counseling & Advising",
        "supported_topics": [
            "academic advising", "degree audit", "course planning", "probation",
            "major change", "prerequisites", "advisor",
        ],
        "official_email": "advising@stthomas.edu",
        "official_phone": "(651) 962-6300",
        "office_location": "Murray-Herrick Campus Center 110, St. Paul Campus",
        "official_webpage": "https://www.stthomas.edu/academics/advising/",
        "appointment_url": "https://www.stthomas.edu/academics/advising/",
        "source_url": "https://www.stthomas.edu/academics/advising/",
        "last_verified_timestamp": VERIFIED_TIMESTAMP,
        "verification_status": "verified_official",
        "authorized_recipient": True,
    },
    {
        "department_id": "career_development",
        "department_name": "Career Development Center",
        "supported_topics": [
            "career", "resume", "internship", "job search", "career fair", "interview",
        ],
        "official_email": "career@stthomas.edu",
        "official_phone": "(651) 962-6780",
        "office_location": "Murray-Herrick Campus Center 123, St. Paul Campus",
        "official_webpage": "https://www.stthomas.edu/careerdevelopment/",
        "appointment_url": "https://www.stthomas.edu/careerdevelopment/",
        "source_url": "https://www.stthomas.edu/careerdevelopment/",
        "last_verified_timestamp": VERIFIED_TIMESTAMP,
        "verification_status": "verified_official",
        "authorized_recipient": True,
    },
    {
        "department_id": "student_employment",
        "department_name": "Student Employment",
        "supported_topics": [
            "student employment", "on-campus job", "work study", "work-study", "payroll",
            "graduate assistantship", "part time", "part-time", "student jobs", "campus jobs",
            "part time jobs", "jobs",
        ],
        "official_email": "studentemployment@stthomas.edu",
        "official_phone": "(651) 962-6550",
        "office_location": "Murray-Herrick Campus Center 110, St. Paul Campus",
        "official_webpage": "https://www.stthomas.edu/financialaid/student-employment/",
        "appointment_url": None,
        "source_url": "https://www.stthomas.edu/financialaid/student-employment/",
        "last_verified_timestamp": VERIFIED_TIMESTAMP,
        "verification_status": "verified_official",
        "authorized_recipient": True,
    },
    {
        "department_id": "its",
        "department_name": "Information Technology Services (ITS)",
        "supported_topics": [
            "wifi", "password", "canvas", "murphy online", "tech support", "email account",
            "laptop", "software license", "it help desk",
        ],
        "official_email": "techdesk@stthomas.edu",
        "official_phone": "(651) 962-6230",
        "office_location": "O'Shaughnessy-Frey Library 103, St. Paul Campus",
        "official_webpage": "https://www.stthomas.edu/its/",
        "appointment_url": None,
        "source_url": "https://www.stthomas.edu/its/",
        "last_verified_timestamp": VERIFIED_TIMESTAMP,
        "verification_status": "verified_official",
        "authorized_recipient": True,
    },
    {
        "department_id": "housing",
        "department_name": "Residence Life (Housing)",
        "supported_topics": [
            "housing", "dorm", "residence hall", "campus apartment", "roommate", "move-in",
            "grad housing", "graduate housing", "off campus", "off-campus", "residency",
            "residence life", "housing rates",
        ],
        "official_email": "reslife@stthomas.edu",
        "official_phone": "(651) 962-6470",
        "office_location": "Koch Commons, St. Paul Campus",
        "official_webpage": "https://www.stthomas.edu/residencelife/",
        "appointment_url": None,
        "source_url": "https://www.stthomas.edu/residencelife/",
        "last_verified_timestamp": VERIFIED_TIMESTAMP,
        "verification_status": "verified_official",
        "authorized_recipient": True,
    },
    {
        "department_id": "dining",
        "department_name": "Dining Services",
        "supported_topics": [
            "dining", "meal plan", "cafeteria", "food", "dining hours", "scooter's", "the view",
        ],
        "official_email": "dining@stthomas.edu",
        "official_phone": "(651) 962-6060",
        "office_location": "Anderson Student Center, St. Paul Campus",
        "official_webpage": "https://www.stthomas.edu/dining/",
        "appointment_url": None,
        "source_url": "https://www.stthomas.edu/dining/",
        "last_verified_timestamp": VERIFIED_TIMESTAMP,
        "verification_status": "verified_official",
        "authorized_recipient": True,
    },
    {
        "department_id": "campus_safety",
        "department_name": "Department of Public Safety",
        "supported_topics": [
            "campus safety", "security", "emergency", "lost and found", "escort", "campus closure",
        ],
        "official_email": None,
        "official_phone": "(651) 962-5100 (Non-Emergency) / (651) 962-5555 (Emergency)",
        "office_location": "Morrison Hall 101, St. Paul Campus",
        "official_webpage": "https://www.stthomas.edu/publicsafety/",
        "appointment_url": None,
        "source_url": "https://www.stthomas.edu/publicsafety/",
        "last_verified_timestamp": VERIFIED_TIMESTAMP,
        "verification_status": "verified_official",
        "authorized_recipient": False,
    },
    {
        "department_id": "library",
        "department_name": "University Libraries (O'Shaughnessy-Frey Library)",
        "supported_topics": [
            "library", "library hours", "closing time", "study room", "research", "books",
            "database", "interlibrary loan", "osfl",
        ],
        "official_email": "library@stthomas.edu",
        "official_phone": "(651) 962-5000",
        "office_location": "O'Shaughnessy-Frey Library, St. Paul Campus",
        "official_webpage": "https://www.stthomas.edu/libraries/",
        "appointment_url": "https://www.stthomas.edu/libraries/",
        "source_url": "https://www.stthomas.edu/libraries/",
        "last_verified_timestamp": VERIFIED_TIMESTAMP,
        "verification_status": "verified_official",
        "authorized_recipient": True,
    },
    {
        "department_id": "accessibility",
        "department_name": "Disability Resources (Accessibility Services)",
        "supported_topics": [
            "accessibility", "disability", "accommodation", "testing accommodation", "ada",
        ],
        "official_email": "disabilityresources@stthomas.edu",
        "official_phone": "(651) 962-6315",
        "office_location": "Murray-Herrick Campus Center 110, St. Paul Campus",
        "official_webpage": "https://www.stthomas.edu/disabilityresources/",
        "appointment_url": "https://www.stthomas.edu/disabilityresources/",
        "source_url": "https://www.stthomas.edu/disabilityresources/",
        "last_verified_timestamp": VERIFIED_TIMESTAMP,
        "verification_status": "verified_official",
        "authorized_recipient": True,
    },
    {
        "department_id": "health_services",
        "department_name": "Center for Well-Being (Health & Counseling Services)",
        "supported_topics": [
            "health services", "clinic", "immunization", "counseling", "mental health",
            "medical", "well-being", "vaccine",
        ],
        "official_email": None,
        "official_phone": "(651) 962-6750",
        "office_location": "Center for Well-Being, St. Paul Campus",
        "official_webpage": "https://www.stthomas.edu/centerforwellbeing/",
        "appointment_url": "https://www.stthomas.edu/centerforwellbeing/",
        "source_url": "https://www.stthomas.edu/centerforwellbeing/",
        "last_verified_timestamp": VERIFIED_TIMESTAMP,
        "verification_status": "verified_official",
        "authorized_recipient": False,
    },
    {
        "department_id": "transportation",
        "department_name": "Parking & Transportation Services",
        "supported_topics": [
            "shuttle", "parking", "bus", "transportation", "commuter", "metro transit", "campus shuttle",
        ],
        "official_email": "parking@stthomas.edu",
        "official_phone": "(651) 962-7275",
        "office_location": "Anderson Parking Facility, St. Paul Campus",
        "official_webpage": "https://www.stthomas.edu/parking/",
        "appointment_url": None,
        "source_url": "https://www.stthomas.edu/parking/",
        "last_verified_timestamp": VERIFIED_TIMESTAMP,
        "verification_status": "verified_official",
        "authorized_recipient": True,
    },
    {
        "department_id": "student_affairs",
        "department_name": "Dean of Students / Student Affairs",
        "supported_topics": [
            "student affairs", "dean of students", "campus events", "student organizations",
            "conduct", "student life", "clubs", "free events",
        ],
        "official_email": "deanofstudents@stthomas.edu",
        "official_phone": "(651) 962-6050",
        "office_location": "Anderson Student Center 240, St. Paul Campus",
        "official_webpage": "https://www.stthomas.edu/deanofstudents/",
        "appointment_url": None,
        "source_url": "https://www.stthomas.edu/deanofstudents/",
        "last_verified_timestamp": VERIFIED_TIMESTAMP,
        "verification_status": "verified_official",
        "authorized_recipient": True,
    },
    {
        "department_id": "graduation_services",
        "department_name": "Graduation Services",
        "supported_topics": [
            "graduation", "commencement", "diploma", "degree conferral", "graduation application",
        ],
        "official_email": "registrar@stthomas.edu",
        "official_phone": "(651) 962-6700",
        "office_location": "Aquinas Hall 106, St. Paul Campus",
        "official_webpage": "https://www.stthomas.edu/registrar/graduation/",
        "appointment_url": None,
        "source_url": "https://www.stthomas.edu/registrar/graduation/",
        "last_verified_timestamp": VERIFIED_TIMESTAMP,
        "verification_status": "verified_official",
        "authorized_recipient": True,
    },
    # Additional college-specific graduate offices for accurate routing
    {
        "department_id": "ocb_grad",
        "department_name": "Opus College of Business Graduate Programs",
        "supported_topics": [
            "business", "mba", "opus college of business", "ocb", "accountancy", "business analytics",
        ],
        "official_email": "business@stthomas.edu",
        "official_phone": "(651) 962-4200",
        "office_location": "Schulze Hall, Minneapolis Campus",
        "official_webpage": "https://business.stthomas.edu/",
        "appointment_url": "https://business.stthomas.edu/admissions/",
        "source_url": "https://business.stthomas.edu/",
        "last_verified_timestamp": VERIFIED_TIMESTAMP,
        "verification_status": "verified_official",
        "authorized_recipient": True,
    },
    {
        "department_id": "soed_grad",
        "department_name": "School of Education Graduate Programs",
        "supported_topics": [
            "school of education", "soed", "teacher licensure", "educational leadership",
            "special education", "ed.d", "m.a.t",
        ],
        "official_email": "education@stthomas.edu",
        "official_phone": "(651) 962-4430",
        "office_location": "Opus Hall, Minneapolis Campus",
        "official_webpage": "https://education.stthomas.edu/",
        "appointment_url": "https://education.stthomas.edu/",
        "source_url": "https://education.stthomas.edu/",
        "last_verified_timestamp": VERIFIED_TIMESTAMP,
        "verification_status": "verified_official",
        "authorized_recipient": True,
    },
    {
        "department_id": "sol_admissions",
        "department_name": "School of Law Admissions",
        "supported_topics": [
            "school of law", "law school", "j.d.", "ll.m.", "m.s.l.", "sol", "legal",
        ],
        "official_email": "lawadmissions@stthomas.edu",
        "official_phone": "(651) 962-4895",
        "office_location": "MSL Building, Minneapolis Campus",
        "official_webpage": "https://law.stthomas.edu/",
        "appointment_url": "https://law.stthomas.edu/admissions/",
        "source_url": "https://law.stthomas.edu/",
        "last_verified_timestamp": VERIFIED_TIMESTAMP,
        "verification_status": "verified_official",
        "authorized_recipient": True,
    },
    {
        "department_id": "mfcoh",
        "department_name": "Morrison Family College of Health",
        "supported_topics": [
            "social work", "msw", "dsw", "nursing", "msn", "public health", "mph",
            "counseling psychology", "gspp", "cpsy", "health college", "mfcoh",
        ],
        "official_email": "gradadmissions@stthomas.edu",
        "official_phone": "(651) 962-6150",
        "office_location": "Minneapolis & St. Paul Campuses",
        "official_webpage": "https://health.stthomas.edu/",
        "appointment_url": "https://health.stthomas.edu/",
        "source_url": "https://health.stthomas.edu/",
        "last_verified_timestamp": VERIFIED_TIMESTAMP,
        "verification_status": "verified_official",
        "authorized_recipient": True,
    },
    {
        "department_id": "cas_grad",
        "department_name": "College of Arts and Sciences Graduate Programs",
        "supported_topics": [
            "music education", "mame", "art history", "english", "catholic studies",
            "arts and sciences", "cas",
        ],
        "official_email": "gradadmissions@stthomas.edu",
        "official_phone": "(651) 962-6150",
        "office_location": "Aquinas Hall, St. Paul Campus",
        "official_webpage": "https://cas.stthomas.edu/academics/graduate-programs/",
        "appointment_url": "https://cas.stthomas.edu/academics/graduate-programs/",
        "source_url": "https://cas.stthomas.edu/academics/graduate-programs/",
        "last_verified_timestamp": VERIFIED_TIMESTAMP,
        "verification_status": "verified_official",
        "authorized_recipient": True,
    },
]

DEPARTMENTS_BY_ID: Dict[str, Dict[str, Any]] = {d["department_id"]: d for d in DEPARTMENTS}
VERIFIED_UNIVERSITY_RECIPIENTS: Dict[str, Dict[str, Any]] = {
    d["official_email"].lower(): d
    for d in DEPARTMENTS
    if d.get("official_email") and d.get("authorized_recipient")
}


def list_departments() -> List[Dict[str, Any]]:
    return [dict(d) for d in DEPARTMENTS]


def get_department(department_id: str) -> Optional[Dict[str, Any]]:
    d = DEPARTMENTS_BY_ID.get((department_id or "").strip().lower())
    return dict(d) if d else None


def is_verified_university_recipient(email: str) -> Tuple[bool, str, Optional[Dict[str, Any]]]:
    """Separate verified university recipient policy for student-approved departmental inquiries."""
    addr = (email or "").strip().lower()
    if not addr or "@" not in addr:
        return False, "Invalid email address.", None
    # Block email header injection characters
    if any(ch in addr for ch in ("\r", "\n", ",", ";", "<", ">")):
        return False, "Invalid characters detected in recipient address.", None
    dept = VERIFIED_UNIVERSITY_RECIPIENTS.get(addr)
    if dept:
        return True, f"Verified official inbox for {dept['department_name']}.", dept
    return (
        False,
        f"Recipient '{addr}' is not a verified University of St. Thomas departmental inbox. Arbitrary recipients are blocked.",
        None,
    )


def route_department(query: str, conversation_context: str = "") -> Dict[str, Any]:
    """Intelligently route a student's question to the most appropriate verified university department."""
    combined = f"{query or ''} {conversation_context or ''}".lower()
    q_low = (query or "").lower()

    best_score = 0.0
    best_dept = DEPARTMENTS_BY_ID["grad_admissions"]
    matched_terms: List[str] = []

    for dept in DEPARTMENTS:
        score = 0.0
        q_score = 0.0
        terms: List[str] = []
        if dept["department_name"].lower() in q_low:
            q_score += 8.0
            terms.append(dept["department_name"])
        elif dept["department_name"].lower() in combined:
            score += 3.0
            terms.append(dept["department_name"])
        for topic in dept["supported_topics"]:
            pat = r"\b" + re.escape(topic.lower()) + r"\b"
            if re.search(pat, q_low):
                q_score += 5.0 if len(topic.split()) > 1 else 3.5
                terms.append(topic)
            elif re.search(pat, combined):
                score += 1.0 if len(topic.split()) > 1 else 0.7
                terms.append(topic)
        # Prioritize current-turn explicit topic matches over prior-turn context
        total_score = (q_score * 2.5) + score
        if total_score > best_score:
            best_score = total_score
            best_dept = dept
            matched_terms = terms

    confidence = min(0.98, round(0.45 + 0.12 * best_score, 2)) if best_score > 0 else 0.50
    return {
        "department": dict(best_dept),
        "confidence": confidence,
        "matched_topics": list(dict.fromkeys(matched_terms))[:5],
        "rationale": (
            f"Routed to {best_dept['department_name']} based on topic match ({', '.join(matched_terms[:3])})."
            if matched_terms
            else f"Defaulted to {best_dept['department_name']} for general university/graduate guidance."
        ),
    }
