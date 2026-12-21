"""Protected profiles (recovery codes), classes and the teacher overview (2026-12-17)."""
import os
import tempfile
from pathlib import Path

if os.environ.get("TEST_DATABASE_URL"):
    os.environ["DATABASE_URL"] = os.environ["TEST_DATABASE_URL"]
elif "DATABASE_URL" not in os.environ:
    _tmp_dir = tempfile.mkdtemp(prefix="chemreverse_test_accounts_")
    os.environ["DATABASE_URL"] = f"sqlite:///{(Path(_tmp_dir) / 'test.db').as_posix()}"
os.environ["GEMINI_API_KEY"] = ""

from fastapi.testclient import TestClient  # noqa: E402

from app.database import SessionLocal  # noqa: E402
from app.main import app  # noqa: E402
from app.models import Case, StudentCredential  # noqa: E402

NO_TOKEN = {"X-Student-Token": ""}


def _create(client, name, **extra):
    r = client.post("/api/students", json={"display_name": name, **extra})
    assert r.status_code == 200, r.text
    return r.json()


def _case(code="CASE-01"):
    db = SessionLocal()
    try:
        return db.query(Case).filter(Case.code == code).one()
    finally:
        db.close()


def _submit_body(sid, smiles):
    return {"student_id": sid, "submitted_smiles": smiles, "signal_analyses": [], "selected_fragments": [],
            "reasoning_text": "", "duration_seconds": 20, "events": []}


def test_new_profile_is_protected_and_unlisted():
    with TestClient(app) as client:
        s = _create(client, "保护测试")
        sid, token = s["id"], s["access_token"]
        assert token.startswith("CR-") and len(token) == 22

        db = SessionLocal()
        try:
            cred = db.query(StudentCredential).filter(StudentCredential.student_id == sid).one()
            assert token not in cred.token_hash  # only the hash is stored
        finally:
            db.close()

        listed = {x["id"] for x in client.get("/api/students").json()["students"]}
        assert sid not in listed
        assert listed, "demo personas stay listed"

        case = _case()
        for method, url, kw in [
            ("GET", f"/api/students/{sid}/dashboard", {}),
            ("GET", f"/api/students/{sid}/profile", {}),
            ("GET", f"/api/students/{sid}/error-notebook", {}),
            ("GET", f"/api/students/{sid}/learning-path", {}),
            ("GET", f"/api/students/{sid}/game", {}),
            ("POST", f"/api/students/{sid}/reset", {}),
            ("GET", "/api/cases", {"params": {"student_id": sid}}),
            ("GET", f"/api/cases/{case.id}", {"params": {"student_id": sid}}),
            ("GET", "/api/cases/recommend", {"params": {"student_id": sid}}),
            ("POST", f"/api/cases/{case.id}/submit", {"json": _submit_body(sid, case.target_smiles)}),
            ("GET", "/api/tutor/history", {"params": {"student_id": sid}}),
            ("POST", "/api/tutor/hint", {"json": {"student_id": sid, "case_id": case.id, "hint_level": 1}}),
            ("POST", "/api/tutor/chat", {"json": {"student_id": sid, "message": "hi"}}),
            ("POST", "/api/diagnostic/submit", {"json": {"student_id": sid, "answers": []}}),
        ]:
            for bad in (NO_TOKEN, {"X-Student-Token": "CR-AAAA-AAAA-AAAA-AAAA"}):
                r = client.request(method, url, headers=bad, **kw)
                assert r.status_code == 403, (method, url, bad, r.status_code)

        ok = client.get(f"/api/students/{sid}/dashboard", headers={"X-Student-Token": token})
        assert ok.status_code == 200
        # The demo persona stays open.
        demo = client.get("/api/students").json()["students"][0]["id"]
        assert client.get(f"/api/students/{demo}/dashboard", headers=NO_TOKEN).status_code == 200


def test_recovery_code_login():
    with TestClient(app) as client:
        s = _create(client, "换设备")
        r = client.post("/api/students/login", json={"access_token": s["access_token"]})
        assert r.status_code == 200 and r.json()["id"] == s["id"]
        # Codes are read aloud / retyped: surrounding spaces are tolerated.
        assert client.post("/api/students/login", json={"access_token": f"  {s['access_token']} "}).status_code == 200
        assert client.post("/api/students/login", json={"access_token": "CR-ZZZZ-ZZZZ-ZZZZ-ZZZZ"}).status_code == 404


def test_protect_open_profile_once_but_never_demo():
    with TestClient(app) as client:
        students = client.get("/api/students").json()["students"]
        demo = next(x for x in students if x["username"] == "demo_student")
        assert client.post(f"/api/students/{demo['id']}/protect").status_code == 400

        # An older, unprotected profile (simulated by dropping its credential).
        s = _create(client, "老档案")
        db = SessionLocal()
        try:
            db.query(StudentCredential).filter(StudentCredential.student_id == s["id"]).delete()
            db.commit()
        finally:
            db.close()
        assert client.get(f"/api/students/{s['id']}/dashboard", headers=NO_TOKEN).status_code == 200
        r = client.post(f"/api/students/{s['id']}/protect")
        assert r.status_code == 200
        token = r.json()["access_token"]
        assert client.get(f"/api/students/{s['id']}/dashboard", headers=NO_TOKEN).status_code == 403
        assert client.get(f"/api/students/{s['id']}/dashboard", headers={"X-Student-Token": token}).status_code == 200
        assert client.post(f"/api/students/{s['id']}/protect").status_code == 409


