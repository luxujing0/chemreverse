"""Game layer (services/gamification.py): XP once per case, streak, daily challenge, achievements."""
import os
import tempfile
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

if os.environ.get("TEST_DATABASE_URL"):
    os.environ["DATABASE_URL"] = os.environ["TEST_DATABASE_URL"]
elif "DATABASE_URL" not in os.environ:
    _tmp_dir = tempfile.mkdtemp(prefix="chemreverse_test_game_")
    os.environ["DATABASE_URL"] = f"sqlite:///{(Path(_tmp_dir) / 'test.db').as_posix()}"
os.environ["GEMINI_API_KEY"] = ""

from fastapi.testclient import TestClient  # noqa: E402

from app.database import SessionLocal  # noqa: E402
from app.main import app  # noqa: E402
from app.models import Attempt, Case  # noqa: E402
from app.retired_cases import RETIRED_CODES  # noqa: E402
from app.services import gamification as g  # noqa: E402


def _student(client, name):
    r = client.post("/api/students", json={"display_name": name})
    assert r.status_code == 200
    return r.json()["id"]


def _submit(client, sid, case_id, smiles):
    r = client.post(
        f"/api/cases/{case_id}/submit",
        json={"student_id": sid, "submitted_smiles": smiles, "signal_analyses": [], "selected_fragments": [],
              "reasoning_text": "", "duration_seconds": 20, "events": []},
    )
    assert r.status_code == 200, r.text
    return r.json()


def test_rank_thresholds():
    assert g.rank_info(0)["title"] == "氢原子学徒"
    assert g.rank_info(199)["tier"] == 1 and g.rank_info(200)["tier"] == 2
    r = g.rank_info(400)
    assert r["next_xp"] == 600 and r["progress"] == 0.5
    top = g.rank_info(99999)
    assert top["title"] == "氢语大师" and top["next_xp"] is None and top["progress"] == 1.0


def test_streak_counts_consecutive_local_days():
    today = date(2026, 12, 17)
    d = lambda n: today - timedelta(days=n)  # noqa: E731
    assert g.current_streak(set(), today) == 0
    assert g.current_streak({d(0), d(1), d(2), d(4)}, today) == 3
    assert g.current_streak({d(1), d(2)}, today) == 2  # not played yet today: streak still alive
    assert g.current_streak({d(2), d(3)}, today) == 0
    # 23:30 Beijing time on the 16th is 15:30 UTC: belongs to the 16th, not the 17th.
    assert g.local_day(datetime(2026, 12, 16, 15, 30)) == date(2026, 12, 16)
    assert g.local_day(datetime(2026, 12, 16, 16, 30, tzinfo=timezone.utc)) == date(2026, 12, 17)


def test_daily_case_is_stable_and_active():
    with TestClient(app):
        db = SessionLocal()
        try:
            seen = set()
            for n in range(30):
                day = date(2026, 12, 1) + timedelta(days=n)
                c = g.daily_case(db, day)
                assert c is g.daily_case(db, day) or c.id == g.daily_case(db, day).id
                assert c.code not in RETIRED_CODES and not c.is_diagnostic and c.spectrum is not None
                seen.add(c.id)
            assert len(seen) > 10  # rotates
        finally:
            db.close()


def test_xp_is_paid_once_per_case_and_achievements_unlock():
    with TestClient(app) as client:
        sid = _student(client, "game")
        db = SessionLocal()
        try:
            daily = g.daily_case(db, g.local_day(None))
            case = db.query(Case).filter(Case.code == "CASE-01").one()
            if daily.id == case.id:  # keep the expected numbers free of the daily bonus
                case = db.query(Case).filter(Case.code == "CASE-02").one()
            case_id, target = case.id, case.target_smiles
        finally:
            db.close()

        wrong = _submit(client, sid, case_id, "CCCCCCCCCC")
        assert not wrong["is_correct"] and wrong["reward"]["xp_gained"] == g.XP_WRONG
        _submit(client, sid, case_id, "CCCCCCCCCC")
        first = _submit(client, sid, case_id, target)
        assert first["is_correct"]
        rw = first["reward"]
        assert rw["first_solve"] and rw["xp_gained"] == g.XP_FIRST_SOLVE + g.XP_NO_HINT_BONUS
        assert rw["streak_days"] == 1
        got = {a["code"] for a in rw["new_achievements"]}
        assert {"first_solve", "no_hint", "sketcher", "persistent"} <= got
        again = _submit(client, sid, case_id, target)
        assert again["reward"]["xp_gained"] == g.XP_REPEAT_SOLVE and not again["reward"]["new_achievements"]

        game = client.get(f"/api/students/{sid}/game").json()
        assert game["rank"]["xp"] == 2 * g.XP_WRONG + g.XP_FIRST_SOLVE + g.XP_NO_HINT_BONUS + g.XP_REPEAT_SOLVE
        assert game["streak_days"] == 1
        assert game["daily_challenge"]["case_code"] not in RETIRED_CODES
        dash = client.get(f"/api/students/{sid}/dashboard").json()
        assert dash["student"]["streak_days"] == 1 and dash["game"]["rank"]["title"]


