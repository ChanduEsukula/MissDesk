import db


def test_title_follows_opening_question_only(tmp_path):
    with db.connect(tmp_path / "titles.sqlite") as conn:
        cid = db.create_conversation(conn, "Maya")
        db.append_message(conn, "Maya", "assistant", "Welcome", cid)
        assert db.get_conversation_by_id(conn, cid)["title"] == "New conversation"
        db.append_message(conn, "Maya", "user", "hey, what are tuition and deadlines for ms in ai?", cid)
        db.append_message(conn, "Maya", "user", "Can we talk about housing instead?", cid)
        assert db.list_student_conversations(conn, "Maya")[0]["title"] == "M.S. in AI — Tuition & Deadlines"

        custom = db.create_conversation(conn, "Maya", title="My notes")
        db.append_message(conn, "Maya", "user", "What is SEIS 633?", custom)
        assert db.get_conversation_by_id(conn, custom)["title"] == "My notes"


def test_legacy_title_migration_preserves_metadata_and_ownership(tmp_path):
    path = tmp_path / "legacy.sqlite"
    with db.connect(path) as conn:
        cid = db.create_conversation(conn, "Maya", title="Admissions Conversation")
        empty = db.create_conversation(conn, "Maya", title="Admissions Conversation")
        custom = db.create_conversation(conn, "Maya", title="Saved title")
        for student, role, text in [
            ("Other", "user", "Private question"),
            ("Maya", "assistant", "Hello"),
            ("Maya", "user", "  hi,  what is\nSEIS 633? "),
            ("Maya", "user", "How about SEIS 631?"),
        ]:
            conn.execute(
                "INSERT INTO messages (conversation_id, student, role, content, created_at) VALUES (?, ?, ?, ?, 1)",
                (cid, student, role, text),
            )
        before = db.get_conversation_by_id(conn, cid)
        conn.execute("PRAGMA user_version = 0")

    with db.connect(path) as conn:
        db.backfill_conversation_titles(conn)  # Re-running should be harmless.
        assert db.get_conversation_by_id(conn, cid) == {**before, "title": "What is SEIS 633"}
        assert db.get_conversation_by_id(conn, custom)["title"] == "Saved title"
        db.append_message(conn, "Maya", "user", "tell me about " + "scholarship options " * 5, empty)
        title = db.get_conversation_by_id(conn, empty)["title"]
        assert title.startswith("Tell me about scholarship options") and title.endswith("…")
        assert len(title) <= 55