def test_class_join_and_teacher_overview():
    with TestClient(app) as client:
        room = client.post("/api/classes", json={"name": "波谱 2026 春"}).json()
        key, code = room["teacher_key"], room["join_code"]
        assert len(code) == 6 and not set(code) & set("01OIL")

        # Join at creation (code typed in lower case with a space) and later from the profile.
        a = _create(client, "甲", join_code=f" {code.lower()[:3]} {code.lower()[3:]}")
        assert a["classroom"]["id"] == room["id"]
        b = _create(client, "乙")
        assert client.post(f"/api/students/{b['id']}/classes", json={"join_code": code},
                           headers={"X-Student-Token": b["access_token"]}).status_code == 200
        # Joining twice is harmless; a bad code is refused before a profile is created.
        assert client.post(f"/api/students/{b['id']}/classes", json={"join_code": code},
                           headers={"X-Student-Token": b["access_token"]}).status_code == 200
        before = client.get("/api/students").json()["students"]
        assert client.post("/api/students", json={"display_name": "丙", "join_code": "ZZZZZZ"}).status_code == 404
        assert client.get("/api/students").json()["students"] == before
        # Another student's token cannot add b to anything.
        assert client.post(f"/api/students/{b['id']}/classes", json={"join_code": code},
                           headers={"X-Student-Token": a["access_token"]}).status_code == 403

        mine = client.get(f"/api/students/{b['id']}/classes", headers={"X-Student-Token": b["access_token"]}).json()
        assert mine["protected"] is True and [c["id"] for c in mine["classes"]] == [room["id"]]

        # a solves CASE-01, b gets it wrong once then right.
        case = _case()
        r = client.post(f"/api/cases/{case.id}/submit", json=_submit_body(a["id"], case.target_smiles),
                        headers={"X-Student-Token": a["access_token"]})
        assert r.status_code == 200 and r.json()["is_correct"]
        wrong = next(o["smiles"] for o in case.candidate_options if o["smiles"] != case.target_smiles)
        for smi in (wrong, case.target_smiles):
            assert client.post(f"/api/cases/{case.id}/submit", json=_submit_body(b["id"], smi),
                               headers={"X-Student-Token": b["access_token"]}).status_code == 200

        assert client.get(f"/api/classes/{room['id']}/overview").status_code == 403
        assert client.get(f"/api/classes/{room['id']}/overview", headers={"X-Teacher-Key": "T-wrong"}).status_code == 403
        other = client.post("/api/classes", json={"name": "别的班"}).json()
        assert client.get(f"/api/classes/{room['id']}/overview",
                          headers={"X-Teacher-Key": other["teacher_key"]}).status_code == 403

        ov = client.get(f"/api/classes/{room['id']}/overview", headers={"X-Teacher-Key": key}).json()
        assert ov["summary"]["students"] == 2 and ov["summary"]["attempts"] == 3
        names = {s["display_name"]: s for s in ov["students"]}
        assert names["甲"]["solved_cases"] == 1 and names["甲"]["accuracy"] == 1.0
        assert names["乙"]["attempts"] == 2 and names["乙"]["accuracy"] == 0.5
        hard = ov["hard_cases"]
        assert hard[0]["code"] == "CASE-01" and hard[0]["wrong"] == 1 and hard[0]["students_solved"] == 2
        assert len(ov["activity"]) == 14 and ov["activity"][-1]["attempts"] == 3
        assert len(ov["knowledge_points"]) == 12
        # Nothing private leaks into the overview.
        text = str(ov)
        assert a["access_token"] not in text and key not in text and "reasoning" not in text

        assert client.post("/api/classes/teacher-login", json={"teacher_key": key}).json()["id"] == room["id"]
        assert client.post("/api/classes/teacher-login", json={"teacher_key": "T-nope-nope"}).status_code == 404

        # Teacher removes a member; the student can leave on their own.
        assert client.delete(f"/api/classes/{room['id']}/members/{b['id']}", headers={"X-Teacher-Key": key}).status_code == 200
        assert client.delete(f"/api/students/{a['id']}/classes/{room['id']}",
                             headers={"X-Student-Token": a["access_token"]}).status_code == 200
        ov = client.get(f"/api/classes/{room['id']}/overview", headers={"X-Teacher-Key": key}).json()
        assert ov["summary"]["students"] == 0


def test_demo_profile_cannot_join_class():
    with TestClient(app) as client:
        room = client.post("/api/classes", json={"name": "演示"}).json()
        demo = next(x for x in client.get("/api/students").json()["students"] if x["username"] == "demo_student")
        r = client.post(f"/api/students/{demo['id']}/classes", json={"join_code": room["join_code"]})
        assert r.status_code == 400
