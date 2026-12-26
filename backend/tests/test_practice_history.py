"""Only a compact practice summary should cross the attempt history boundary."""
from fastapi.testclient import TestClient

from app.database import SessionLocal
from app.main import app
from app.models import Attempt, Case


def test_history_shows_saved_evidence_without_regrading_or_exposing_private_fields():
    with TestClient(app) as client, SessionLocal() as db:
        sid = client.post("/api/students", json={"display_name": "练习历史"}).json()["id"]
        cid = db.query(Case.id).filter_by(code="CASE-01").scalar()
        for summary in [
            {"original_smiles": "private-value"},
            {"assessment": {"kind": "private-value", "counted": []}},
            {"assessment": {"kind": "correction", "counted": ["A", "B"], "outcomes": {"private-value": True}}},
            {"assessment": {"kind": "review", "counted": [], "corrected": ["private-value"]}},
        ]:
            db.add(Attempt(student_id=sid, case_id=cid, diagnosis_summary=summary, score=0.37))
        db.commit()

        for endpoint, key in [("dashboard", "recent_attempts"), ("profile", "attempt_history")]:
            response = client.get(f"/api/students/{sid}/{endpoint}")
            assert response.status_code == 200, response.text
            rows = response.json()[key]
            assert len(rows) == 4
            assert rows[0]["assessment"] == {"kind": "review", "count": 0}
            assert rows[1]["assessment"] == {"kind": "correction", "count": 2}
            assert all("assessment" not in row for row in rows[2:])
            assert all(row["score"] == 0.37 for row in rows)
            assert "private-value" not in str(rows)
            assert ("max_hint_level" in rows[0]) == (endpoint == "profile")
