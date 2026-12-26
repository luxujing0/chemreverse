import os
import tempfile
from pathlib import Path

if os.environ.get("TEST_DATABASE_URL"):
    os.environ["DATABASE_URL"] = os.environ["TEST_DATABASE_URL"]
elif "DATABASE_URL" not in os.environ:
    tmp = Path(tempfile.mkdtemp(prefix="chemreverse_blind_")) / "test.db"
    os.environ["DATABASE_URL"] = f"sqlite:///{tmp.as_posix()}"

from fastapi.testclient import TestClient

from app.chemistry import validator
from app.database import SessionLocal
from app.main import app
from app.models import BlindStreak, Case
from app.retired_cases import RETIRED_CODES


def test_blind_streak(monkeypatch):
    with TestClient(app) as client:
        sid = client.post("/api/students", json={"display_name": "私人昵称"}).json()["id"]
        path = f"/api/students/{sid}/blind-streak"
        assert client.get(path, headers={"X-Student-Token": ""}).status_code == 403
        assert client.post(path + "/start", headers={"X-Student-Token": ""}).status_code == 403
        assert client.get(path).json()["question"] is None
        state = client.post(path + "/start").json()
        assert client.post(path + "/start").json() == client.get(path).json() == state
        q = state["question"]
        assert q["difficulty"] >= 4
        assert set(q) == {"formula", "difficulty", "round_id", "spectrum"}
        assert all(not s["coupled_to"] and not s["shift_category"] and not s["d2o_exchangeable"]
                   for s in q["spectrum"]["signals"])
        with SessionLocal() as db:
            case = db.get(Case, db.get(BlindStreak, sid).case_id)
            assert case.code not in RETIRED_CODES and "@" not in case.target_smiles
            assert case.code not in str(q) and "doi.org" not in str(q)
            payload = {"round_id": q["round_id"], "smiles": case.target_smiles}
        submit = path + "/answer"
        assert client.post(submit, json=payload, headers={"X-Student-Token": ""}).status_code == 403
        assert client.post(submit, json={**payload, "smiles": "bad!"}).status_code == 422
        with monkeypatch.context() as patch:
            patch.setattr(validator, "RDKIT_AVAILABLE", False)
            assert client.post(submit, json=payload).status_code == 503
        won = client.post(submit, json=payload).json()
        assert won["correct"] and won["best"] == won["current"] == 1
        assert won["question"]["round_id"] != q["round_id"]
        assert client.post(submit, json=payload).status_code == 409
        with SessionLocal() as db:
            assert db.get(BlindStreak, sid).case_id != case.id
        lost = client.post(submit, json={"round_id": won["question"]["round_id"], "smiles": "[He]"}).json()
        assert not lost["correct"] and lost["current"] == 0 and lost["best"] == 1
        assert lost["question"] is None and {"best": 1, "mine": True} in lost["leaderboard"]
        assert "私人昵称" not in str(lost["leaderboard"])
        assert client.post(path + "/start").json()["best"] == 1
        client.post(f"/api/students/{sid}/reset")
        assert client.get(path).json()["best"] == 0


def test_blind_pool_obeys_audit_beyond_smiles(monkeypatch):
    from app.routers import blind_streak

    with TestClient(app), SessionLocal() as db:
        pool = blind_streak._pool(db)
        assert not pool.filter(Case.code.in_(blind_streak._EXCLUDED)).count()
        case = pool.first()
        assert case is not None and "@" not in case.target_smiles
        monkeypatch.setattr(blind_streak, "_EXCLUDED", blind_streak._EXCLUDED | {case.code})
        assert not blind_streak._pool(db).filter(Case.id == case.id).count()
