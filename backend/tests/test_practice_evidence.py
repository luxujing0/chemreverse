"""A correct molecule, a demonstrated skill and a second try are different evidence."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from app.database import SessionLocal
from app.main import app
from app.models import Attempt, Case, ErrorRecord, KnowledgePoint, MasteryRecord, TutorConversation
from app.routers.cases import option_handle
from app.services.reading_checks import reading_check


@pytest.fixture()
def practice():
    with TestClient(app) as client, SessionLocal() as db:
        sid = client.post("/api/students", json={"display_name": "过程证据"}).json()["id"]
        yield client, db, sid


def case_for(db, code):
    return db.query(Case).filter_by(code=code).one()


def send(practice, code, *, card=None, smiles=None, **notes):
    client, db, sid = practice
    case = case_for(db, code)
    payload = {"student_id": sid, **notes}
    if card:
        payload["submitted_option_id"] = option_handle(code, card)
    else:
        payload["submitted_smiles"] = smiles or case.target_smiles
    response = client.post(f"/api/cases/{case.id}/submit", json=payload)
    assert response.status_code == 200, response.text
    return response.json()


def snapshot(practice):
    _, db, sid = practice
    db.expire_all()
    return {
        kp.code: (r.mastery_score, r.attempts_count, r.confidence, r.correct_count, r.status,
                  r.recent_error_streak, r.hint_dependency, r.last_practiced_at, r.next_review_at)
        for r, kp in db.query(MasteryRecord, KnowledgePoint).join(KnowledgePoint).filter(
            MasteryRecord.student_id == sid
        )
    }


def changes(response):
    return {r["code"]: r["delta"] for r in response["updated_mastery"]}


def test_card_that_only_tests_formula_cannot_award_three_unseen_skills(practice):
    start = snapshot(practice)
    for code, option in [("CASE-05", "opt_etbr"), ("CASE-21", "opt_phacety")]:
        for i in range(4):
            result = send(practice, code, card=option)
            assert result["is_correct"] and result["reward"]["first_solve"] == (i == 0)
            assert changes(result) == {}
            assert result["assessment"]["kind"] == ("first" if not i else "review")
            assert result["assessment"]["outcomes"] == {}
            assert snapshot(practice) == start
    assert len(start) == 12


def test_drill_opens_with_the_same_graded_instruction_as_its_recommendation(practice):
    client, db, sid = practice
    params = {"student_id": sid, "focus_kp": "full_structure_elucidation"}
    rec = client.get("/api/cases/recommend", params=params).json()
    detail = client.get(f"/api/cases/{rec['case_id']}", params=params).json()
    assert detail["practice_action"] in rec["reason"]
    assert "手绘" in detail["practice_action"] and "SMILES" in detail["practice_action"]
    case = case_for(db, "EXP-16")
    params["focus_kp"] = "spin_coupling"
    assert not client.get(f"/api/cases/{case.id}", params=params).json()["practice_action"]
    case = case_for(db, "CASE-05")
    params["focus_kp"] = "multiplicity"
    detail = client.get(f"/api/cases/{case.id}", params=params).json()
    assert detail["reading_check"] and not detail["practice_action"]


def test_wrong_isomer_does_not_invent_missing_subskill_evidence(practice):
    before = snapshot(practice)
    result = send(practice, "CASE-07", card="opt_mp")
    assert not result["is_correct"] and result["errors"][0]["error_type"] == "structure_error"
    assert result["errors"][0].get("signal_label") is None
    assert not changes(result) and snapshot(practice) == before
    corrected = send(practice, "CASE-07", card="opt_ea")
    assert corrected["is_correct"] and corrected["assessment"]["kind"] == "correction"
    assert snapshot(practice) == before


def test_each_direct_observation_counts_once_even_on_different_skill_topic(practice):
    # In CASE-05 the default topics omit integration. This is real evidence nevertheless.
    first = send(practice, "CASE-05", smiles="CCCl", signal_analyses=[
        {"signal_label": "H-a", "integration_guess": 2, "multiplicity_guess": "t"},
    ])
    assert not first["is_correct"]
    assert set(changes(first)) == {"multiplicity", "integration"}
    assert changes(first)["multiplicity"] < 0 < changes(first)["integration"]
    before = snapshot(practice)
    twice = send(practice, "CASE-05", smiles="CCCl", signal_analyses=[
        {"signal_label": "H-a", "integration_guess": 2, "multiplicity_guess": "t"},
    ])
    assert twice["assessment"]["kind"] == "retry"
    assert not changes(twice) and snapshot(practice) == before
    fixed = send(practice, "CASE-05", signal_analyses=[
        {"signal_label": "H-a", "multiplicity_guess": "q", "coupled_to_guess": ["H-b"]},
    ])
    assert fixed["assessment"]["kind"] == "correction"
    assert fixed["assessment"]["corrected"] == ["multiplicity"]
    assert set(changes(fixed)) == {"spin_coupling"}
    assert snapshot(practice)["multiplicity"] == before["multiplicity"]
    again = send(practice, "CASE-05", signal_analyses=[{"signal_label": "H-b", "shift_category": "aliphatic"}])
    assert not changes(again) and again["assessment"]["kind"] == "review"
    new = send(practice, "CASE-06", signal_analyses=[{"signal_label": "H-b", "multiplicity_guess": "d"}])
    assert changes(new)["multiplicity"] > 0 and new["assessment"]["kind"] == "first"


def test_walkthrough_before_first_submission_cannot_look_independent(practice):
    client, db, sid = practice
    case = case_for(db, "CASE-05")
    before = snapshot(practice)
    assert client.post("/api/tutor/hint", json={"student_id": sid, "case_id": case.id, "hint_level": 4}).is_success
    for _ in range(2):
        res = send(practice, "CASE-05", signal_analyses=[{"signal_label": "H-a", "integration_guess": 2}],
                   max_hint_level=0, hints_used=0)
        assert res["assessment"]["kind"] in {"walkthrough", "review"}
        assert res["is_correct"] and not changes(res)
    assert snapshot(practice) == before


def test_singlet_pairing_can_be_corrected_explicitly_but_not_by_clearing_it(practice):
    first = send(practice, "CASE-12", smiles="C", signal_analyses=[
        {"signal_label": "H-b", "coupled_to_guess": ["H-a"]},
    ])
    assert changes(first)["spin_coupling"] < 0
    skipped = send(practice, "CASE-12", smiles="C", signal_analyses=[
        {"signal_label": "H-b", "coupled_to_guess": []},
    ])
    assert "spin_coupling" not in skipped["assessment"]["outcomes"]
    assert not skipped["assessment"]["corrected"]
    fixed = send(practice, "CASE-12", signal_analyses=[
        {"signal_label": "H-b", "no_resolved_partner": True},
    ])
    assert fixed["assessment"]["corrected"] == ["spin_coupling"]
    assert "spin_coupling" not in changes(fixed)
    wrong = send(practice, "CASE-05", signal_analyses=[
        {"signal_label": "H-b", "no_resolved_partner": True},
    ])
    assert changes(wrong)["spin_coupling"] < 0
    assert "未分辨出" in wrong["errors"][0]["detail"]


@pytest.mark.parametrize("code,label", [("EXP-16", "H-c"), ("CASE-13", "H-a"), ("CASE-01", "H-a")])
def test_absent_or_unverified_partner_keys_do_not_supply_evidence(practice, code, label):
    for choice in [{"no_resolved_partner": True}, {"coupled_to_guess": ["H-b"]}]:
        result = send(practice, code, signal_analyses=[{"signal_label": label, **choice}])
        assert "spin_coupling" not in result["assessment"]["outcomes"]
        assert "暂不计分" in str(result["observation_notes"])


@pytest.mark.parametrize("notes", [
    [{"signal_label": "H-a", "integration_guess": 2}] * 100,
    [{"signal_label": "H-a", "no_resolved_partner": True, "coupled_to_guess": ["H-b"]}],
])
def test_duplicate_or_contradictory_peak_answers_cannot_inflate_process_score(practice, notes):
    client, db, sid = practice
    cid = case_for(db, "CASE-05").id
    result = client.post(f"/api/cases/{cid}/submit", json={
        "student_id": sid, "submitted_smiles": "C", "signal_analyses": notes,
    })
    assert result.status_code == 422
    assert not db.query(Attempt).filter_by(student_id=sid).count()


@pytest.mark.parametrize("answer", [
    {}, {"submitted_smiles": "CC("}, {"submitted_option_id": "stale-card"},
    {"submitted_smiles": "CCBr", "submitted_option_id": "opt_etbr"},
])
def test_unreadable_or_conflicting_structures_do_not_consume_a_first_try(practice, answer):
    client, db, sid = practice
    case = case_for(db, "CASE-05")
    before = snapshot(practice)
    response = client.post(f"/api/cases/{case.id}/submit", json={
        "student_id": sid, **answer, "reading_answer": {"code": "read-05-v1", "choice": 1},
    })
    assert response.status_code == 422 and "未计分" in response.json()["detail"]
    assert not db.query(Attempt).filter_by(student_id=sid).count()
    assert snapshot(practice) == before
    assert send(practice, case.code)["assessment"]["kind"] == "first"


def test_lower_hints_are_server_observed_and_distinguished_from_walkthroughs(practice):
    client, db, sid = practice
    case = case_for(db, "CASE-05")
    assert client.post("/api/tutor/hint", json={"student_id": sid, "case_id": case.id, "hint_level": 2}).is_success
    assisted = send(practice, "CASE-05", signal_analyses=[{"signal_label": "H-a", "integration_guess": 2}])
    assert assisted["assessment"]["kind"] == "assisted"
    assert 0 < changes(assisted)["integration"] < 0.152


def test_experimental_pairing_and_folded_m_are_neutral(practice):
    result = send(practice, "EXP-16", signal_analyses=[
        {"signal_label": "H-c", "multiplicity_guess": "m", "coupled_to_guess": ["H-a"]},
    ])
    ignored = {"spin_coupling", "coupling_constant", "multiplicity"}
    assert not ignored.intersection(result["assessment"]["outcomes"])
    assert ignored.isdisjoint(changes(result))
    assert "暂不计分" in str(result["observation_notes"])


def test_old_solve_without_a_summary_cannot_be_reused_for_credit(practice):
    _, db, sid = practice
    case = case_for(db, "CASE-05")
    db.add(Attempt(student_id=sid, case_id=case.id, diagnosis_summary={}, is_correct=True))
    db.commit()
    old = snapshot(practice)
    result = send(practice, "CASE-05", signal_analyses=[{"signal_label": "H-a", "multiplicity_guess": "q"}])
    assert result["assessment"]["kind"] == "review"
    assert not changes(result) and snapshot(practice) == old


def test_simultaneous_submissions_update_skill_and_first_solve_once(practice):
    client, db, sid = practice
    cid = case_for(db, "CASE-05").id
    payload = {"student_id": sid, "submitted_option_id": "opt_etbr",
               "signal_analyses": [{"signal_label": "H-a", "multiplicity_guess": "q"}]}

    def submit(_):
        response = client.post(f"/api/cases/{cid}/submit", json=payload)
        assert response.is_success, response.text
        return response.json()

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(submit, range(2)))
    assert all(r["is_correct"] for r in results)
    assert sum("multiplicity" in changes(r) for r in results) == 1
    assert sum(r["reward"]["first_solve"] for r in results) == 1
    assert snapshot(practice)["multiplicity"][1] == 1


def test_hint_resume_uses_latest_messages_and_keeps_earlier_hints_private(practice):
    client, db, sid = practice
    c = case_for(db, "CASE-05")
    other = case_for(db, "CASE-06")
    now = datetime.now(timezone.utc)
    for i in range(46):
        level = {0: 1, 1: 2, 2: 2, 45: 3}.get(i)
        db.add(TutorConversation(student_id=sid, case_id=c.id, role="tutor",
            message_type="hint" if level else "chat", hint_level=level,
            content=c.target_name_zh if i == 2 else f"测试内容第{i}条", created_at=now+timedelta(seconds=i)))
    db.add(TutorConversation(student_id=sid, case_id=other.id, role="tutor", message_type="hint",
                            hint_level=4, content="其他题的讲解"))
    db.commit()
    history = client.get("/api/tutor/history", params={"student_id":sid,"case_id":c.id,"limit":3}).json()
    assert [m["content"] for m in history["messages"]] == [f"测试内容第{i}条" for i in (43,44,45)]
    assert [m["hint_level"] for m in history["saved_hints"]] == [1,2,3]
    assert c.target_name_zh not in str(history) and "其他题的讲解" not in str(history)


def test_reading_feedback_targets_the_peak_and_delays_the_explanation(practice):
    client, db, sid = practice
    case = case_for(db, "CASE-05")
    check = reading_check(case)
    path = f"/api/cases/{case.id}"
    detail = client.get(path, params={"student_id": sid}).json()
    assert detail["reading_check"] == check.public()
    assert check.explanation not in str(detail)
    wrong = {"code": check.code, "choice": 1}
    res = send(practice, case.code, smiles="CCCl", reading_answer=wrong)
    feedback = res["reading_feedback"]
    assert not feedback["passed"] and check.hint == feedback["message"]
    assert check.explanation not in str(res) and res["target_smiles"] is None
    assert feedback["count_lines"] and res["errors"][0]["signal_label"] == "H-a"
    assert res["errors"][0]["review_field"] == "reading_answer"
    assert changes(res)["multiplicity"] < 0
    assert res["recommended_next_case"]["reason_mode"] == "transfer"
    assert res["recommended_next_case"]["case_id"] != case.id
    after = snapshot(practice)
    answer = {**wrong, "choice": check.answer}
    fixed = send(practice, case.code, card="opt_etbr", reading_answer=answer)
    assert fixed["assessment"]["corrected"] == ["multiplicity"]
    assert fixed["reading_feedback"]["passed"] and fixed["reading_feedback"]["message"] == check.explanation
    assert not changes(fixed) and snapshot(practice) == after
    review = client.get(path, params={"student_id": sid}).json()["review"]
    assert review["reading_solution"] == {"answer": check.answer, "explanation": check.explanation}
    replay = send(practice, case.code, smiles="CCCl", reading_answer=wrong)
    assert replay["assessment"]["kind"] == "review" and not changes(replay)
    assert replay["reading_feedback"]["message"] == check.explanation


def test_structure_and_reading_are_independently_scored_even_if_notes_conflict(practice):
    client, db, sid = practice
    case = case_for(db, "CASE-05")
    check = reading_check(case)
    wrong = send(practice, case.code, reading_answer={"code": check.code, "choice": 0},
                 signal_analyses=[{"signal_label": "H-a", "multiplicity_guess": "q"}])
    assert wrong["is_correct"] and wrong["score"] == 75
    assert not wrong["reading_feedback"]["passed"]
    assert wrong["reading_feedback"]["message"] == check.explanation
    assert wrong["assessment"]["outcomes"] == {"multiplicity": False}
    assert len(changes(wrong)) == 1 and changes(wrong)["multiplicity"] < 0
    assert snapshot(practice)["multiplicity"][1] == 1
    assert "multiplicity" in wrong["assessment"]["counted"]
    before = snapshot(practice)
    review = send(practice, "CASE-05", reading_answer={"code": check.code, "choice": check.answer})
    assert review["assessment"]["kind"] == "review"
    assert review["assessment"]["corrected"] == ["multiplicity"]
    assert not changes(review) and not review["reward"]["first_solve"]
    assert snapshot(practice) == before
    other = send(practice, "CASE-06", smiles="CCCl",
                 reading_answer={"code": "read-06-v1", "choice": 0})
    assert not other["is_correct"] and other["reading_feedback"]["passed"]
    assert changes(other)["multiplicity"] > 0 and snapshot(practice)["multiplicity"][3] == 1


def test_fixing_a_peak_after_reveal_is_feedback_only(practice):
    first = send(practice, "CASE-05", signal_analyses=[{"signal_label": "H-a", "integration_guess": 3}])
    assert first["is_correct"] and changes(first)["integration"] < 0
    before = snapshot(practice)
    for corrected in (["integration"], []):
        redo = send(practice, "CASE-05", signal_analyses=[{"signal_label": "H-a", "integration_guess": 2}])
        assert redo["assessment"]["kind"] == "review" and redo["assessment"]["corrected"] == corrected
        assert snapshot(practice) == before
    # Reading the revealed key cannot certify that a skill was independently corrected.
    again = send(practice, "CASE-06", signal_analyses=[{"signal_label": "H-b", "integration_guess": 2}])
    assert again["errors"][0]["severity"] == "recurring_gap"


@pytest.mark.parametrize("case_code, code, choice", [
    ("CASE-05", "read-05-v0", 0), ("CASE-05", "read-06-v1", 1),
    ("CASE-05", "read-05-v1", 4), ("CASE-05", "read-05-v1", -1),
    ("CASE-05", "read-05-v1", True), ("EXP-16", "read-05-v1", 2),
])
def test_invalid_or_stale_reading_answer_leaves_no_evidence(practice, case_code, code, choice):
    client, db, sid = practice
    c = case_for(db, case_code)
    before = snapshot(practice)
    r = client.post(f"/api/cases/{c.id}/submit", json={
        "student_id": sid, "submitted_smiles": c.target_smiles,
        "reading_answer": {"code": code, "choice": choice},
    })
    assert r.status_code in {409, 422} and c.target_smiles not in r.text
    assert not db.query(Attempt).filter_by(student_id=sid).count() and snapshot(practice) == before


def test_peak_errors_have_real_labels_without_numbering_unverified_lines(practice):
    for code, label, count in [("CASE-05", "H-a", True), ("EXP-16", "H-c", False)]:
        res = send(practice, code, smiles="CCCl", signal_analyses=[{
            "signal_label": label, "multiplicity_guess": "t", "integration_guess": 99,
            "shift_category": "aromatic", "coupled_to_guess": ["H-z"],
        }])
        errors = {e["error_type"]: e for e in res["errors"]}
        assert errors["multiplicity_error"]["signal_label"] == label
        assert errors["multiplicity_error"]["review_field"] == "multiplicity_guess"
        assert errors["multiplicity_error"]["count_lines"] == count
        assert errors["integration_error"]["signal_label"] == label
        assert errors["integration_error"]["review_field"] == "integration_guess"
        assert errors["structure_error"]["signal_label"] is None
        assert errors["structure_error"]["review_field"] is None
        if code == "CASE-05":
            assert errors["shift_error"]["review_field"] == "shift_category"
            assert errors["coupling_error"]["review_field"] == "coupled_to_guess"
        else:
            assert not {"shift_error", "coupling_error"}.intersection(errors)
        assert not errors["integration_error"]["count_lines"]


def test_walkthrough_error_does_not_increase_the_next_real_penalty(practice):
    client, db, sid = practice
    case = case_for(db, "CASE-05")
    assert client.post("/api/tutor/hint", json={"student_id": sid, "case_id": case.id, "hint_level": 4}).is_success
    send(practice, case.code, reading_answer={"code": "read-05-v1", "choice": 1})
    res = send(practice, "CASE-06", reading_answer={"code": "read-06-v1", "choice": 1})
    assert changes(res)["multiplicity"] == -0.08
    assert res["errors"][0]["severity"] == "slip"


def test_retries_never_claim_that_a_different_observation_fixed_the_error(practice):
    send(practice, "CASE-05", smiles="CCCl", signal_analyses=[{"signal_label": "H-a", "multiplicity_guess": "t"}])
    other = send(practice, "CASE-05", smiles="CCCl", signal_analyses=[{"signal_label": "H-b", "multiplicity_guess": "t"}])
    assert not other["assessment"]["corrected"]
    fixed = send(practice, "CASE-05", signal_analyses=[{"signal_label": "H-a", "multiplicity_guess": "q"}])
    assert fixed["assessment"]["corrected"] == ["multiplicity"]
    send(practice, "CASE-07", smiles="C", reading_answer={"code": "read-07-v1", "choice": 0})
    note = send(practice, "CASE-07", signal_analyses=[{"signal_label": "H-a", "shift_category": "alpha_oxygen"}])
    assert not note["assessment"]["corrected"]


def test_pre_evidence_wrong_attempt_reserves_original_tags_but_explicit_empty_does_not(practice):
    _, db, sid = practice
    for code, old, should_count in [("CASE-05", {"error_count": 1}, False), ("CASE-06", {"assessed_kps": []}, True)]:
        case = case_for(db, code)
        db.add(Attempt(student_id=sid, case_id=case.id, diagnosis_summary=old, is_correct=False))
        db.commit()
        check = reading_check(case)
        fixed = send(practice, code, reading_answer={"code": check.code, "choice": check.answer})
        assert ("multiplicity" in changes(fixed)) == should_count


def test_legacy_error_outside_topic_tags_cannot_be_credited_twice(practice):
    _, db, sid = practice
    case = case_for(db, "CASE-05")
    assert "integration" not in case.knowledge_point_codes
    old = Attempt(student_id=sid, case_id=case.id, is_correct=False, diagnosis_summary={"error_count": 1})
    db.add(old)
    db.flush()
    db.add(ErrorRecord(student_id=sid, case_id=case.id, attempt_id=old.id,
                       knowledge_point_code="integration", error_type="integration_error", detail="H-a"))
    db.commit()
    before = snapshot(practice)
    fixed = send(practice, case.code, signal_analyses=[{"signal_label": "H-a", "integration_guess": 2}])
    assert fixed["assessment"]["outcomes"]["integration"] is True
    assert "integration" not in changes(fixed)
    assert snapshot(practice)["integration"] == before["integration"]


@pytest.mark.parametrize("code,label,guess", [
    ("ADV-035", "H-a", "exchangeable_amide"), ("ADV-001", "H-e", "alpha_nitrogen"),
])
def test_ppm_alone_cannot_confirm_an_environment_or_add_an_absent_element(practice, code, label, guess):
    result = send(practice, code, smiles="C", signal_analyses=[{"signal_label": label, "shift_category": guess}])
    assert not changes(result) and not result["score"]
    assert "判断合理" not in str(result["correct_judgments"])
    assert "分子式" in str(result["observation_notes"]) and "暂不计分" in str(result["observation_notes"])
    same_region = send(practice, code, signal_analyses=[{"signal_label": label, "shift_category": "aromatic"}])
    assert "chemical_shift" not in changes(same_region)


def test_wrong_drawn_isomer_uses_the_same_skill_in_diagnosis_and_mastery(practice):
    case = case_for(practice[1], "ADV-001")
    wrong = next(o for o in case.candidate_options if o["smiles"] != case.target_smiles)
    result = send(practice, case.code, smiles=wrong["smiles"])
    assert not result["is_correct"]
    assert set(changes(result)) == {result["errors"][0]["knowledge_point_code"]} == {"full_structure_elucidation"}


def test_practice_title_survives_navigation_and_does_not_preempt_the_answer(practice):
    client, db, sid = practice
    case = case_for(db, "CASE-06")
    detail = client.get(f"/api/cases/{case.id}", params={"student_id": sid}).json()
    listed = client.get("/api/cases", params={"student_id": sid}).json()["cases"]
    summary = next(c for c in listed if c["id"] == case.id)
    path = client.get(f"/api/students/{sid}/learning-path").json()["items"]
    related = [c["title"] for row in path for c in row["related_cases"] if c["id"] == case.id]
    assert {summary["title"], *related} == {detail["title"]}
    assert detail["subtitle"] == summary["subtitle"]
    hints = [
        client.post("/api/tutor/hint", json={"student_id": sid, "case_id": case.id, "hint_level": level})
        .json()["content"] for level in (1, 2, 3)
    ]
    assert "H-b" in hints[0] and "n+1" in hints[1] and "4.28" in hints[2]
    public = str([detail["title"], detail["subtitle"], detail["known_clues"], hints])
    assert not any(word in public for word in ["七重峰", "sept", "异丙基", "2-溴丙烷", "6.7 Hz"])
    result = send(practice, "CASE-06", reading_answer={"code": "read-06-v1", "choice": 2})
    assert result["is_correct"] and "H-b" in result["ai_feedback"]
    assert "multiplicity" not in result["ai_feedback"]
    revealed = client.get(f"/api/cases/{case.id}", params={"student_id": sid}).json()
    assert revealed["title"] == case.title and revealed["review"]["reading_solution"]["answer"] == 0
