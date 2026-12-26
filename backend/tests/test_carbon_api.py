"""A paired paper is discoverable through the normal solver but never by DOI before reveal."""
from fastapi.testclient import TestClient

from app.database import SessionLocal
from app.main import app
from app.models import Case


def test_carbon_list_detail_attempt_and_hint_gates():
    with TestClient(app) as client:
        sid = client.post("/api/students", json={"display_name": "联合解谱测试"}).json()["id"]
        rows = client.get(f"/api/cases?student_id={sid}").json()["cases"]
        by_code = {r["code"]: r for r in rows}
        assert sum(r["has_carbon"] for r in rows) >= 400
        assert not by_code["CASE-01"]["has_carbon"]
        assert all("carbon_spectrum" not in r for r in rows)
        def detail(code):
            return client.get(f"/api/cases/{by_code[code]['id']}?student_id={sid}").json()
        assert detail("CASE-01")["carbon_spectrum"] is None
        before = detail("ADV-001")
        carbon = before["carbon_spectrum"]
        assert set(carbon) == {"nucleus", "data_source_type", "solvent", "frequency_mhz", "shifts_ppm"}
        assert carbon["nucleus"] == "13C" and carbon["frequency_mhz"] == 150
        assert carbon["solvent"] == before["solvent"] == "CDCl3"
        assert carbon["shifts_ppm"][:2] == [131.44, 131.25]
        doi = "10.1039/c8qo00368h"
        assert doi not in str(before)
        assert before.get("review") is None and "target_smiles" not in before
        path = f"/api/cases/{before['id']}/submit"
        wrong = client.post(path, json={"student_id": sid, "submitted_smiles": "C", "max_hint_level": 4}).json()
        assert wrong["carbon_spectrum"] is None and doi not in str(wrong)
        with SessionLocal() as db:
            target = db.get(Case, before["id"]).target_smiles
        result = client.post(path, json={"student_id": sid, "submitted_smiles": target}).json()
        assert result["is_correct"] and result["carbon_spectrum"] == {**carbon, "doi": doi}
        after = detail("ADV-001")
        assert after["carbon_spectrum"] == result["carbon_spectrum"]
        assert after["review"]["target_smiles"] == target
        assert after["review"]["step_by_step_solution"] == result["step_by_step_solution"]
        for level in (2, 4):
            hint = client.post("/api/tutor/hint", json={
                "student_id": sid, "case_id": by_code["ADV-003"]["id"], "hint_level": level,
            }).json()
            if level == 2:
                assert "碳位移" in hint["content"]
            viewed = detail("ADV-003")
            assert ("doi" in viewed["carbon_spectrum"]) == (level == 4)
            assert bool(viewed.get("review")) == (level == 4)
