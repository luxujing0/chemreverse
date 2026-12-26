"""Only assigned, stoichiometrically consistent groups can disappear in the teaching overlay."""
from fastapi.testclient import TestClient

from app.database import SessionLocal
from app.main import app
from app.models import Case
from app.services.micro_lessons import get_micro_lesson


def test_exchange_lesson_limits_acid_identification_to_given_options():
    lesson = get_micro_lesson("exchangeable_protons")
    question = next(q for q in lesson["questions"] if q["id"] == "ml_ex_1")
    assert "下列" in question["prompt"] and "确凿" not in question["prompt"]
    assert "酚羟基" in question["explanation"]
    assert "溶剂" in lesson["core_rule"] and "温度" in lesson["core_rule"]


def test_d2o_overlay_distinguishes_real_assignments_from_broad_and_overlapping_peaks():
    with TestClient(app) as client, SessionLocal() as db:
        cases = {c.code: c for c in db.query(Case).filter(
            Case.code.in_(["CASE-11", "CASE-20", "ADV-267", "ADV-001", "NMR-007", "NMR-140", "NMR-147"])
        )}

        def spectrum(code):
            response = client.get(f"/api/cases/{cases[code].id}")
            assert response.status_code == 200
            return response.json()["spectrum"]

        for code in ("ADV-267", "ADV-001", "NMR-140", "NMR-147"):
            data = spectrum(code)
            assert not any(s["d2o_exchangeable"] for s in data["signals"]), code
            assert data["d2o_simulation_available"] is False, code

        # Broad N-methyl lines in a tertiary amide do not represent exchangeable H.
        broad = spectrum("NMR-007")
        assert any("宽" in s["multiplicity_zh"] for s in broad["signals"])
        assert broad["d2o_simulation_available"] is True
        assert not any(s["d2o_exchangeable"] for s in broad["signals"])
        for code, label in [("CASE-11", "H-b"), ("CASE-20", "H-a")]:
            data = spectrum(code)
            assert data["d2o_simulation_available"] is True
            assert [s["label"] for s in data["signals"] if s["d2o_exchangeable"]] == [label]


def test_d2o_overlay_rejects_more_assigned_h_than_the_structure_allows():
    from app.services.provenance import d2o_simulation_labels

    with TestClient(app), SessionLocal() as db:
        case = db.query(Case).filter_by(code="CASE-11").one()
        assert d2o_simulation_labels(case) == {"H-b"}
        # Simulate a mislabelled overlapping group without changing the fixture on disk.
        next(s for s in case.spectrum.signals if s.label == "H-b").integration = 2
        assert d2o_simulation_labels(case) is None
