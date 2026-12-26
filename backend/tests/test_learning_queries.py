"""Read paths should not load entire spectra or private attempt payloads in loops."""
from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session

from app.database import Base
from app.models import Attempt, Case, Classroom, ClassroomMember, ErrorRecord, KnowledgePoint, Spectrum, Student
from app.routers import classes, students
from app.services import gamification
from app.services.access import hash_secret, new_teacher_key
from app.services.adaptive_engine import recommend_next_case


@pytest.fixture
def learning_db(monkeypatch):
    now = datetime(2026, 12, 1, 8, tzinfo=timezone.utc)
    local_day = gamification.local_day
    monkeypatch.setattr(gamification, "local_day", lambda ts: local_day(ts or now))
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    with Session(engine, autoflush=False) as db:
        key = new_teacher_key()
        room = Classroom(name="Class", join_code="SAMPLE", teacher_key_hash=hash_secret(key))
        db.add(room)
        db.add(KnowledgePoint(code="nmr", name_zh="氢谱", name_en="NMR", level=1, order_index=1, description="test"))
        # The first row is retired, the second diagnostic and the third missing a spectrum.
        # All three must be excluded from the daily rotation, even if solved in the past.
        cases = [
            Case(code="ADV-519" if i == 0 else f"Q-{i:02}", title="Example · DOI: 10.1000/example",
                 subtitle="DOI: 10.1000/example", difficulty=1 + i % 5, is_diagnostic=i == 1,
                 formula="CH4", degree_of_unsaturation=0, target_name_zh="甲烷", knowledge_point_codes=["nmr"],
                 target_name_en="methane", target_smiles="C",
                 spectrum=None if i == 2 else Spectrum(
                     data_source_type="experimental_nmrexp", data_source_note="DOI: 10.1000/example"))
            for i in range(40)
        ]
        db.add_all(cases)
        db.flush()
        for i in range(16):
            student = Student(username=f"student{i}", display_name=f"S{i}")
            db.add(student)
            db.flush()
            db.add(ClassroomMember(classroom_id=room.id, student_id=student.id))
            for n in range(25 if i == 0 else 1):
                attempt = Attempt(student_id=student.id, case_id=cases[n].id, is_correct=n % 3 != 1,
                                  created_at=now - timedelta(days=n), reasoning_text="private")
                db.add(attempt)
                db.flush()
                if not attempt.is_correct:
                    db.add(ErrorRecord(student_id=student.id, case_id=attempt.case_id, attempt_id=attempt.id,
                                       knowledge_point_code="nmr", error_type="shift_error",
                                       severity="recurring_gap", detail="error", created_at=attempt.created_at))
        db.commit()
        yield db, key
    engine.dispose()


def _read(db, fn, *args):
    db.expunge_all()  # one cold session per endpoint
    selects = []

    def count(conn, cursor, statement, parameters, context, executemany):
        if statement.startswith("SELECT"):
            selects.append(statement)

    event.listen(db.get_bind(), "before_cursor_execute", count)
    try:
        data = fn(*args)
    finally:
        event.remove(db.get_bind(), "before_cursor_execute", count)
    assert not any("attempts.reasoning_text" in s or "attempts.signal_analyses" in s for s in selects)
    return data, len(selects)


def test_daily_rotation_and_history_are_bounded(learning_db):
    db, _ = learning_db
    game, count = _read(db, students.get_game_summary, 1, db, None)
    assert count <= 9
    assert game["streak_days"] == 25
    assert game["daily_challenge"]["case_code"] not in {"ADV-519", "Q-01", "Q-02"}
    assert "10.1000" not in game["daily_challenge"]["title"]
    achievements = {item["code"]: item["progress"] for item in game["achievements"]}
    assert achievements["solved_50"] == 17 and achievements["experimental_5"] == 5

    dash, count = _read(db, students.get_dashboard, 1, db, None)
    assert count <= 20
    # The withdrawn solve still counts toward lifetime achievements and history.
    assert dash["stats"]["solved_cases"] == 16 and dash["stats"]["total_attempts"] == 25
    assert len(dash["recent_attempts"]) == 6
    assert dash["recent_attempts"][0]["case_code"] == "ADV-519"
    assert dash["game"] == game
    assert "10.1000" not in str(dash["recent_attempts"])

    # Selected date still follows the original SHA-based rotation, ordered by case code.
    assert gamification.daily_case(db, datetime(2026, 12, 1).date()).code == "Q-05"


def test_history_limits_and_class_totals(learning_db):
    db, key = learning_db
    profile, count = _read(db, students.get_profile_analytics, 1, db, None)
    assert count <= 9
    assert len(profile["attempt_history"]) == 20
    assert len(profile["recurring_gaps"]) == 8
    assert profile["total_errors"] == 8
    assert "10.1000" not in str(profile["attempt_history"])
    notebook, count = _read(db, students.get_error_notebook, 1, db, None)
    assert count <= 5
    assert notebook["total_errors"] == notebook["groups"][0]["recurring_count"] == 8
    assert "10.1000" not in str(notebook)
    overview, count = _read(db, classes.class_overview, 1, db, key)
    assert count <= 9
    assert overview["summary"]["students"] == 16 and overview["summary"]["attempts"] == 40
    assert len(overview["hard_cases"]) == 8 and len(overview["students"]) == 16
    assert overview["knowledge_points"][0]["errors"] == overview["knowledge_points"][0]["recurring_errors"] == 8
    assert "private" not in str(overview) and "10.1000" not in str(overview)


def test_recommendation_and_path_avoid_full_attempts(learning_db):
    db, _ = learning_db
    recommendation, count = _read(db, recommend_next_case, db, 1)
    assert count <= 6
    assert recommendation["case_code"] != "ADV-519"
    assert "10.1000" not in str(recommendation)
    path, count = _read(db, students.get_learning_path, 1, db, None)
    assert count <= 6
    related = path["items"][0]["related_cases"]
    assert len(related) == 39 and sum(c["solved"] for c in related) == 16
    assert "10.1000" not in str(related) and "ADV-519" not in str(related)


def test_withdrawn_mistakes_remain_in_history_but_are_not_practice_links(learning_db):
    db, key = learning_db
    # Simulate a withdrawal after the class has already submitted this case.
    db.query(Case).filter_by(code="Q-01").one().code = "ADV-253"
    db.commit()
    for endpoint, field, budget in [
        (students.get_dashboard, "recent_attempts", 20),
        (students.get_profile_analytics, "attempt_history", 9),
        (students.get_error_notebook, "groups", 5),
    ]:
        result, count = _read(db, endpoint, 1, db, None)
        assert count <= budget
        rows = result[field][0]["items"] if field == "groups" else result[field]
        by_code = {row["case_code"]: row for row in rows}
        assert by_code["ADV-253"]["retired"] is True
        assert by_code["Q-04"]["retired"] is False
        assert "10.1000" not in str(rows)
    overview, count = _read(db, classes.class_overview, 1, db, key)
    assert count <= 9 and overview["summary"]["attempts"] == 40
    assert len(overview["hard_cases"]) == 7
    assert "ADV-253" not in str(overview["hard_cases"])


def test_empty_rotation_preserves_historical_achievements(learning_db):
    db, _ = learning_db
    db.query(Spectrum).delete()
    db.commit()
    game, count = _read(db, students.get_game_summary, 1, db, None)
    assert count <= 9 and game["daily_challenge"] is None
    progress = {item["code"]: item["progress"] for item in game["achievements"]}
    assert progress["daily"] == 0 and progress["solved_50"] == 17
