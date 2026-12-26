"""First-order splitting guidance must not treat coincident J values as proof."""
from fastapi.testclient import TestClient

from app.chemistry.validator import verify_structure
from app.database import SessionLocal
from app.main import app
from app.models import Case
from app.schemas import SignalAnalysisInput
from app.services.error_diagnosis import diagnose_attempt
from app.services.micro_lessons import get_micro_lesson


def test_no_key_tutor_explains_first_order_and_unresolved_splitting():
    with TestClient(app) as client:
        sid = client.post("/api/students", json={"display_name": "裂分练习"}).json()["id"]

        def ask(message):
            response = client.post("/api/tutor/chat", json={"student_id": sid, "message": message})
            assert response.status_code == 200
            return response.json()["tutor_reply"]["content"]

        rule = ask("n+1 规则中的 n 是什么？")
        assert all(term in rule for term in ("一级谱", "彼此等价", "相同的 J", "自身积分"))
        assert "不能" in ask("J 值相同就一定偶合吗？")
        assert "未分辨" in ask("单峰就没有偶合吗？")


def test_micro_lessons_teach_evidence_limits():
    rule = get_micro_lesson("multiplicity")["core_rule"]
    assert all(term in rule for term in ("一级谱", "彼此等价", "相同的 J"))
    lesson = get_micro_lesson("spin_coupling")
    assert "不能" in lesson["core_rule"] and "结构" in lesson["core_rule"]
    single = next(q for q in lesson["questions"] if q["id"] == "ml_sc_2")
    answer = next(o for o in single["options"] if o["id"] == single["correct_option"])
    assert "未分辨" in answer["label"]
    assert "交换" in single["explanation"]


def test_diagnosis_distinguishes_self_integration_from_neighbor_counts():
    with TestClient(app), SessionLocal() as db:
        case = db.query(Case).filter_by(code="CASE-07").one()

        def diagnose(text, analyses):
            return diagnose_attempt(
                db, 1, case, case.spectrum.signals, analyses, [], text,
                verify_structure(case.target_smiles, case.target_smiles),
            )

        result = diagnose("因为自身有2个氢所以裂分为三重峰", [
            SignalAnalysisInput(signal_label="H-a", multiplicity_guess="t", coupled_to_guess=["H-b"]),
            SignalAnalysisInput(signal_label="H-b", coupled_to_guess=["H-a"]),
        ])
        details = {e.error_type: e.detail for e in result.errors}
        for kind in ("multiplicity_error", "concept_error"):
            assert "彼此等价" in details[kind] and "自身积分" in details[kind]
        hints = [e.detail for e in result.errors if e.error_type == "coupling_error"]
        assert any("7.1" in hint and "不能" in hint for hint in hints)
        assert any("未报告" in hint and "偶合" in hint for hint in hints)
        assert not diagnose("裂分与自身积分无关，应看参与偶合的等价邻氢。", []).errors
        assert not diagnose("相邻碳上有 2H 所以三重峰", []).errors
