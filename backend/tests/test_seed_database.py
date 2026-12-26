"""Startup sync must stay bounded and preserve student history across withdrawals."""
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session

from app import seed_data
from app.database import Base
from app.models import Attempt, Case, Student
from app.routers import students


def test_seed_repairs_legacy_stereochemistry_topics_without_replacing_case():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    with Session(engine, autoflush=False) as db:
        seed_data.seed_database(db)
        case = db.query(Case).filter_by(code="ADV-011").one()
        case_id = case.id
        case.knowledge_point_codes = ["stereochemistry_diastereotopic", "integrated_analysis"]
        db.commit()
        seed_data.seed_database(db)
        repaired = db.get(Case, case_id)
        assert repaired.code == "ADV-011"
        assert "stereochemical_nmr" in repaired.knowledge_point_codes
        assert "stereochemistry_diastereotopic" not in repaired.knowledge_point_codes


def test_seed_groups_interleaved_changes_by_model_and_columns():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    with Session(engine, autoflush=False) as db:
        seed_data.seed_database(db)
        cases = [c for c in db.query(Case).order_by(Case.id) if c.frequency_mhz is None][:8]
        assert len(cases) == 8
        expected = []
        for index, case in enumerate(cases):
            spectrum = case.spectrum
            signal = spectrum.signals[0]
            expected.append((case.title, spectrum.data_source_note, signal.j_values_hz, signal.explanation))
            # Interleave two field sets per model in primary-key order.
            if index % 2:
                case.title = spectrum.data_source_note = signal.explanation = "outdated"
            else:
                case.frequency_mhz = spectrum.frequency_mhz = 400
                signal.j_values_hz = [999]
        db.commit()

        batch_sizes = []

        @event.listens_for(engine, "before_cursor_execute")
        def record_updates(conn, cursor, statement, parameters, context, executemany):
            if statement.startswith("UPDATE"):
                batch_sizes.append(len(parameters) if executemany else 1)

        seed_data.seed_database(db)
        assert batch_sizes == [4] * 6
        for case, original in zip(cases, expected):
            spectrum = case.spectrum
            signal = spectrum.signals[0]
            assert case.frequency_mhz is spectrum.frequency_mhz is None
            assert (case.title, spectrum.data_source_note, signal.j_values_hz, signal.explanation) == original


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

        monkeypatch.setattr(students, "RETIRED_CODES", seed_data.RETIRED_CODES)
        dashboard = students.get_dashboard(student.id, db, None)
        assert dashboard["stats"]["total_attempts"] == 1
        assert dashboard["stats"]["solved_cases"] == 0
        assert dashboard["recent_attempts"][0]["case_code"] == "NMR-131"
