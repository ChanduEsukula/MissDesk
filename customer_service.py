"""Conversational Customer Service & Intelligent Knowledge Routing layer for MissDesk.

Implements Phase 6 (Intelligent Knowledge Routing) & Phase 7 (Customer Service Intelligence):
- Natural handling of greetings, thanks, clarifications, source follow-ups, and simplify requests
  (without unnecessary document retrieval on greetings).
- Intelligent routing between:
  A. Stable academic questions -> Local Hierarchical RAG (with MCP live fallback if insufficient)
  B. Time-sensitive campus questions -> Live University Website MCP Server
  C. Email drafting & department contact requests -> AI Email Concierge (never auto-sends)
  D. Restricted individual records -> Verified general guidance + specialist referral
  E. Scheduling -> Existing bounded LangGraph scheduling ReAct loop
- Produces contextual action buttons, verified department cards, and plain-English answers
  with zero raw chunk IDs or retrieval scores in student-facing prose.
"""
import re
from typing import Any, Dict, List, Optional, Tuple

import contact_directory
import email_concierge
import mcp_client

BACKGROUND_STMT_RE = re.compile(
    r"^\s*(?:i\s+(?:graduated|majored|studied|have\s+a\s+(?:degree|bachelor'?s)|work)\s+in\s+.{3,80}|my\s+background\s+is\s+in\s+.{3,80})[.!]?\s*$",
    re.I,
)
GREETING_RE = re.compile(
    r"^\s*(?:hi+|hello+|hey+|good\s+(?:morning|afternoon|evening)|howdy|greetings|thanks?(?:\s+you)?|thank\s+you(?:\s+so\s+much)?|appreciate\s+it|bye|goodbye)[!.,\s]*$",
    re.I,
)
EMAIL_DRAFT_RE = re.compile(
    r"\b(?:draft\s+(?:an?\s+)?email|write\s+(?:an?\s+)?email|compose\s+(?:an?\s+)?email|prepare\s+(?:an?\s+)?email|email\s+(?:the\s+)?(?:department|office|advisor|admissions)|contact\s+someone\s+about\s+this|help\s+me\s+email)\b",
    re.I,
)
SOURCE_FOLLOWUP_RE = re.compile(
    r"\b(?:where\s+did\s+you\s+get\s+that|what\s+(?:is|are)\s+(?:your|the)\s+sources?|which\s+(?:document|page|website)|show\s+(?:me\s+)?(?:the\s+)?sources?|cite\s+that)\b",
    re.I,
)
SIMPLIFY_FOLLOWUP_RE = re.compile(
    r"\b(?:explain\s+(?:it|that)\s+(?:more\s+)?simply|in\s+plain\s+english|simpler\s+terms|tl;?dr|break\s+(?:it|that)\s+down|what\s+does\s+that\s+mean\s+simply)\b",
    re.I,
)
TIME_SENSITIVE_RE = re.compile(
    r"\b(?:library\s+(?:closing|hours|open)|closing\s+time\s+today|dining\s+hours|free\s+(?:student\s+)?events?|campus\s+events?|events?\s+this\s+week|when\s+does\s+registration\s+open|registration\s+(?:dates?|open)|academic\s+calendar|campus\s+closure|shuttle\s+schedule|application\s+deadline|scholarship\s+deadline|current\s+tuition)\b",
    re.I,
)
RESTRICTED_PERSONAL_RE = re.compile(
    r"\b(?:my\s+(?:grades?|gpa|transcript|application\s+status|financial\s+aid\s+(?:package|award|balance)|account\s+balance|tuition\s+bill|i-?20\s+status|sevis\s+record|visa\s+status)|check\s+my\s+(?:grades?|application|balance))\b",
    re.I,
)
HUMAN_ESCALATION_RE = re.compile(
    r"\b(?:speak\s+(?:to|with)\s+a\s+human|talk\s+to\s+a\s+(?:real\s+)?person|human\s+advisor|escalate\s+this|need\s+a\s+person|can\s+you\s+contact\s+someone)\b",
    re.I,
)
SCHEDULING_RE = re.compile(
    r"\b(?:schedule|reschedule|appointment|book\s+(?:a|an|me|my)|meeting|meet\s+with|cancel\s+my|advising\s+visit|availability|available\s+slots?|what\s+did\s+i\s+book|move\s+my\s+appointment|between\s+\d+\s+and\s+\d+|after\s+lunch|except\s+(?:monday|tuesday|wednesday|thursday|friday))\b",
    re.I,
)


