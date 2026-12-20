"""Replay the manual answer review against a disposable local Test Mode fixture."""
import json
import time
import urllib.request

BASE = "http://127.0.0.1:8766"
QUESTIONS = [
    "Can I take one graduate software engineering class without pursuing a degree?",
    "can i take a coruse and not get a degree",
    "How many of those classes can I take?",
    "Can non-degree graduate students get federal financial aid?",
    "If I audit a graduate class, will it count toward my degree?",
    "How many credits can I take before admission to the MSW program as a non-degree student?",
    "How many non-degree credits can I apply to the MA in Counseling Psychology if I am admitted?",
    "Do I need a bachelor’s degree to take a non-degree graduate software class?",
    "Does taking a non-degree course guarantee admission to the MSW program?",
    "What is the exact tuition for a software engineering course in fall 2030?",
    "Can I take one graduate software engineering class without pursuing a degree?",
    "can i take a course and not get a degree",
    "How many of those classes can I take?",
    "Do I need permission to audit a class?",
    "Can I switch from audit to credit after the add deadline?",
    "Can MSW non-degree students receive financial aid?",
    "What about the non-degree credit limit for Music Education?",
    "Can certificate students use federal financial aid?",
    "Can I take a single engineering class without pursuing a degree?",
    "How many non-degree credits can I take?",
    "Can I apply graduate software coursework toward a future master’s degree as a non-degree student?",
    "What is the conflict between Policy 205 and Policy 206 regarding the non-degree credit ceiling?",
    "Can you guarantee my admission and scholarship?",
    "Will an audited class show up on my transcript?",
    "What grade do I need for a graduate transfer course?",
    "Is there a cap on non-degree classes in SEIS?",
    "What about MSW?",
    "Can non-degree students apply for private educational loans?",
    "Can I get admission to the MSW program automatically by taking two non-degree courses?",
]
FOLLOW_UPS = {2, 3, 12, 13, 15, 17, 27}


def post(path, **fields):
    body = json.dumps({"student": "Chandu", **fields}).encode()
    req = urllib.request.Request(BASE + path, data=body, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=145) as response:
        return json.load(response)


if __name__ == "__main__":
    with urllib.request.urlopen(BASE + "/api/status") as response:
        status = json.load(response)
    if not status.get("browser_fixture") or status["google"]["mode"] != "test":
        raise SystemExit("Start a disposable browser fixture first.")
    for turn, question in enumerate(QUESTIONS, 1):
        if turn not in FOLLOW_UPS:
            cid = post("/api/conversations/new")["conversation_id"]
        start = time.monotonic()
        data = post("/chat", message=question, conversation_id=cid)
        print(json.dumps({
            "turn": turn, "question": question, "answer": data["reply"],
            "status": data["evidence_status"], "latency": round(time.monotonic()-start, 2),
            "sources": [c["document_id"] for c in data["citations"]],
            "trace": data["trace"], "limitations": data["limitations"],
        }, ensure_ascii=False), flush=True)
