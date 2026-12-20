"""Resolve policy topics and extract short, attributable sentences from indexed pages."""
import re
from dataclasses import dataclass

# Program aliases map to catalog metadata, never to student-specific decisions.
PROGRAMS = {
    "Software": (r"\b(?:software|seis|data science|artificial intelligence|ai|cybersecurity)\b", "seis-take-single-class"),
    "Social Work": (r"\b(?:msw|social work)\b", "ssw-nondegree-web"),
    "Counseling Psychology": (r"\b(?:counsel[l]?ing|psychology|gspp|cpsy)\b", "gspp-nondegree-web"),
    "Music Education": (r"\b(?:music education|mame)\b", "cas-music-ed-nondegree"),
    "Engineering": (r"\bengineering\b", "coe-take-single-class"),
}
OTHER = r"\b(?:law|nursing|public health|mph|business|mba|dsw|school of education|divinity|biology|chemistry)\b"
NONDEGREE = r"non[- ]?degree|single (?:class|course)|without .*degree|not (?:get|earn|pursue).*degree|before (?:being admitted|admission)|just one (?:class|course)"
FOLLOW = r"\b(?:those|these|them|that|it|they|how many|what about|how about|and if|do i need|will my|can i apply)\b"
SCHEDULING = r"\b(?:schedule|reschedule|appointment|book|meeting|cancel|advising|availability|calendar|inbox)\b"


def normalize(text):
    return re.sub(r"\b(?:coruse|couse|coures)\b", "course", text.lower().replace("’", "'")).strip()


def programs(text):
    text = re.sub(r"software engineering", "software", text)
    return [name for name, (pattern, _) in PROGRAMS.items() if re.search(pattern, text)]


@dataclass(frozen=True)
class Scope:
    program: str = ""
    topic: str = ""
    source: str = ""
    focus: str = ""

    def query(self, text):
        return " ".join(dict.fromkeys(filter(None, (normalize(text), self.program, self.topic, self.focus))))


def resolve(message, history):
    q = normalize(message)
    if re.search(SCHEDULING, q):
        return Scope()
    if re.search(r"\b(?:205|206|212)\b", q):
        return Scope(topic="university policy")
    names = programs(q)
    if len(names) > 1 or re.search(OTHER, q):
        return Scope()
    prior = next((m["metadata"].get("policy_scope") for m in reversed(history)
                  if m["role"] == "assistant"), None) or {}
    follow = bool(re.search(FOLLOW, q))
    nondegree = bool(re.search(NONDEGREE, q))
    program = names[0] if names else ""
    if not program and (follow or nondegree):
        program = prior.get("program", "")
    if re.search(r"\baudit(?:ing|or|ed|ors)?\b", q) or (
        follow and not names and not nondegree and prior.get("topic") == "auditor"
        and re.search(r"credit|count|transcript|permission|change|switch", q)
    ):
        return Scope("", "auditor", "ust-grad-catalog-auditor")
    if re.search(r"tuition|cost|price", q):
        return Scope(program, "tuition")
    if re.search(r"\b(?:visa|immigration|scholarship|cpt|opt|f-?1)\b", q):
        return Scope(program)
    short_switch = bool(names) and len(q.split()) <= 6 and not re.search(
        r"degree requirements|application|deadline|admissions?|requirement|gpa", q
    )
    nondegree |= (follow or short_switch) and prior.get("topic") == "non-degree"
    if re.search(r"financial aid|federal aid|private (?:education\w* )?loans?", q) and (
        nondegree or "certificate" in q
    ):
        if program == "Social Work" and "federal" not in q and "loan" not in q:
            return Scope(program, "non-degree", PROGRAMS[program][1])
        return Scope("", "financial aid", "ust-finaid-nondegree")
    if re.search(r"transfer|pass/fail", q) and not nondegree and not program:
        return Scope("", "transfer credit", "ust-grad-catalog-transfer")
    if nondegree:
        focus = ""
        if re.search(r"how many|maximum|limit|cap\b|number of|more than", q):
            focus = "limit"
        elif short_switch:
            focus = prior.get("focus", "")
        if not program and not focus and re.search(r"take|enrol|register|attend", q) and not re.search(
            r"guarantee|automatic|count|transfer|bachelor|gpa|deadline|requirement|aid|credit|online|international", q
        ):
            return Scope("", "non-degree", PROGRAMS["Software"][1], "example")
        return Scope(program, "non-degree", PROGRAMS[program][1] if program else "", focus)
    return Scope(program)


