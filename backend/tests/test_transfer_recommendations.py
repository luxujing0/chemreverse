"""Transfer practice must offer another answerable, unexposed reading question."""
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import event

from app.database import SessionLocal
from app.main import app
from app.models import Attempt, Case, TutorConversation
from app.services.adaptive_engine import get_mastery_map, recommend_next_case
from app.services.reading_checks import reading_case_codes, reading_check
from app.services.stereo_grading import ALKENE_PAIRS, assessed_topics, pending_stereo


@pytest.fixture()
def practice():
    with TestClient(app) as client, SessionLocal() as db:
        sid = client.post("/api/students", json={"display_name": "换题验证"}).json()["id"]
        cases = {c.code: c for c in db.query(Case).filter(Case.code.like("CASE-%"))}
        yield db, sid, cases
        db.rollback()


def miss(db, sid, case):
    db.add(Attempt(student_id=sid, case_id=case.id, is_correct=False))
    db.flush()


def test_transfer_picks_matching_question_and_steps_down_after_two_misses(practice):
    db, sid, cases = practice
    miss(db, sid, cases["CASE-05"])
    for previous, expected in (("CASE-05", "CASE-06"), ("CASE-06", "CASE-11")):
        result = recommend_next_case(db, sid, cases[previous].id, transfer_kp_code="multiplicity")
        assert result["reason_mode"] == "transfer" and result["case_code"] == expected
        check = reading_check(cases[expected])
        assert result["target_knowledge_point"]["code"] == check.knowledge_point_code == "multiplicity"
        assert check.signal_label in result["reason"]
        miss(db, sid, cases[expected])


def test_walkthrough_changed_spectrum_and_attempts_do_not_count_as_transfer(practice):
    db, sid, cases = practice
    miss(db, sid, cases["CASE-05"])
    db.add(TutorConversation(student_id=sid, case_id=cases["CASE-06"].id, role="tutor",
                             message_type="hint", hint_level=4, content="讲解"))
    db.flush()
    result = recommend_next_case(db, sid, transfer_kp_code="multiplicity")
    assert result["reason_mode"] == "transfer" and result["case_code"] == "CASE-11"
    cases["CASE-11"].spectrum.signals[0].ppm += 0.01
    db.flush()
    assert recommend_next_case(db, sid, transfer_kp_code="multiplicity") == recommend_next_case(db, sid)


def test_named_drill_precedes_transfer_and_prefers_answerable_questions(practice):
    db, sid, cases = practice
    result = recommend_next_case(db, sid, focus_kp_code="multiplicity", transfer_kp_code="integration")
    assert result["reason_mode"] == "user_selected"
    assert reading_check(cases[result["case_code"]]).knowledge_point_code == "multiplicity"
    assert recommend_next_case(db, sid, transfer_kp_code="unknown") == recommend_next_case(db, sid)


def test_only_reviewed_question_excluded_falls_back(practice):
    db, sid, cases = practice
    excluded = cases["CASE-09"].id
    result = recommend_next_case(db, sid, excluded, transfer_kp_code="fragment_recognition")
    assert result == recommend_next_case(db, sid, excluded)


@pytest.mark.parametrize("mode", ["user_selected", "spaced_review", "weak_spot"])
def test_equivalence_needs_its_own_question_even_when_integration_shares_the_tag(practice, mode):
    db, sid, cases = practice
    topic = "chemical_equivalence"
    records = get_mastery_map(db, sid)
    records["chemical_shift"].mastery_score = 0.9
    rec = records[topic]
    rec.status, rec.mastery_score = "weak", 0.1
    if mode == "spaced_review":
        rec.status, rec.mastery_score = "proficient", 0.8
        rec.next_review_at = datetime.now(timezone.utc) - timedelta(days=1)
    # Leave a single usable equivalence check. Other cases carry the topic tag alone.
    for code in reading_case_codes(topic) - {"CASE-01"}:
        db.add(TutorConversation(student_id=sid, case_id=cases[code].id, role="tutor",
                                 message_type="hint", hint_level=4, content="讲解"))
    db.flush()
    result = recommend_next_case(db, sid, focus_kp_code=topic if mode == "user_selected" else None)
    assert result["reason_mode"] == mode
    assert result["target_knowledge_point"]["code"] == topic
    assert result["case_code"] == "CASE-01"
    assert reading_check(cases[result["case_code"]]).knowledge_point_code == topic
    if mode != "weak_spot":
        assert "H-a" in result["reason"]
    result = recommend_next_case(db, sid, exclude_case_id=cases["CASE-01"].id,
                                 focus_kp_code=topic if mode == "user_selected" else None)
    assert result["target_knowledge_point"] is None
    assert "综合练习" in result["reason"]


def test_exhausted_drill_explains_fallback_and_stays_within_difficulty_window(practice):
    db, sid, cases = practice
    miss(db, sid, cases["CASE-05"])
    result = recommend_next_case(db, sid, focus_kp_code="aromatic_substitution")
    assert result["difficulty"] in (2, 3)
    assert "暂无" in result["reason"] and "综合练习" in result["reason"]
    assert result["target_knowledge_point"] is None


