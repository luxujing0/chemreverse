"""Student-visible provenance and legacy database withdrawal boundaries."""
from fastapi.testclient import TestClient

from app.database import SessionLocal
from app.main import app
from app.models import Case, Spectrum, TutorConversation
from app.routers import blind_streak, tutor


def test_frequency_is_missing_on_public_responses_and_never_guessed_for_blind():
    with TestClient(app) as client, SessionLocal() as db:
        cases = client.get("/api/cases").json()["cases"]
        missing = {c["code"] for c in cases if c["frequency_mhz"] is None}
        expected = {row.code for row in db.query(Case.code).join(Spectrum).filter(
            Spectrum.data_source_note.contains("频率未注明")
        )}
        assert missing == expected and {"EXP-22", "EXP-23", "NMR-002"} <= missing
        assert not blind_streak._pool(db).filter(Case.code.in_(missing | {"CASE-25", "ADV-655"})).count()
        for row in cases:
            if row["code"] not in missing:
                continue
            detail = client.get(f"/api/cases/{row['id']}").json()
            assert detail["frequency_mhz"] is detail["spectrum"]["frequency_mhz"] is None
            assert "频率未注明" in detail["spectrum"]["data_source_note"]
            assert not row["has_carbon"] and detail["carbon_spectrum"] is None
            if row["code"] == "EXP-23":
                assert detail["solvent"] == detail["spectrum"]["solvent"] == "未注明"


def test_tutor_cannot_teach_a_withdrawn_case_in_an_existing_database(monkeypatch):
    with TestClient(app) as client, SessionLocal() as db:
        # A retired case remains in an upgraded database to preserve historical attempts.
        case = db.query(Case).filter_by(code="ADV-001").one()
        monkeypatch.setattr(tutor, "RETIRED_CODES", {case.code})
        sid = client.post("/api/students", json={"display_name": "下架检查"}).json()["id"]
        for case_id in (case.id, 9999999):
            body = {"student_id": sid, "case_id": case_id}
            assert client.post("/api/tutor/hint", json={**body, "hint_level": 4}).status_code == 404
            assert client.post("/api/tutor/chat", json={**body, "message": "裂分"}).status_code == 404
        assert not db.query(TutorConversation).filter_by(student_id=sid).count()
        assert client.post("/api/tutor/chat", json={"student_id": sid, "message": "裂分"}).status_code == 200
