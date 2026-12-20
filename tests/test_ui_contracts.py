from fastapi.testclient import TestClient
import app
import db


def test_demo_scope_and_telemetry(tmp_path, monkeypatch):
    monkeypatch.setattr(app, "DB", tmp_path / "demo.sqlite")
    old = db.get_db_path()
    try:
        client = TestClient(app.app)
        assert client.get("/api/telemetry").status_code == 422
        assert client.get("/api/telemetry?student=").status_code == 400
        with db.connect() as conn:
            for student in ("Chandu", "Maya"):
                db.log_audit(conn, student, "agent", "tool_call", "allowed", "tool_" + student,
                             {"body": "sensitive"})
        response = client.get("/api/telemetry?student=Maya")
        assert "tool_Maya" in response.text
        assert "Chandu" not in response.text and "sensitive" not in response.text
        assert "create_calendar_event" not in response.json()["agent_tools"]
    finally:
        db.set_db_path(old)


def test_operator_required(monkeypatch):
    monkeypatch.setenv("MISSDESK_EVAL_KEY", "local-test-only")
    client = TestClient(app.app)
    assert client.post("/api/evaluations/run").status_code == 403
    assert client.post("/api/evaluations/run", headers={"x-eval-key": "wrong"}).status_code == 403
    monkeypatch.delenv("MISSDESK_EVAL_KEY")
    assert client.post("/api/evaluations/run").status_code == 403
