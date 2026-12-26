"""List cost must not depend on how many spectra or previous attempts are stored."""
import json

from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session

from app.database import Base
from app.models import Attempt, Case, Student
from app.retired_cases import RETIRED_CODES
from app.routers.cases import list_cases
from app.seed_data import seed_database
from app.services.provenance import public_case_texts


def test_case_list_cost_and_public_fields():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    statements = []
    with Session(engine, autoflush=False) as db:
        seed_database(db)
        sid = db.query(Student.id).filter_by(username="demo_student").scalar()
        first = db.query(Case).filter_by(code="ADV-178").one()
        second = db.query(Case).filter_by(code="ADV-719").one()
        for case, correct in [(first, False), (first, True), (second, False)]:
            db.add(Attempt(student_id=sid, case=case, is_correct=correct))
        expected = {c.code: public_case_texts(c, revealed=c is first) for c in (first, second)}
        db.commit()
        db.expunge_all()

        @event.listens_for(engine, "before_cursor_execute")
        def record(conn, cursor, statement, params, context, many):
            if statement.lstrip().upper().startswith("SELECT"):
                statements.append(statement)

        cases = list_cases(sid, db, None)["cases"]
        assert len(cases) > 1000
        assert not RETIRED_CODES.intersection(c["code"] for c in cases)
        assert cases == sorted(cases, key=lambda c: (c["difficulty"], c["id"]))
        for code, count, solved in [("ADV-178", 2, True), ("ADV-719", 1, False)]:
            row, = [c for c in cases if c["code"] == code]
            assert row["attempts_count"] == count and row["solved"] is solved
            assert row["data_source_type"] == "experimental_nmrexp"
            for field in ("title", "subtitle"):
                assert row[field] == expected[code][field]
            if not solved:
                assert "10.1039/" not in json.dumps(row)
        print(f"{len(cases)} cases: {len(statements)} SELECTs")
        assert len(statements) <= 4
        assert not any("candidate_options" in sql or "reasoning_text" in sql for sql in statements)
