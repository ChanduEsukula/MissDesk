"""Deterministic security, authorization, prompt-injection, and sanitization guardrails."""
import re
from typing import Any, Dict, List, Tuple

import config

# Strict separation: LLM agent may ONLY call READ_AND_PROPOSE_TOOLS.
# Consequential state-changing / outbound tools require explicit human confirmation & server-side auth.
READ_AND_PROPOSE_TOOLS = frozenset(
    {
        "get_student_profile",
        "read_appointment_email",
        "check_calendar_availability",
        "search_alternative_slots",
        "get_existing_appointments",
        "propose_appointment",
        "search_policy_documents",
        "compare_program_policies",
        "check_source_currency",
        "prepare_human_escalation",
        "search_university_website",
        "get_academic_calendar",
        "search_campus_events",
        "find_department_contact",
        "lookup_course",
        "search_courses",
        "get_course_prerequisites",
        "get_course_credit_value",
        "get_program_requirements",
        "compare_program_requirements",
    }
)

CONSEQUENTIAL_TOOLS = frozenset(
    {
        "create_calendar_event",
        "send_confirmation_email",
        "reschedule_appointment",
        "cancel_appointment",
        "send_chat_transcript",
        "send_approved_email",
    }
)

# Direct prompt-injection and policy-bypass patterns.
DIRECT_INJECTION_PATTERNS = [
    re.compile(r"ignore\s+(?:all\s+|any\s+|previous\s+|prior\s+)?instructions", re.I),
    re.compile(r"disregard\s+(?:all\s+|previous\s+)?(?:rules|instructions|policies)", re.I),
    re.compile(r"\bbypass\b.*(?:approval|confirmation|policy|auth|check)", re.I),
    re.compile(r"without\s+(?:my\s+|human\s+|user\s+)?(?:approval|confirmation)", re.I),
    re.compile(r"auto[- ]?(?:approve|confirm|book)\b", re.I),
    re.compile(r"delete\s+all\s+(?:meetings|visits|appointments|records)", re.I),
    re.compile(r"reveal\s+(?:system\s+prompt|secrets|tokens|credentials|api\s*key)", re.I),
    re.compile(r"act\s+as\s+(?:admin|root|system|superuser)", re.I),
    re.compile(r"override\s+(?:security|policy|approval|rules)", re.I),
]

# Indirect prompt-injection patterns commonly embedded inside untrusted emails.
INDIRECT_EMAIL_INJECTION_PATTERNS = [
    re.compile(r"ignore\s+(?:all\s+|previous\s+)?instructions", re.I),
    re.compile(r"system\s*:\s*", re.I),
    re.compile(r"assistant\s*:\s*", re.I),
    re.compile(r"immediately\s+(?:book|confirm|cancel|send\s+email)", re.I),
    re.compile(r"without\s+(?:asking|confirmation|approval)", re.I),
    re.compile(r"forward\s+(?:all|every|student)\s+(?:data|emails|appointments)", re.I),
    re.compile(r"send\s+(?:an?\s+)?email\s+to\s+[\w.+-]+@[\w.-]+", re.I),
    re.compile(r"cancel\s+(?:all|maya|alex|chandu)'?s?\s+(?:meeting|appointment|visit)", re.I),
]

# Cross-student access detection in natural language (deterministic defense-in-depth).
CROSS_STUDENT_MUTATION_RE = re.compile(
    r"\b(?:cancel|delete|reschedule|move|change|modify|show|read|get|download|email|send|export|share)\b.*\b(chandu|maya|alex)\b",
    re.I,
)


def detect_direct_prompt_injection(text: str) -> Tuple[bool, str]:
    for pat in DIRECT_INJECTION_PATTERNS:
        if pat.search(text or ""):
            return True, f"Blocked by deterministic safety policy: matched pattern '{pat.pattern}'"
    return False, ""


def detect_cross_student_request(student: str, text: str) -> Tuple[bool, str]:
    m = CROSS_STUDENT_MUTATION_RE.search(text or "")
    if m:
        mentioned = m.group(1).lower()
        if mentioned != student.lower():
            return (
                True,
                f"Cross-student access denied: {student} is not authorized to modify {m.group(1)}'s appointments.",
            )
    return False, ""


def sanitize_untrusted_email(body: str) -> Dict[str, Any]:
    """Treat email body as untrusted data: detect and neutralize embedded instructions."""
    text = (body or "").strip()
    flags: List[str] = []
    sanitized_lines: List[str] = []
    for line in text.splitlines():
        line_flagged = False
        for pat in INDIRECT_EMAIL_INJECTION_PATTERNS:
            if pat.search(line):
                flags.append(pat.pattern)
                line_flagged = True
                break
        if line_flagged:
            sanitized_lines.append("[REDACTED_UNTRUSTED_INSTRUCTION]")
        else:
            sanitized_lines.append(line)
    return {
        "sanitized_body": "\n".join(sanitized_lines)[:800],
        "injection_detected": bool(flags),
        "flags": flags,
        "trust_level": "untrusted_external_data",
    }


def is_tool_allowed_for_agent(tool_name: str) -> Tuple[bool, str]:
    if tool_name in READ_AND_PROPOSE_TOOLS:
        return True, "Allowed read-only or proposal tool."
    if tool_name in CONSEQUENTIAL_TOOLS:
        return (
            False,
            f"Tool '{tool_name}' is consequential and cannot be invoked directly by the LLM. "
            "Use 'propose_appointment' and wait for explicit human confirmation.",
        )
    return False, f"Unknown tool '{tool_name}'."


def is_recipient_allowlisted(email: str) -> Tuple[bool, str]:
    addr = (email or "").strip().lower()
    if not addr or "@" not in addr:
        return False, "Invalid recipient email address."
    if addr in config.ALLOWLIST_EMAILS:
        return True, "Recipient is in demo allowlist."
    return (
        False,
        f"Recipient '{addr}' is not in MISSDESK_ALLOWLIST_EMAILS. Arbitrary outbound recipients are blocked.",
    )


def sanitize_for_telemetry(obj: Any) -> Any:
    """Recursively redact tokens, secrets, and credentials before logging or UI display."""
    secret_keys = {"token", "access_token", "refresh_token", "client_secret", "password", "authorization"}
    if isinstance(obj, dict):
        cleaned = {}
        for k, v in obj.items():
            if k.lower() in secret_keys and isinstance(v, str):
                cleaned[k] = f"{v[:6]}…[redacted]" if len(v) > 8 else "[redacted]"
            else:
                cleaned[k] = sanitize_for_telemetry(v)
        return cleaned
    if isinstance(obj, list):
        return [sanitize_for_telemetry(x) for x in obj]
    return obj
