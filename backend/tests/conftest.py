"""Test-client helper for protected profiles (2026-12-17).

Profiles created through ``POST /api/students`` are protected by an access token.  The
older end-to-end tests create several students and then call the API by id without a
token; rather than thread tokens through every helper, the test client remembers each
token from the create response and sends it with later requests for that student
(found from the URL path, the ``student_id`` query parameter or the JSON body).

A request that sets ``X-Student-Token`` itself (even to an empty string) is sent as is:
tests/test_accounts.py relies on that to check that missing or wrong tokens are refused.
"""
from __future__ import annotations

import os
import re
import tempfile
from pathlib import Path

from fastapi.testclient import TestClient

# A filename-selected test may import app.database before other test modules
# have created their fixtures. Never inherit a developer's production URL.
if os.environ.get("TEST_DATABASE_URL"):
    os.environ["DATABASE_URL"] = os.environ["TEST_DATABASE_URL"]
else:
    _db_path = Path(tempfile.mkdtemp(prefix="chemreverse_suite_")) / "suite.db"
    os.environ["DATABASE_URL"] = f"sqlite:///{_db_path.as_posix()}"

# dotenv must not pick up paid provider keys when the app is first imported.
os.environ["GEMINI_API_KEY"] = ""
os.environ["OPENAI_API_KEY"] = ""

_TOKENS: dict[int, str] = {}
_PATH_ID = re.compile(r"/api/students/(\d+)(?:/|$)")
_original_request = TestClient.request


def _student_id(url: str, params, json) -> int | None:
    m = _PATH_ID.search(str(url))
    if m:
        return int(m.group(1))
    for src in (params, json):
        if isinstance(src, dict) and src.get("student_id") is not None:
            try:
                return int(src["student_id"])
            except (TypeError, ValueError):
                return None
    m = re.search(r"[?&]student_id=(\d+)", str(url))
    return int(m.group(1)) if m else None


def _request(self, method, url, *args, **kwargs):
    headers = dict(kwargs.get("headers") or {})
    if not any(k.lower() == "x-student-token" for k in headers):
        sid = _student_id(url, kwargs.get("params"), kwargs.get("json"))
        if sid is not None and sid in _TOKENS:
            headers["X-Student-Token"] = _TOKENS[sid]
            kwargs["headers"] = headers
    resp = _original_request(self, method, url, *args, **kwargs)
    if method.upper() == "POST" and str(url).rstrip("/").endswith("/api/students") and resp.status_code == 200:
        body = resp.json()
        if body.get("access_token"):
            _TOKENS[int(body["id"])] = body["access_token"]
    return resp


TestClient.request = _request


import pytest  # noqa: E402


@pytest.fixture(autouse=True)
def _fresh_rate_limits():
    """Each test starts with no failed attempts on record (app.services.ratelimit)."""
    from app.services import ratelimit

    ratelimit.reset()
    yield
    ratelimit.reset()