def classify_knowledge_route(message: str, recent_messages: List[Dict[str, Any]]) -> str:
    """Determine the optimal knowledge/service route for a student message."""
    msg = (message or "").strip()
    if GREETING_RE.match(msg):
        return "greeting_or_social"
    if BACKGROUND_STMT_RE.match(msg) and "?" not in msg:
        return "greeting_or_social"
    if SOURCE_FOLLOWUP_RE.search(msg):
        return "source_followup"
    if SIMPLIFY_FOLLOWUP_RE.search(msg):
        return "simplify_followup"
    if EMAIL_DRAFT_RE.search(msg):
        return "email_draft_request"
    if RESTRICTED_PERSONAL_RE.search(msg):
        return "restricted_individual"
    if TIME_SENSITIVE_RE.search(msg):
        return "time_sensitive_live"
    if HUMAN_ESCALATION_RE.search(msg) and not SCHEDULING_RE.search(msg):
        return "human_escalation"
    if SCHEDULING_RE.search(msg):
        return "scheduling"
    return "academic_rag"


def build_contextual_actions(
    department: Dict[str, Any],
    citations: Optional[List[Dict[str, Any]]] = None,
    include_draft_email: bool = True,
    include_schedule: bool = True,
    include_escalate: bool = False,
) -> List[Dict[str, Any]]:
    """Build clean contextual action buttons for the student-facing UI."""
    actions: List[Dict[str, Any]] = []
    if include_draft_email and department.get("official_email"):
        actions.append(
            {
                "id": "draft_email",
                "label": f"Draft email to {department['department_name']}",
                "department_id": department["department_id"],
                "to_email": department["official_email"],
            }
        )
    if include_schedule:
        actions.append(
            {
                "id": "schedule_appointment",
                "label": "Schedule appointment",
                "department_id": department["department_id"],
            }
        )
    if citations:
        actions.append(
            {
                "id": "view_sources",
                "label": f"View official sources ({len(citations)})",
            }
        )
    actions.append(
        {
            "id": "contact_department",
            "label": "Contact department",
            "department_id": department["department_id"],
            "url": department.get("official_webpage", ""),
            "phone": department.get("official_phone", ""),
        }
    )
    if include_escalate:
        actions.append(
            {
                "id": "escalate_human",
                "label": "Prepare handoff summary",
                "department_id": department["department_id"],
            }
        )
    return actions


def handle_greeting(message: str, student_name: str) -> Dict[str, Any]:
    low = (message or "").lower()
    if BACKGROUND_STMT_RE.match((message or "").strip()):
        reply = (
            f"Thanks for sharing your background, {student_name.split()[0]}! I'll keep that in mind as we talk. "
            "Which University of St. Thomas program, prerequisite, or admissions question would you like to explore?"
        )
    elif any(w in low for w in ("thank", "appreciate")):
        reply = (
            f"You're very welcome, {student_name.split()[0]}! Let me know anytime if you need help with "
            "University of St. Thomas programs, courses, campus services, or drafting an email to a department."
        )
    elif any(w in low for w in ("bye", "goodbye")):
        reply = "Take care! Feel free to reach out anytime you have questions about the University of St. Thomas."
    else:
        reply = (
            f"Hi {student_name.split()[0]}! I'm MissDesk, your AI student services assistant for the University of St. Thomas. "
            "I can help you check degree requirements, course prerequisites, campus hours and events, draft an email to a department, or schedule an advising visit. What can I help you with today?"
        )
    return {
        "reply": reply,
        "route": "greeting_or_social",
        "evidence_status": None,
        "citations": [],
        "actions": [],
        "recommended_department": None,
        "progress_stage": "Responding directly",
    }


