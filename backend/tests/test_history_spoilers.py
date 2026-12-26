"""Spoiler protection also applies when older conversations are read after an upgrade."""
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import event

from app.database import SessionLocal, engine
from app.main import app
from app.models import Attempt, Case, TutorConversation
from app.services.spoiler_guard import guard_reply


@pytest.mark.parametrize("text", [
    "请考虑 (O=C(C)OCC) 的结构",
    "结构为 SMILES:O=C(C)OCC",
    "候选结构 (SMILES: O=C(C)OCC)",
    "请考虑 **SMILES**=(O=C(C)OCC)。",
    "可以试试乙酸**乙酯**。",
    "可以试试乙酸`乙酯`。",
    "参考 10.**1039**/d3qo00599b。",
    "H-a <-> H-b",
    "H-a 的偶合伙伴是 H-b",
    "H-a is coupled to H-b.",
    "H-a and H-b are coupled.",
])
def test_rich_text_and_wrapped_alternative_smiles_are_checked(text):
    case = SimpleNamespace(target_smiles="CCOC(=O)C", target_name_zh="乙酸乙酯", target_name_en="ethyl acetate")
    assert guard_reply(text, case, "先看积分", "model") == ("先看积分", "model+spoiler_guard")
    clean = "观察 **乙基** 的 `-OCH2-`，对比 (CCO) 和 SMILES:COC。"
    assert guard_reply(clean, case, "先看积分", "model") == (clean, "model")


@pytest.mark.parametrize(("target", "mapped_or_directional"), [
    ("N=C(N)c1ccncc1", "[H]/N=C(/N)c1ccncc1"),
    ("Cc1ccc(Br)c(COC(=N)C(Cl)(Cl)Cl)c1", r"Cc1ccc(Br)c(CO/C(=N\[H])C(Cl)(Cl)Cl)c1"),
    ("C/C=C/Cc1cccc(Br)c1", "Brc1cccc(C/C=C/[CH3:1])c1"),
    ("CCOC(=O)C", "CC(=O)OC[CH3:8]"),
])
def test_guard_checks_the_same_connectivity_as_the_structure_grader(target, mapped_or_directional):
    case = SimpleNamespace(target_smiles=target, target_name_zh="", target_name_en="")
    assert guard_reply(f"结构为 {mapped_or_directional}。", case, "先看积分", "model") == (
        "先看积分", "model+spoiler_guard",
    )


def test_guard_keeps_observations_and_general_coupling_guidance():
    case = SimpleNamespace(target_smiles="CCOC(=O)C", target_name_zh="乙酸乙酯", target_name_en="ethyl acetate")
    for text in ("先比较 H-a 和 H-b 的偶合常数。", "H-a 1H，H-b 2H。相近的 J 值不能单独证明偶合。"):
        assert guard_reply(text, case, "先看积分", "model") == (text, "model")


def test_history_reguards_tutor_text_per_case_without_overwriting_old_records():
    with TestClient(app) as client, SessionLocal() as db:
        sid = client.post("/api/students", json={"display_name": "旧版导师历史"}).json()["id"]
        cases = {c.code: c for c in db.query(Case).filter(Case.code.in_(["CASE-07", "CASE-10", "CASE-15"]))}
        locked, walkthrough, solved = (cases[code] for code in ("CASE-07", "CASE-10", "CASE-15"))
        db.add(Attempt(student_id=sid, case_id=solved.id, is_correct=True))
        original, hidden = {}, set()

        def add(case, text, kind="chat", level=None, role="tutor", protect=False):
            record = TutorConversation(student_id=sid, case_id=case.id if case else None, role=role,
                                       message_type=kind, hint_level=level, content=text, model_used="legacy")
            db.add(record)
            db.flush()
            original[record.id] = text
            if protect:
                hidden.add(record.id)

        for case in (locked, walkthrough, solved):
            for level in (1, 2, 3):
                add(case, case.target_name_zh, "hint", level, protect=True)
        add(locked, "SMILES:O=C(C)OCC", protect=True)
        add(locked, "H-a ↔ H-b", "diagnosis", protect=True)
        add(locked, "H-a 与 H-b 相互偶合。", "hint", 3, protect=True)
        add(locked, "10.1039/d3qo00599b", protect=True)
        add(locked, "乙酸乙酯", role="student")
        add(locked, "核对积分")
        add(None, "乙酸乙酯是一个例子")
        add(walkthrough, walkthrough.target_name_zh, "hint", 4)
        add(walkthrough, walkthrough.target_name_zh)
        add(solved, solved.target_name_zh, "diagnosis")
        db.commit()
        path = f"/api/tutor/history?student_id={sid}"
        statements = []

        def record_sql(conn, cursor, statement, params, context, many):
            statements.append(statement)

        event.listen(engine, "before_cursor_execute", record_sql)
        try:
            response = client.get(path)
        finally:
            event.remove(engine, "before_cursor_execute", record_sql)
        assert response.status_code == 200
        assert len(statements) <= 4, statements
        messages = {m["id"]: m for m in response.json()["messages"]}
        assert messages.keys() == original.keys()
        for mid, text in original.items():
            if mid in hidden:
                assert text not in messages[mid]["content"]
                assert messages[mid]["model_used"].endswith("+spoiler_guard")
            else:
                assert messages[mid]["content"] == text and messages[mid]["model_used"] == "legacy"

        specific = client.get(f"{path}&case_id={locked.id}").json()["messages"]
        assert len(specific) == 9 and all(m == messages[m["id"]] for m in specific)
        stored = db.query(TutorConversation).filter_by(student_id=sid).all()
        assert {m.id: m.content for m in stored} == original
        assert all(m.model_used == "legacy" for m in stored)
