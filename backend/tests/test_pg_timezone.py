"""A read-only first request must not undo the connection's UTC setting."""
from datetime import datetime, timezone

import pytest
from sqlalchemy import create_engine, event, text

from app import database


@pytest.mark.skipif(database.IS_SQLITE, reason="PostgreSQL session time zone")
def test_new_connections_use_utc_after_first_rollback_or_commit():
    # Start in a non-UTC zone even on UTC CI hosts. Use a private pool so no
    # existing application connection is disturbed.
    engine = create_engine(database.engine.url, connect_args={"options": "-c timezone=Asia/Singapore"})
    event.listen(engine, "connect", database._set_pg_utc)
    instant = datetime(2026, 12, 26, 13, 0, tzinfo=timezone.utc)
    try:
        with engine.connect() as reader, engine.connect() as writer:
            reader.execute(text("SELECT 1"))
            reader.rollback()
            writer.execute(text("SELECT 1"))
            writer.commit()
            # The app binds aware UTC datetimes into timestamp-without-zone columns.
            values = [
                conn.execute(
                    text("SELECT current_setting('TimeZone'), CAST(:instant AS timestamp)"),
                    {"instant": instant},
                ).one()
                for conn in (reader, writer)
            ]
            assert values == [("UTC", instant.replace(tzinfo=None))] * 2
    finally:
        engine.dispose()