def extract(question, scope, page):
    """Select source text only. Never substitute a different school's answer on a miss."""
    q = normalize(question)
    if page["document_id"] != scope.source or page.get("injection_sanitized"):
        return None
    text = " ".join(page["text"].split())
    # Anchor on sentence starts after navigation headings. Keep conditions and units intact.
    if scope.topic == "auditor":
        if re.search("transcript|notation", q):
            starts = ["Only if the instructor", "If performance"]
        elif re.search("change|switch|convert|deadline", q):
            starts = ["Auditor status cannot"]
        elif re.search("count|credit|degree|retake", q):
            starts = ["Auditor status does"]
            if "retake" in q or "retaking" in q:
                starts.append("A student who completes")
        else:
            starts = ["A student may register", "An audit fee"]
    elif scope.topic == "financial aid":
        starts = ["Non-degree and certificate"]
    elif scope.topic == "transfer credit":
        if not re.search("grade|pass/fail|graded|minimum", q):
            return None
        starts = [r"Is graded [^()]+\([^)]+\)"]
    elif scope.focus == "example":
        starts = ["You may register and attend"]
    elif re.search(r"bachelor|undergrad|degree required|need a degree", q):
        starts = ["All applicants must"]
    elif re.search("guarantee|automatic|financial aid", q) and scope.program == "Social Work":
        starts = ["Non-degree students are not eligible"]
    elif scope.focus == "limit" or re.search(r"how many|maximum|limit|cap\b|up to|number of|\d+ (?:course|class|credit)|more than", q):
        starts = [r"Non-degree students may take|Non-degree students can take|Graduate School of Professional Psychology policy allows|Up to \d+ credits"]
    elif re.search(r"apply .*toward|count|transfer|carry over|later|future|definitely", q):
        starts = [r"Students may apply|The courses taken as|After completing from|Up to \d+ credits"]
    elif re.search(r"take|enrol|register|attend|join|sign up|try|admission|apply|class|course", q) and not re.search(
        r"deadline|gpa|fee|cost|when|online|summer|winter|fall|spring|where|which (?:class|course)|duration|international|how long|scholarship|waiv", q
    ):
        starts = {
            "Software": ["You may register and attend", "Students must apply"],
            "Engineering": ["Students must apply"],
            "Social Work": ["You can take courses"],
            "Counseling Psychology": ["If you are not certain"],
            "Music Education": ["Most graduate music"],
        }.get(scope.program, [])
    else:
        return None
    excerpts = []
    for start in starts:
        match = re.search(r"\b(?:" + start + r")", text)
        if not match:
            return None
        sentence = text[match.start():]
        if scope.topic == "transfer credit":
            sentence = match.group()
        else:
            # Do not truncate St. Thomas, U.S. or M.A.
            end = re.search(r"(?<!\bSt)(?<!\b[A-Z])\.(?=\s|$)", sentence)
            if not end or end.end() > 320:
                return None
            sentence = sentence[:end.end()]
        excerpts.append(sentence)
    if not excerpts:
        return None
    # Keep the original evidence intact. Condense only known clauses with
    # unchanged meaning, then submit the rewrite to the claim verifier.
    original = " ".join(excerpts)
    answer = original
    if scope.focus == "example" and "do not intend to earn" in original:
        answer = "For example, you may take graduate software courses without pursuing a degree."
    if scope.topic == "financial aid" and "loan" not in q:
        answer = answer.partition(" but may have the option")[0].rstrip(".") + "."
    if scope.topic == "transfer credit":
        answer = "Transfer coursework must be " + answer.removeprefix("Is ") + "."
    if scope.program == "Social Work" and " and are not guaranteed admission" in original:
        aid, admission = original.split(" and are not guaranteed admission", 1)
        answer = aid + "." if "aid" in q else "Non-degree students are not guaranteed admission" + admission
    if scope.program == "Software" and original.startswith("You may register and attend") and (
        "do not intend to earn" in original and "must apply and be admitted" in original
        and "choose “non-degree”" in text
    ):
        answer = ("You may take graduate software courses without pursuing a degree. "
                  "Apply as a non-degree student and get admitted before registering.")
    return answer, dict(page, excerpt=original)