def test_walkthrough_and_repeat_cannot_unlock_independent_achievements():
    with TestClient(app) as client:
        sid = _student(client, "walkthrough")
        with SessionLocal() as db:
            case = db.query(Case).filter(Case.code == "CASE-01").one()
            case_id, target = case.id, case.target_smiles
        hint = client.post("/api/tutor/hint", json={"student_id": sid, "case_id": case_id, "hint_level": 4})
        assert hint.status_code == 200, hint.text
        first = _submit(client, sid, case_id, target)["reward"]
        assert first["first_solve"] and first["no_hint_bonus"] == 0
        assert not {"no_hint", "sketcher"} & {a["code"] for a in first["new_achievements"]}
        repeat = _submit(client, sid, case_id, target)["reward"]
        assert repeat["xp_gained"] == g.XP_REPEAT_SOLVE
        with SessionLocal() as db:
            assert not {"no_hint", "sketcher"} & g.unlocked_codes(db, sid)


def test_first_solve_method_is_per_case_and_lower_hints_still_allow_drawing():
    with TestClient(app) as client, SessionLocal() as db:
        sid = _student(client, "methods")
        now = datetime.now(timezone.utc).replace(tzinfo=None)

        def solve(code, level, option=None):
            case = db.query(Case).filter(Case.code == code).one()
            db.add(Attempt(student_id=sid, case_id=case.id, is_correct=True, created_at=now,
                           submitted_option_id=option, submitted_smiles=case.target_smiles,
                           hints_used=int(level > 0), max_hint_level=level))
            db.flush()
            return g.unlocked_codes(db, sid) & {"no_hint", "sketcher"}

        assert solve("CASE-04", 4) == set()
        assert solve("CASE-04", 0) == set()
        assert solve("CASE-01", 1, "card") == set()
        assert solve("CASE-01", 0) == set()  # same timestamp, later attempt ID
        assert solve("CASE-02", 3) == {"sketcher"}
        assert solve("CASE-03", 0, "card") == {"sketcher", "no_hint"}


def test_daily_challenge_pays_bonus_and_hides_source_ids():
    with TestClient(app) as client:
        sid = _student(client, "daily")
        db = SessionLocal()
        try:
            daily = g.daily_case(db, g.local_day(None))
            case_id, target = daily.id, daily.target_smiles
        finally:
            db.close()
        info = client.get(f"/api/students/{sid}/game").json()["daily_challenge"]
        assert info["case_id"] == case_id and not info["solved_today"]
        assert "fairnmr" not in info["title"].lower() and "10." not in info["title"]
        rw = _submit(client, sid, case_id, target)["reward"]
        assert rw["daily_bonus"] == g.XP_DAILY_BONUS
        assert "daily" in {a["code"] for a in rw["new_achievements"]}
        assert client.get(f"/api/students/{sid}/game").json()["daily_challenge"]["solved_today"]


def test_streak_from_history():
    with TestClient(app) as client:
        sid = _student(client, "streak")
        db = SessionLocal()
        try:
            case = db.query(Case).filter(Case.code == "CASE-01").one()
            now = datetime.now(timezone.utc).replace(tzinfo=None)
            for n in (1, 2, 3):
                db.add(Attempt(student_id=sid, case_id=case.id, is_correct=False, created_at=now - timedelta(days=n)))
            db.commit()
        finally:
            db.close()
        game = client.get(f"/api/students/{sid}/game").json()
        assert game["streak_days"] == 3
        ach = {a["code"]: a for a in game["achievements"]}
        assert ach["streak_3"]["unlocked"] and ach["streak_7"]["progress"] == 3
