"""First-order splitting guidance must not treat coincident J values as proof."""
from fastapi.testclient import TestClient

from app.chemistry.validator import verify_structure
from app.database import SessionLocal
from app.main import app
from app.models import Case, Signal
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
        for message, kp in [
            ("怎样从积分判断氢数？", "integration"),
            ("怎么判断化学等价？", "chemical_equivalence"),
            ("苯环取代位置如何区分？", "aromatic_substitution"),
            ("D₂O 交换能说明什么？", "exchangeable_protons"),
            ("怎么把 400 MHz 谱的 ppm 间隔换算成 Hz？", "coupling_constant"),
        ]:
            assert ask(message) == get_micro_lesson(kp)["core_rule"]


def test_micro_lessons_teach_evidence_limits():
    rule = get_micro_lesson("multiplicity")["core_rule"]
    assert all(term in rule for term in ("一级谱", "彼此等价", "相同的 J"))
    lesson = get_micro_lesson("spin_coupling")
    assert "不能" in lesson["core_rule"] and "结构" in lesson["core_rule"]
    single = next(q for q in lesson["questions"] if q["id"] == "ml_sc_2")
    answer = next(o for o in single["options"] if o["id"] == single["correct_option"])
    assert "未分辨" in answer["label"]
    assert "交换" in single["explanation"]


def test_hint_peak_list_respects_m_folding_and_keeps_specific_evidence_for_review(monkeypatch):
    from app.services.tutor_service import llm_client

    prompts = []

    def capture(system, prompt, fallback, **kwargs):
        prompts.append(prompt)
        return fallback, "pedagogical_rule_engine"

    monkeypatch.setattr(llm_client, "generate", capture)
    with TestClient(app) as client, SessionLocal() as db:
        case = db.query(Case).filter_by(code="EXP-16").one()
        sid = client.post("/api/students", json={"display_name": "多重性显示"}).json()["id"]
        params = {"student_id": sid, "case_id": case.id}
        before = client.post("/api/tutor/hint", json={**params, "hint_level": 1}).json()["content"]
        assert "6.69 (1H, m)" in before and "5.63 (1H, m)" in before
        assert "1H, dt" not in prompts[-1] and "9.4" not in prompts[-1]
        client.post("/api/tutor/chat", json={**params, "message": "怎样读多重峰？"})
        assert "1H, dt" not in prompts[-1] and "9.4" not in prompts[-1]
        after = client.post("/api/tutor/hint", json={**params, "hint_level": 4}).json()["content"]
        assert "9.4 Hz" in after and "1H, dt" in prompts[-1]


def test_folded_m_is_a_neutral_observation_not_an_exact_splitting_answer():
    with TestClient(app), SessionLocal() as db:
        case = db.query(Case).filter_by(code="EXP-16").one()
        signals = {s.label: s for s in case.spectrum.signals}
        assert signals["H-c"].multiplicity == signals["H-d"].multiplicity == "dt"

        def diagnose(guess):
            # Keep an unrelated integral error so an undeserved extra point also changes the score.
            return diagnose_attempt(
                db, 1, case, case.spectrum.signals, [
                    SignalAnalysisInput(signal_label="H-c", multiplicity_guess=guess, integration_guess=99),
                    SignalAnalysisInput(signal_label="H-d", multiplicity_guess=guess),
                ], [], "", verify_structure(case.target_smiles, case.target_smiles),
            )

        blank = diagnose(None)
        assert diagnose("m") == blank
        assert diagnose("dt").process_score > blank.process_score
        assert diagnose("td").process_score < blank.process_score
        assert [e.error_type for e in diagnose("td").errors].count("multiplicity_error") == 2


def test_m_only_abstains_for_the_complex_patterns_folded_by_the_viewer():
    with TestClient(app), SessionLocal() as db:
        case = db.query(Case).filter_by(code="CASE-07").one()
        for kind in ("p", "quint", "sext", "sept", "oct", "nonet", "dt", "td", "ddd", "dq", "qd",
                     "s", "d", "t", "q", "dd", "m"):
            signal = Signal(label="H-a", ppm=4.12, multiplicity=kind, multiplicity_zh=kind, integration=2)
            result = diagnose_attempt(
                db, 1, case, [signal], [SignalAnalysisInput(signal_label=signal.label, multiplicity_guess="m")],
                [], "", verify_structure(case.target_smiles, case.target_smiles),
            )
            assert bool(result.errors) == (kind in {"s", "d", "t", "q", "dd"}), kind
            assert any("多重性识别正确" in text for text in result.correct_judgments) == (kind == "m"), kind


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
