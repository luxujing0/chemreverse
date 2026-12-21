"""Teacher-issued recovery codes, closing a class, key rotation and the brake on
guessing codes (2026-12-18)."""
import os
import tempfile
from pathlib import Path

if os.environ.get("TEST_DATABASE_URL"):
    os.environ["DATABASE_URL"] = os.environ["TEST_DATABASE_URL"]
elif "DATABASE_URL" not in os.environ:
    _tmp_dir = tempfile.mkdtemp(prefix="chemreverse_test_hardening_")
    os.environ["DATABASE_URL"] = f"sqlite:///{(Path(_tmp_dir) / 'test.db').as_posix()}"
os.environ["GEMINI_API_KEY"] = ""

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402
from app.services import ratelimit  # noqa: E402


def _class(client, name="硬化测试班"):
    r = client.post("/api/classes", json={"name": name})
    assert r.status_code == 200, r.text
    return r.json()


def _student(client, name, join_code=None):
    body = {"display_name": name}
    if join_code:
        body["join_code"] = join_code
    r = client.post("/api/students", json=body)
    assert r.status_code == 200, r.text
    return r.json()


def test_teacher_issues_new_recovery_code_to_member():
    with TestClient(app) as client:
        room = _class(client)
        tk = {"X-Teacher-Key": room["teacher_key"]}
        s = _student(client, "丢码同学", room["join_code"])
        sid, old = s["id"], s["access_token"]

        ov = client.get(f"/api/classes/{room['id']}/overview", headers=tk).json()
        assert [x["protected"] for x in ov["students"]] == [True]

        assert client.post(f"/api/classes/{room['id']}/members/{sid}/reset-code").status_code == 403
        r = client.post(f"/api/classes/{room['id']}/members/{sid}/reset-code", headers=tk)
        assert r.status_code == 200, r.text
        new = r.json()["access_token"]
        assert new.startswith("CR-") and new != old

        assert client.post("/api/students/login", json={"access_token": old}).status_code == 404
        assert client.post("/api/students/login", json={"access_token": new}).json()["id"] == sid
        assert client.get(f"/api/students/{sid}/profile", headers={"X-Student-Token": old}).status_code == 403
        assert client.get(f"/api/students/{sid}/profile", headers={"X-Student-Token": new}).status_code == 200

        # Another class's teacher, or a removed member, is out of reach.
        other = _class(client, "别的班")
        assert client.post(
            f"/api/classes/{other['id']}/members/{sid}/reset-code", headers={"X-Teacher-Key": other["teacher_key"]}
        ).status_code == 404
        client.delete(f"/api/classes/{room['id']}/members/{sid}", headers=tk)
        assert client.post(f"/api/classes/{room['id']}/members/{sid}/reset-code", headers=tk).status_code == 404


def test_closed_class_refuses_new_members():
    with TestClient(app) as client:
        room = _class(client)
        tk = {"X-Teacher-Key": room["teacher_key"]}
        assert room["joining_open"] is True
        early = _student(client, "早到", room["join_code"])

        r = client.patch(f"/api/classes/{room['id']}", json={"joining_open": False}, headers=tk)
        assert r.status_code == 200 and r.json()["joining_open"] is False
        assert client.patch(f"/api/classes/{room['id']}", json={"joining_open": True}).status_code == 403

        r = client.post("/api/students", json={"display_name": "迟到", "join_code": room["join_code"]})
        assert r.status_code == 403
        late = _student(client, "迟到")
        assert client.post(f"/api/students/{late['id']}/classes", json={"join_code": room["join_code"]}).status_code == 403
        # Members already in the class stay.
        ov = client.get(f"/api/classes/{room['id']}/overview", headers=tk).json()
        assert [x["id"] for x in ov["students"]] == [early["id"]]

        client.patch(f"/api/classes/{room['id']}", json={"joining_open": True}, headers=tk)
        assert client.post(f"/api/students/{late['id']}/classes", json={"join_code": room["join_code"]}).status_code == 200


def test_rotate_teacher_key():
    with TestClient(app) as client:
        room = _class(client)
        old = room["teacher_key"]
        r = client.post(f"/api/classes/{room['id']}/rotate-key", headers={"X-Teacher-Key": old})
        assert r.status_code == 200
        new = r.json()["teacher_key"]
        assert new != old
        assert client.get(f"/api/classes/{room['id']}/overview", headers={"X-Teacher-Key": old}).status_code == 403
        assert client.get(f"/api/classes/{room['id']}/overview", headers={"X-Teacher-Key": new}).status_code == 200
        assert client.post("/api/classes/teacher-login", json={"teacher_key": old}).status_code == 404


def test_guessing_codes_is_braked_per_ip_and_kind():
    with TestClient(app) as client:
        room = _class(client)
        s = _student(client, "猜码受害者")
        a = {"X-Forwarded-For": "203.0.113.7"}
        b = {"X-Forwarded-For": "203.0.113.8"}

        for _ in range(ratelimit.MAX_FAILURES):
            r = client.post(f"/api/students/{s['id']}/classes", json={"join_code": "ZZZZZZ"}, headers=a)
            assert r.status_code == 404
        r = client.post(f"/api/students/{s['id']}/classes", json={"join_code": room["join_code"]}, headers=a)
        assert r.status_code == 429 and "Retry-After" in r.headers
        # A spoofed left-hand entry does not get round it: the proxy-added last entry counts.
        spoof = {"X-Forwarded-For": "198.51.100.1, 203.0.113.7"}
        assert client.post("/api/students", json={"display_name": "x", "join_code": "ZZZZZZ"}, headers=spoof).status_code == 429

        # Other addresses and other kinds of code are unaffected.
        assert client.post(f"/api/students/{s['id']}/classes", json={"join_code": room["join_code"]}, headers=b).status_code == 200
        assert client.post("/api/students/login", json={"access_token": s["access_token"]}, headers=a).status_code == 200


def test_successful_joins_do_not_count():
    """A whole class behind one school IP can join at once."""
    with TestClient(app) as client:
        room = _class(client)
        shared = {"X-Forwarded-For": "192.0.2.50"}
        for i in range(ratelimit.MAX_FAILURES + 5):
            r = client.post("/api/students", json={"display_name": f"同学{i}", "join_code": room["join_code"]}, headers=shared)
            assert r.status_code == 200, r.text