def handle_source_followup(recent_messages: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Explain the exact verified sources used in the previous assistant turn."""
    last_assistant = next(
        (m for m in reversed(recent_messages) if m.get("role") == "assistant"),
        None,
    )
    meta = (last_assistant or {}).get("metadata") or {}
    cits = meta.get("citations") or []
    mcp_urls = meta.get("mcp_verified_urls") or []
    dept = meta.get("recommended_department") or contact_directory.DEPARTMENTS_BY_ID["grad_admissions"]

    if cits:
        lines = []
        for c in cits[:4]:
            lbl = c.get("human_label") or f"{c.get('title', 'Official UST Source')} · Page {c.get('page_start', 1)}"
            url = c.get("source_url") or ""
            lines.append(f"- {lbl}" + (f" ({url})" if url else ""))
        reply = (
            "That information came from the following verified University of St. Thomas sources:\n"
            + "\n".join(lines)
            + "\n\nYou can click any citation chip below to inspect the exact supporting excerpt."
        )
        return {
            "reply": reply,
            "route": "source_followup",
            "evidence_status": "source_backed",
            "citations": cits,
            "actions": build_contextual_actions(dept, citations=cits),
            "recommended_department": dept,
            "progress_stage": "Reviewing verified sources",
        }
    if mcp_urls:
        lines = [f"- {u.get('title', 'University of St. Thomas')} ({u.get('url', '')})" for u in mcp_urls[:4]]
        reply = (
            "I checked the official University of St. Thomas website directly for that answer:\n"
            + "\n".join(lines)
        )
        return {
            "reply": reply,
            "route": "source_followup",
            "evidence_status": "source_backed",
            "citations": [],
            "actions": build_contextual_actions(dept, citations=[]),
            "recommended_department": dept,
            "progress_stage": "Reviewing live website sources",
        }
    return {
        "reply": (
            "I didn't cite a specific university document in my previous reply. "
            "If you'd like me to look up an official catalog policy or check the University of St. Thomas website for a specific topic, just let me know!"
        ),
        "route": "source_followup",
        "evidence_status": "insufficient_evidence",
        "citations": [],
        "actions": build_contextual_actions(dept, citations=[]),
        "recommended_department": dept,
        "progress_stage": "Checking conversation sources",
    }


def handle_simplify_followup(recent_messages: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Restate the previous verified answer in warm, plain English without fabricating new claims."""
    last_assistant = next(
        (m for m in reversed(recent_messages) if m.get("role") == "assistant" and m.get("content", "").strip()),
        None,
    )
    if not last_assistant:
        return {
            "reply": "Sure — what topic or policy would you like me to explain in plain English?",
            "route": "simplify_followup",
            "evidence_status": None,
            "citations": [],
            "actions": [],
            "recommended_department": None,
            "progress_stage": "Simplifying explanation",
        }
    prev_text = last_assistant["content"].strip()
    meta = last_assistant.get("metadata") or {}
    cits = meta.get("citations") or []
    dept = meta.get("recommended_department") or contact_directory.DEPARTMENTS_BY_ID["grad_admissions"]

    # Condense into crisp plain-English bullet takeaways derived strictly from the prior verified message
    sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", prev_text) if len(s.strip()) > 12]
    key_points = sentences[:3]
    if len(key_points) <= 1:
        simplified = f"In simple terms: {prev_text}"
    else:
        simplified = "In plain English, here are the key points:\n" + "\n".join(f"- {pt}" for pt in key_points)
    return {
        "reply": simplified,
        "route": "simplify_followup",
        "evidence_status": meta.get("evidence_status") or ("source_backed" if cits else None),
        "citations": cits,
        "actions": build_contextual_actions(dept, citations=cits),
        "recommended_department": dept,
        "progress_stage": "Simplifying previous answer",
    }


def handle_restricted_individual(message: str, recent_messages: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Provide verified general guidance and specialist referral without fabricating private record access."""
    ctx = " ".join(m.get("content", "") for m in recent_messages[-4:] if m.get("role") == "user")
    routed = contact_directory.route_department(message, ctx)
    dept = routed["department"]
    contact_line = (
        f"{dept['department_name']} ({dept['official_email']}, {dept['official_phone']})"
        if dept.get("official_email")
        else f"{dept['department_name']} ({dept['official_phone']}, {dept['official_webpage']})"
    )
    reply = (
        "For your privacy and security, I don't have access to personal student records such as individual grades, "
        "application status, financial aid awards, account balances, or immigration records. "
        f"The best office to review your account directly is {contact_line}. "
        "Would you like me to draft an email to them with the details you've shared?"
    )
    return {
        "reply": reply,
        "route": "restricted_individual",
        "evidence_status": "human_review_required",
        "citations": [],
        "recommended_department": dept,
        "actions": build_contextual_actions(dept, citations=[], include_draft_email=True, include_escalate=True),
        "progress_stage": "Finding the appropriate department",
    }


def handle_time_sensitive_live(message: str, recent_messages: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Query the genuine University Website MCP server for time-sensitive campus information."""
    q = (message or "").lower()
    ctx = " ".join(m.get("content", "") for m in recent_messages[-4:] if m.get("role") == "user")
    routed = contact_directory.route_department(message, ctx)
    dept = routed["department"]

    if re.search(r"\b(?:registration|academic\s+calendar|add/drop|semester)\b", q):
        mcp_res = mcp_client.call_mcp_tool("get_academic_calendar", {"term": message[:80]})
        cal = mcp_res.get("calendar_page") or {}
        reg = mcp_res.get("registrar_page") or {}
        verified_urls = []
        excerpts = []
        if cal.get("status") == "ok" and cal.get("excerpt"):
            verified_urls.append({"title": cal.get("title") or "Academic Calendar", "url": cal.get("url", ""), "fetched_at": cal.get("fetched_at", "")})
            excerpts.append(cal["excerpt"])
        if reg.get("status") == "ok" and reg.get("excerpt"):
            verified_urls.append({"title": "Office of the Registrar", "url": reg.get("url", ""), "fetched_at": reg.get("fetched_at", "")})
            excerpts.append(reg["excerpt"])
        excerpt = " ".join(excerpts).strip()
    elif re.search(r"\b(?:event|events|free\s+student|this\s+week)\b", q):
        mcp_res = mcp_client.call_mcp_tool("search_campus_events", {"query": message[:80], "timeframe": "this week"})
        verified_urls = (
            [{"title": mcp_res.get("title") or "St. Thomas Events Calendar", "url": mcp_res.get("url", ""), "fetched_at": mcp_res.get("fetched_at", "")}]
            if mcp_res.get("status") == "ok"
            else []
        )
        excerpt = (mcp_res.get("excerpt") or "").strip()
    else:
        mcp_res = mcp_client.call_mcp_tool("search_university_website", {"query": message[:120], "max_results": 3})
        vr = mcp_res.get("verified_results") or []
        verified_urls = [
            {"title": r.get("title", "University of St. Thomas"), "url": r.get("url", ""), "fetched_at": r.get("fetched_at", "")}
            for r in vr
        ]
        excerpt = "\n".join(f"{r['title']}: {r['excerpt'][:320]}" for r in vr[:2]).strip()

    if verified_urls and excerpt:
        # Summarize cleanly without inventing specific clock times/dates not present in the fetched excerpt
        snippet = re.sub(r"\s+", " ", excerpt)[:360].strip()
        src_line = verified_urls[0]["url"]
        reply = (
            f"I checked the live University of St. Thomas webpage ({verified_urls[0]['title']}) via our official website connector. "
            f"Here is the latest published information: {snippet}…\n\n"
            f"For exact live hours, dates, or event RSVPs, you can check {src_line} directly or reach out to {dept['department_name']}."
        )
        status = "source_backed"
        citations = [
            {
                "document_id": "ust-live-web-mcp",
                "chunk_id": f"mcp::{i}",
                "title": u["title"],
                "academic_unit": dept["department_name"],
                "section": "Live Official Webpage (MCP)",
                "page_start": 1,
                "page_end": 1,
                "source_url": u["url"],
                "academic_year": "Live",
                "excerpt": snippet[:240],
                "retrieval_score": 1.0,
                "human_label": f"{u['title']} · Live Website",
                "verification_timestamp": u.get("fetched_at", ""),
            }
            for i, u in enumerate(verified_urls[:2])
        ]
    else:
        reason = mcp_res.get("reason") or "Live university webpages could not be reached right now."
        reply = (
            f"I tried to verify that live on the official University of St. Thomas website, but live retrieval is currently unavailable ({reason}). "
            f"I won't guess today's hours, dates, or events — please check {dept['official_webpage']} directly or call {dept['department_name']} at {dept['official_phone']}."
        )
        status = "source_unavailable"
        citations = []

    return {
        "reply": reply,
        "route": "time_sensitive_live",
        "evidence_status": status,
        "citations": citations,
        "mcp_result": mcp_res,
        "mcp_verified_urls": verified_urls,
        "recommended_department": dept,
        "actions": build_contextual_actions(dept, citations=citations, include_draft_email=True, include_schedule=False),
        "progress_stage": "Verifying the latest university information",
    }


def handle_email_draft_request(
    student: str,
    conversation_id: str,
    message: str,
    recent_messages: List[Dict[str, Any]],
) -> Dict[str, Any]:
    """Prepare a reviewable email draft in Test Mode — NEVER sends automatically."""
    ctx = " ".join(m.get("content", "") for m in recent_messages[-6:] if m.get("role") == "user")
    routed = contact_directory.route_department(message, ctx)
    dept = routed["department"]
    draft = email_concierge.create_email_draft(
        student=student,
        conversation_id=conversation_id,
        department_id=dept["department_id"],
    )
    if draft["to_email"]:
        reply = (
            f"I've prepared an email draft to **{dept['department_name']}** (`{draft['to_email']}`) summarizing the details you shared. "
            "Nothing has been sent — you can review, edit, adjust the tone, or click **Send email** in the composer whenever you're ready."
        )
    else:
        reply = (
            f"**{dept['department_name']}** does not publish a general public email inbox, so I won't guess an address. "
            f"You can reach them at **{dept['official_phone']}** or through their official contact page: {dept['official_webpage']}. "
            "I also saved your draft message text so you can copy it directly into their contact form."
        )
    return {
        "reply": reply,
        "route": "email_draft_request",
        "evidence_status": "source_backed",
        "citations": [],
        "email_draft": draft,
        "recommended_department": dept,
        "actions": build_contextual_actions(dept, citations=[], include_draft_email=True, include_escalate=True),
        "progress_stage": "Preparing your email",
    }


def handle_human_escalation_request(
    student: str,
    conversation_id: str,
    message: str,
    recent_messages: List[Dict[str, Any]],
) -> Dict[str, Any]:
    """Prepare a structured, editable human handoff summary (never transmits without approval)."""
    ctx = " ".join(m.get("content", "") for m in recent_messages[-6:] if m.get("role") == "user")
    routed = contact_directory.route_department(message, ctx)
    dept = routed["department"]
    case = email_concierge.create_escalation_case(
        student=student,
        conversation_id=conversation_id,
        reason=message[:200],
        department_id=dept["department_id"],
    )
    contact_str = (
        f"{dept['official_email']} or {dept['official_phone']}"
        if dept.get("official_email")
        else f"{dept['official_phone']} ({dept['official_webpage']})"
    )
    reply = (
        f"I'd be happy to help you connect with **{dept['department_name']}** ({contact_str}). "
        "I've prepared an editable handoff summary of your question locally — nothing has been sent or submitted. "
        "Would you like me to draft an email to them with the details you've already shared, or schedule an advising appointment?"
    )
    return {
        "reply": reply,
        "route": "human_escalation",
        "evidence_status": "human_review_required",
        "citations": [],
        "escalation_case": case,
        "recommended_department": dept,
        "actions": build_contextual_actions(dept, citations=[], include_draft_email=True, include_schedule=True, include_escalate=True),
        "progress_stage": "Finding the appropriate department",
    }
