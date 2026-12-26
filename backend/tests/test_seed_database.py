"""Startup sync must stay bounded and preserve student history across withdrawals."""
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session

from app import seed_data
from app.database import Base
from app.models import Attempt, Case, Student


def test_seed_batches_relationship_reads_and_preserves_history(monkeypatch):
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    with Session(engine, autoflush=False) as db:
        seed_data.seed_database(db)
        assert not db.query(Case).filter(Case.code.in_(seed_data.RETIRED_CODES)).count()
        case = db.query(Case).filter_by(code="NMR-131").one()
        student = db.query(Student).filter_by(username="demo_student").one()
        student.xp = 4321
        db.add(Attempt(student=student, case=case, is_correct=True))
        case_id = case.id
        db.commit()
        monkeypatch.setattr(seed_data, "RETIRED_CODES", seed_data.RETIRED_CODES | {"NMR-131"})

        statements = []

        @event.listens_for(engine, "before_cursor_execute")
        def record_sql(conn, cursor, statement, parameters, context, executemany):
            statements.append(statement.split()[0])

        seed_data.seed_database(db)
        # Allow room for select-in batches, but no per-case lazy loads or writes.
        assert statements.count("SELECT") < 30
        assert not {"INSERT", "UPDATE", "DELETE"}.intersection(statements)
        attempt = db.query(Attempt).filter_by(case_id=case_id).one()
        assert attempt.case.code == "NMR-131"
        assert attempt.student.xp == 4321