def _walkthrough(db, sid, case):
    db.add(TutorConversation(student_id=sid, case_id=case.id, role="tutor",
                             message_type="hint", hint_level=4, content="讲解"))


@pytest.mark.parametrize("due", [False, True])
def test_coupling_drill_uses_graded_notes_then_falls_back_instead_of_an_experimental_tag(practice, due):
    db, sid, cases = practice
    topic = "spin_coupling"
    if due:
        rec = get_mastery_map(db, sid)[topic]
        rec.status, rec.mastery_score = "proficient", 0.8
        rec.next_review_at = datetime.now(timezone.utc) - timedelta(days=1)
    for code in ("CASE-12", "CASE-29", "CASE-06"):
        db.add(Attempt(student_id=sid, case_id=cases[code].id, is_correct=True))
        db.flush()
    focus = None if due else topic
    result = recommend_next_case(db, sid, focus_kp_code=focus)
    assert result["reason_mode"] == ("spaced_review" if due else "user_selected")
    assert result["case_code"] in {"CASE-05", "CASE-07", "CASE-17"}
    assert "逐峰笔记" in result["reason"] and "偶合" in result["reason"]
    for code in ("CASE-05", "CASE-07", "CASE-17"):
        _walkthrough(db, sid, cases[code])
    db.flush()
    result = recommend_next_case(db, sid, focus_kp_code=focus)
    assert result["reason_mode"] == "general" and result["target_knowledge_point"] is None
    assert "暂无" in result["reason"] and "综合练习" in result["reason"]


def test_stereo_drill_needs_a_reviewed_question_or_current_geometry_evidence(practice):
    db, sid, cases = practice
    topic = "stereochemical_nmr"
    for code in reading_case_codes(topic):
        _walkthrough(db, sid, cases[code])
    for case in db.query(Case).filter(Case.code.in_(ALKENE_PAIRS)):
        if case.code not in {"CASE-17", "CASE-19"}:
            _walkthrough(db, sid, case)
    cases["CASE-17"].spectrum.signals[0].ppm += 0.01
    db.flush()
    assert pending_stereo(cases["CASE-17"])
    result = recommend_next_case(db, sid, focus_kp_code=topic)
    assert result["case_code"] == "CASE-19"
    assert "E/Z" in result["reason"] and "手绘" in result["reason"]
    result = recommend_next_case(db, sid, cases["CASE-19"].id, focus_kp_code=topic)
    assert result["reason_mode"] == "general" and result["target_knowledge_point"] is None


@pytest.mark.parametrize("topic", ["full_structure_elucidation", "integrated_analysis"])
def test_structure_drills_explain_a_submission_that_scores_the_requested_skill(practice, topic):
    db, sid, cases = practice
    result = recommend_next_case(db, sid, focus_kp_code=topic)
    selected = db.get(Case, result["case_id"])
    assert topic in assessed_topics(selected)
    assert ("full_structure_elucidation" in assessed_topics(selected)) == (topic == "full_structure_elucidation")
    assert "手绘" in result["reason"] and "SMILES" in result["reason"]
    # Hand-drawn answers on dual-tagged cases assess full structure, not integrated analysis.
    miss(db, sid, cases["CASE-01"])
    result = recommend_next_case(db, sid, focus_kp_code=topic)
    assert result["reason_mode"] == "general" and result["difficulty"] == 1


def test_fragment_drill_needs_a_real_answer_key_when_no_reading_check_is_available(practice):
    db, sid, cases = practice
    topic = "fragment_recognition"
    for code in reading_case_codes(topic):
        _walkthrough(db, sid, cases[code])
    for case in cases.values():
        if topic in assessed_topics(case):
            case.expected_fragments = []
    db.flush()
    result = recommend_next_case(db, sid, focus_kp_code=topic)
    assert result["target_knowledge_point"] is None and "综合练习" in result["reason"]


def test_cold_recommendation_query_budget_includes_fingerprint_validation(practice):
    db, sid, cases = practice
    miss(db, sid, cases["CASE-05"])
    for options in (
        {"transfer_kp_code": "multiplicity"}, {"transfer_kp_code": "fragment_recognition"},
        {"focus_kp_code": "stereochemical_nmr"}, {"focus_kp_code": "spin_coupling"},
        {"focus_kp_code": "full_structure_elucidation"},
    ):
        db.expunge_all()
        selects = []

        def count(conn, cursor, statement, parameters, context, executemany):
            if statement.startswith("SELECT"):
                selects.append(statement)

        event.listen(db.get_bind(), "before_cursor_execute", count)
        try:
            result = recommend_next_case(db, sid, **options)
        finally:
            event.remove(db.get_bind(), "before_cursor_execute", count)
        assert (result["reason_mode"] == "transfer") == (options.get("transfer_kp_code") == "multiplicity")
        assert len(selects) <= 6
