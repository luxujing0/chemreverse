"""ADV fragment choices are notes, including in databases with placeholder answer keys."""
from fastapi.testclient import TestClient

from app.database import SessionLocal
from app.main import app
from app.models import Attempt, Case


def test_adv_fragment_notes_are_saved_without_credit_or_penalty():
    with TestClient(app) as client, SessionLocal() as db:
        case = db.query(Case).filter_by(code="ADV-012").one()
        # The molecule contains no CH2 or CH3, yet old snapshots list both.
        placeholder = ["Ar-H", "-CH2-", "-CH3"]
        for fragments, answer, expected_score in [
            (["Ar-H"], case.target_smiles, 100),
            (placeholder, "C", 0),
        ]:
            sid = client.post("/api/students", json={"display_name": "片段笔记"}).json()["id"]
            response = client.post(f"/api/cases/{case.id}/submit", json={
                "student_id": sid, "submitted_smiles": answer, "selected_fragments": fragments,
            })
            assert response.status_code == 200
            result = response.json()
            assert result["score"] == expected_score
            assert result["is_correct"] == (expected_score == 100)
            assert all(e["error_type"] != "fragment_error" for e in result["errors"])
            assert all(k["code"] != "fragment_recognition" for k in result["updated_mastery"])
            assert not any("片段" in line for line in result["correct_judgments"])
            assert db.get(Attempt, result["attempt_id"]).selected_fragments == fragments


def test_curated_teaching_fragments_still_receive_feedback():
    with TestClient(app) as client, SessionLocal() as db:
        sid = client.post("/api/students", json={"display_name": "教学题片段"}).json()["id"]
        for code in ("CASE-07", "CASE-31"):
            case = db.query(Case).filter_by(code=code).one()
            result = client.post(f"/api/cases/{case.id}/submit", json={
                "student_id": sid, "submitted_smiles": case.target_smiles, "selected_fragments": ["-OH"],
            }).json()
            assert result["is_correct"] and result["score"] < 100
            assert any(e["error_type"] == "fragment_error" for e in result["errors"])
