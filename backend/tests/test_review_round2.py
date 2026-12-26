"""
Regression tests for the second 2026-12-14 review round:
- deterministic spoiler guard on AI tutor output (hard rule 3)
- pre-solve texts (titles, hints 1–3, source notes) do not name the answer
- answer reveal is decided from server records, never from a client-claimed hint level
- candidate options are not always in the same slot
- "recurring gap" only looks at recent attempts
- LLM call budget, request size bounds, Postgres URL handling
- Level 1–2 foundation cases pass the RDKit integrity checks
"""
import json
import os
import re
import tempfile
from collections import Counter
from pathlib import Path

if os.environ.get("TEST_DATABASE_URL"):
    os.environ["DATABASE_URL"] = os.environ["TEST_DATABASE_URL"]
elif "DATABASE_URL" not in os.environ:
    _tmp_dir = tempfile.mkdtemp(prefix="chemreverse_test_round2_")
    os.environ["DATABASE_URL"] = f"sqlite:///{(Path(_tmp_dir) / 'test.db').as_posix()}"
os.environ["GEMINI_API_KEY"] = ""

from fastapi.testclient import TestClient  # noqa: E402

from app.chemistry.validator import canonicalize_smiles, get_molecular_formula  # noqa: E402
from app.database import _normalize_database_url as normalize_database_url  # noqa: E402
from app.main import app  # noqa: E402
from app.seed_data import CASES_SEED  # noqa: E402
from app.seed_foundation_cases import FOUNDATION_CASES  # noqa: E402
from app.services import tutor_service  # noqa: E402
from app.services.llm_client import CallBudget, LLMClient  # noqa: E402
from app.services.spoiler_guard import find_spoilers  # noqa: E402

SNAPSHOT = Path(__file__).resolve().parents[1] / "app" / "data" / "nmrexp_imported.json"
EXPERIMENTAL = json.loads(SNAPSHOT.read_text(encoding="utf-8"))
ALL_CASES = list(CASES_SEED) + EXPERIMENTAL


def _new_student(client: TestClient, name: str) -> int:
    r = client.post("/api/students", json={"display_name": name})
    assert r.status_code == 200
    return r.json()["id"]


def _case_id(client: TestClient, code: str) -> int:
    cases = client.get("/api/cases", params={"student_id": 1}).json()["cases"]
    return next(c["id"] for c in cases if c["code"] == code)


def _submit(client: TestClient, sid: int, case_id: int, smiles: str, **extra) -> dict:
    body = {
        "student_id": sid,
        "submitted_smiles": smiles,
        "signal_analyses": [],
        "selected_fragments": [],
        "reasoning_text": "",
        "hints_used": 0,
        "max_hint_level": 0,
        "duration_seconds": 30,
        "events": [],
    }
    body.update(extra)
    r = client.post(f"/api/cases/{case_id}/submit", json=body)
    assert r.status_code == 200, r.text
    return r.json()


def _seed(code: str) -> dict:
    return next(c for c in CASES_SEED if c["code"] == code)


# ---------- 1. Spoiler guard ----------

def test_find_spoilers_catches_names_aliases_and_any_smiles_spelling():
    names = ["乙酸乙酯", "Ethyl acetate"]
    smi = "CCOC(=O)C"
    assert find_spoilers("所以答案就是乙酸乙酯。", smi, names)
    assert find_spoilers("This is ETHYL ACETATE.", smi, names)
    # a different, valid SMILES spelling of the same molecule
    assert find_spoilers("结构为 O=C(C)OCC 。", smi, names)
    assert find_spoilers("SMILES: CC(=O)OCC", smi, names)
    # parenthetical aliases count as names
    assert find_spoilers("这是 MTBE。", "COC(C)(C)C", ["叔丁基甲基醚 (MTBE)", "tert-Butyl methyl ether"])
    # clean guidance, fragment notation and other molecules are not flagged
    clean = "请注意 -OCH2- (4.12 ppm, q) 与 CH3-C(=O)- (2.05 ppm, s)，再想想乙基连在哪个原子上。也可对比 CCO 与 CCC。"
    assert find_spoilers(clean, smi, names) == []


def test_presolve_texts_never_name_the_answer():
    """Even a candidate comparison must not name the answer before reveal."""
    problems = []
    for c in ALL_CASES:
        names = [c["target_name_zh"], c["target_name_en"]]
        for k in ("1", "2", "3"):
            text = c["hints"].get(k, "")
            if find_spoilers(text, c["target_smiles"], names):
                problems.append((c["code"], f"hint{k}"))
        if find_spoilers(c["title"], c["target_smiles"], names):
            problems.append((c["code"], "title"))
        for i, text in enumerate([c["subtitle"]] + list(c.get("known_clues", []))):
            if find_spoilers(text, c["target_smiles"], names):
                problems.append((c["code"], f"subtitle/clue{i}"))
    assert problems == []


def test_presolve_source_note_hides_teaching_target_name():
    with TestClient(app) as client:
        sid = _new_student(client, "note-check")
        cid = _case_id(client, "CASE-13")  # note originally says "基于异丙基苯标准位移…"
        det = client.get(f"/api/cases/{cid}", params={"student_id": sid}).json()
        assert "异丙基苯" not in det["spectrum"]["data_source_note"]
        _submit(client, sid, cid, _seed("CASE-13")["target_smiles"])
        det2 = client.get(f"/api/cases/{cid}", params={"student_id": sid}).json()
        assert "异丙基苯" in det2["spectrum"]["data_source_note"]


def _leaky_llm(text):
    def fake(system_prompt, user_prompt, fallback_text, rate_key=None):
        return text, "fake-llm"
    return fake


def test_llm_hint_feedback_and_chat_spoilers_are_replaced(monkeypatch):
    # The new guided hints should survive the guard intact at the intended
    # level, even when the provider returns the solution at all three levels.
    safe_prompts = ("先定位 H-a", "n+1 条线", "用 1.66 ppm 那组的积分解释 3.43 ppm 的裂分")
    monkeypatch.setattr(tutor_service.llm_client, "generate", _leaky_llm("其实就是溴乙烷，SMILES 为 BrCC。"))
    with TestClient(app) as client:
        sid = _new_student(client, "guard")
        cid = _case_id(client, "CASE-05")

        for lvl in (1, 2, 3):
            r = client.post("/api/tutor/hint", json={"student_id": sid, "case_id": cid, "hint_level": lvl}).json()
            assert "溴乙烷" not in r["content"] and "BrCC" not in r["content"]
            assert r["model_used"] == "fake-llm+spoiler_guard"
            assert safe_prompts[lvl - 1] in r["content"]

        r = client.post("/api/tutor/chat", json={"student_id": sid, "case_id": cid, "message": "答案是什么"}).json()
        assert "溴乙烷" not in r["tutor_reply"]["content"]
        assert r["tutor_reply"]["model_used"].endswith("+spoiler_guard")

        wrong = _submit(client, sid, cid, "CCCBr")
        assert wrong["is_correct"] is False
        assert "溴乙烷" not in wrong["ai_feedback"]
        assert wrong["model_used"].endswith("+spoiler_guard")

        # Level 4 is the full walkthrough: not filtered
        r4 = client.post("/api/tutor/hint", json={"student_id": sid, "case_id": cid, "hint_level": 4}).json()
        assert r4["model_used"] == "fake-llm"


# ---------- 2. Reveal is server-side ----------

def test_client_claimed_hint_level_does_not_reveal_answer():
    with TestClient(app) as client:
        sid = _new_student(client, "reveal")
        cid = _case_id(client, "CASE-12")
        res = _submit(client, sid, cid, "CCOC(C)=O", max_hint_level=4, hints_used=4)
        assert res["is_correct"] is False
        assert res["target_smiles"] is None and res["step_by_step_solution"] is None

        client.post("/api/tutor/hint", json={"student_id": sid, "case_id": cid, "hint_level": 4})
        res2 = _submit(client, sid, cid, "CCOC(C)=O", max_hint_level=4, hints_used=4)
        assert res2["target_smiles"] == _seed("CASE-12")["target_smiles"]
        det = client.get(f"/api/cases/{cid}", params={"student_id": sid}).json()
        assert det["solved"] is False
        assert any(s["shift_category"] for s in det["spectrum"]["signals"])


def test_candidate_option_position_varies():
    with TestClient(app) as client:
        positions = Counter()
        frags_on_top = 0
        n = 0
        cases = client.get("/api/cases", params={"student_id": 1}).json()["cases"]
        for c in cases:
            if not c["code"].startswith("CASE-"):
                continue
            n += 1
            det = client.get(f"/api/cases/{c['id']}", params={"student_id": 1}).json()
            target = canonicalize_smiles(_seed(c["code"])["target_smiles"])
            from app.routers.cases import option_handle
            original = next(o for o in _seed(c["code"])["candidate_options"] if canonicalize_smiles(o["smiles"]) == target)
            handle = option_handle(c["code"], original["id"])
            positions[next(i for i, o in enumerate(det["candidate_options"]) if o["id"] == handle)] += 1
            exp = _seed(c["code"])["expected_fragments"]
            assert set(exp) <= set(det["available_fragments"])
            if det["available_fragments"][: len(exp)] == exp:
                frags_on_top += 1
        # the correct option and the expected fragments no longer sit in a fixed slot
        assert len(positions) >= 3
        assert max(positions.values()) <= 0.5 * n
        assert frags_on_top <= 0.5 * n


# ---------- 3. Recurring gap window ----------

def test_recurring_gap_clears_after_clean_practice():
    bad_mult = [{"signal_label": "H-a", "multiplicity_guess": "t"}]  # CASE-05 H-a is a quartet
    with TestClient(app) as client:
        sid = _new_student(client, "recurring")
        c5 = _case_id(client, "CASE-05")
        c5_smiles = _seed("CASE-05")["target_smiles"]

        def mult_severity(res):
            return [e["severity"] for e in res["errors"] if e["error_type"] == "multiplicity_error"]

        assert mult_severity(_submit(client, sid, c5, c5_smiles, signal_analyses=bad_mult)) == ["slip"]
        assert mult_severity(_submit(client, sid, c5, c5_smiles, signal_analyses=bad_mult)) == ["recurring_gap"]
        # practise the same knowledge point cleanly, then slip once more
        _submit(client, sid, c5, c5_smiles, signal_analyses=[{"signal_label": "H-a", "multiplicity_guess": "q"}])
        assert mult_severity(_submit(client, sid, c5, c5_smiles, signal_analyses=bad_mult)) == ["slip"]

        # errors older than the recent-attempt window no longer count
        sid2 = _new_student(client, "recurring-old")
        _submit(client, sid2, c5, c5_smiles, signal_analyses=bad_mult)
        other = _case_id(client, "CASE-01")
        for _ in range(5):
            _submit(client, sid2, other, "CC(C)=O")
        assert mult_severity(_submit(client, sid2, c5, c5_smiles, signal_analyses=bad_mult)) == ["slip"]


# ---------- 4. Cost and input bounds ----------

def test_call_budget_limits_per_student_and_globally():
    b = CallBudget(per_key_per_minute=2, global_per_minute=3, global_per_day=100)
    assert b.try_acquire("s1", now=0) and b.try_acquire("s1", now=1)
    assert not b.try_acquire("s1", now=2)  # per-student cap
    assert b.try_acquire("s2", now=3)
    assert not b.try_acquire("s3", now=4)  # global per-minute cap
    assert b.try_acquire("s1", now=65)  # window slid

    day = CallBudget(per_key_per_minute=100, global_per_minute=100, global_per_day=2)
    assert day.try_acquire(None, now=0) and day.try_acquire(None, now=100)
    assert not day.try_acquire(None, now=200)


def test_exhausted_budget_falls_back_without_calling_api():
    client = LLMClient(api_key="not-a-real-key", model="m")
    client.budget = CallBudget(per_key_per_minute=0, global_per_minute=10, global_per_day=10)
    text, model = client.generate("sys", "user", "FALLBACK", rate_key="student:1")
    assert (text, model) == ("FALLBACK", "pedagogical_rule_engine_rate_limited")


def test_request_size_bounds():
    with TestClient(app) as client:
        sid = _new_student(client, "bounds")
        r = client.post("/api/tutor/chat", json={"student_id": sid, "message": "x" * 2001})
        assert r.status_code == 422
        cid = _case_id(client, "CASE-01")
        res = _submit(client, sid, cid, "CC(C)=O", reasoning_text="y" * 10000, events=[{"event_type": "zoom"}] * 900)
        assert res["is_correct"] is True


def test_postgres_urls_use_psycopg_driver():
    assert normalize_database_url("postgres://u:p@h/db") == "postgresql+psycopg://u:p@h/db"
    assert normalize_database_url("postgresql://u:p@h/db") == "postgresql+psycopg://u:p@h/db"
    assert normalize_database_url("sqlite:////tmp/x.db") == "sqlite:////tmp/x.db"


# ---------- 5. Foundation cases ----------

def test_foundation_cases_integrity_and_level_balance():
    levels = Counter(c["difficulty"] for c in CASES_SEED)
    assert levels[1] >= 7 and levels[2] >= 9
    for c in FOUNDATION_CASES:
        assert c["spectrum"]["data_source_type"] == "simulated_pedagogical"
        assert get_molecular_formula(c["target_smiles"]) == c["formula"]
        h = int(re.search(r"H(\d*)", c["formula"]).group(1) or 1)
        assert sum(s["integration"] for s in c["spectrum"]["signals"]) == h
        canons = [canonicalize_smiles(o["smiles"]) for o in c["candidate_options"]]
        assert len(set(canons)) == len(canons) >= 3
        assert canonicalize_smiles(c["target_smiles"]) in canons
        for o in c["candidate_options"]:
            assert get_molecular_formula(o["smiles"]) == o["formula"] == c["formula"]
        for s in c["spectrum"]["signals"]:
            assert s["multiplicity"] == "s" and s["coupled_to"] == []


def test_experimental_distractors_contain_no_unisolable_motifs():
    from rdkit import Chem

    bad = [Chem.MolFromSmarts(s) for s in ("[CX3;H1,H2]=[SX1]", "[CX3;!$(C(=N)[N,O,S])]=[NX2H1]", "C=C=O")]
    for c in EXPERIMENTAL:
        target = Chem.MolFromSmiles(c["target_smiles"])
        for o in c["candidate_options"]:
            m = Chem.MolFromSmiles(o["smiles"])
            for p in bad:
                assert len(m.GetSubstructMatches(p)) <= len(target.GetSubstructMatches(p)), (c["code"], o["smiles"])


def test_retired_case_is_kept_in_data_but_not_served():
    from app.retired_cases import RETIRED_CODES

    assert "EXP-15" in RETIRED_CODES
    assert any(c["code"] == "EXP-15" for c in EXPERIMENTAL)  # original data preserved
    with TestClient(app) as client:
        codes = {c["code"] for c in client.get("/api/cases", params={"student_id": 1}).json()["cases"]}
        assert "EXP-15" not in codes and "EXP-14" in codes
        sid = _new_student(client, "retired")
        seen = set()
        rec = client.get("/api/cases/recommend", params={"student_id": sid}).json()
        for _ in range(12):
            seen.add(rec["case_code"])
            out = _submit(client, sid, rec["case_id"], "C")
            rec = out["recommended_next_case"]
        assert "EXP-15" not in seen


def test_health_reports_database_backend():
    with TestClient(app) as client:
        h = client.get("/api/health").json()
        assert h["database_backend"] in ("sqlite", "postgresql")
        assert isinstance(h["database_persistent"], bool)


# ---------- 6. Chemistry review (2026-12-14) ----------

def test_teaching_case_categories_match_the_chemistry():
    cats = {(c["code"], s["ppm"]): s["shift_category"] for c in CASES_SEED for s in c["spectrum"]["signals"]}
    assert cats[("CASE-11", 2.61)] == "exchangeable_amine"  # ethanol O-H, was "alpha_carbonyl"
    assert cats[("CASE-27", 2.97)] == cats[("CASE-27", 2.88)] == "alpha_nitrogen"  # DMF N-CH3
    assert cats[("CASE-33", 3.57)] == cats[("CASE-33", 3.39)] == "alpha_nitrogen"
    assert cats[("CASE-29", 4.38)] == "alpha_nitrogen"  # CH2-NO2
    assert cats[("CASE-31", 7.49)] == "exchangeable_amide"  # pyrrole N-H


def test_curated_experimental_cases_are_consistent_and_keep_measured_values():
    import sys as _sys
    _sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
    from audit_nmrexp_assignments import audit_case

    curation = json.loads((SNAPSHOT.parent / "nmrexp_curation_2026-12-14.json").read_text(encoding="utf-8"))["cases"]
    by_code = {c["code"]: c for c in EXPERIMENTAL}
    for code, sigs in curation.items():
        case = by_code[code]
        assert {s["label"] for s in case["spectrum"]["signals"]} == set(sigs)
        for s in case["spectrum"]["signals"]:
            assert s["shift_category"] == sigs[s["label"]]["shift_category"]
        assert not [f for f in audit_case(case) if f.startswith("CAT")], code
    assert "NMR-017" not in curation


def test_d2o_shake_removes_curated_oh_signal():
    with TestClient(app) as client:
        cid = _case_id(client, "NMR-131")
        det = client.get(f"/api/cases/{cid}", params={"student_id": 1}).json()
        flags = {s["ppm"]: s["d2o_exchangeable"] for s in det["spectrum"]["signals"]}
        assert flags[6.05] is True and flags[7.12] is False
        codes = {c["code"] for c in client.get("/api/cases", params={"student_id": 1}).json()["cases"]}
        assert "NMR-017" not in codes


# ---------- 7. Hint usage is counted server-side ----------

def test_hint_usage_is_counted_by_server_not_client():
    with TestClient(app) as client:
        sid = client.post("/api/students", json={"display_name": "提示计数测试"}).json()["id"]
        cid = _case_id(client, "CASE-05")
        for lvl in (1, 2):
            assert client.post("/api/tutor/hint", json={"student_id": sid, "case_id": cid, "hint_level": lvl}).status_code == 200
        # Client under-reports: claims 0 hints.
        body = {"student_id": sid, "submitted_smiles": "CCBr", "hints_used": 0, "max_hint_level": 0}
        r = client.post(f"/api/cases/{cid}/submit", json=body).json()
        assert r["hints_used"] == 2 and r["max_hint_level"] == 2
        prof = client.get(f"/api/students/{sid}/profile").json()
        assert prof["attempt_history"][0]["hints_used"] == 2


def test_hint_episode_resets_after_solving():
    with TestClient(app) as client:
        sid = client.post("/api/students", json={"display_name": "提示重置测试"}).json()["id"]
        cid = _case_id(client, "CASE-05")
        client.post("/api/tutor/hint", json={"student_id": sid, "case_id": cid, "hint_level": 1})
        body = {"student_id": sid, "submitted_smiles": "CCBr"}
        first = client.post(f"/api/cases/{cid}/submit", json=body).json()
        assert first["is_correct"] and first["hints_used"] == 1
        again = client.post(f"/api/cases/{cid}/submit", json=body).json()
        assert again["hints_used"] == 0


# ---------- 8. Every active experimental case has a curated assignment ----------

def test_all_active_experimental_cases_are_curated():
    from app.retired_cases import RETIRED_CODES

    curation = json.loads((SNAPSHOT.parent / "nmrexp_curation_2026-12-14.json").read_text(encoding="utf-8"))["cases"]
    active = {c["code"] for c in EXPERIMENTAL} - RETIRED_CODES
    assert active <= set(curation), sorted(active - set(curation))
    # Cases withdrawn for a structure/spectrum mismatch were never curated; NMR-074/096 were
    # withdrawn later for an untraceable source and keep their curation for re-enabling.
    assert not set(curation) & (RETIRED_CODES - {"NMR-074", "NMR-096"})
    assert {"NMR-029", "NMR-129", "NMR-130", "NMR-193"} <= RETIRED_CODES
    for c in EXPERIMENTAL:
        if c["code"] in active:
            method = "按位移、积分和 RDKit 成键路径推断" if c["code"].startswith("ADV-") else "AI 化学审查"
            assert all(f"｜归属（{method}" in s["explanation"] and "待人工复核" in s["explanation"]
                       for s in c["spectrum"]["signals"]), c["code"]


def test_experimental_coupling_partners_are_curated():
    """Every active experimental case that reports a J value has structure-based coupling
    pairs; partners are mutual and each pair explains a reported splitting."""
    from app.retired_cases import RETIRED_CODES

    coupling = json.loads((SNAPSHOT.parent / "nmrexp_curation_2026-12-14.json").read_text(encoding="utf-8"))["coupling"]
    for c in EXPERIMENTAL:
        if c["code"] in RETIRED_CODES:
            continue
        sig = {s["label"]: s for s in c["spectrum"]["signals"]}
        if any(s["j_values_hz"] for s in sig.values()):
            assert c["code"] in coupling, c["code"]
        for lbl, s in sig.items():
            for p in s["coupled_to"]:
                assert lbl in sig[p]["coupled_to"], (c["code"], lbl, p)
                assert s["j_values_hz"] or sig[p]["j_values_hz"], (c["code"], lbl, p)
    nmr131 = {s["label"]: s for s in next(c for c in EXPERIMENTAL if c["code"] == "NMR-131")["spectrum"]["signals"]}
    # The vinyl H (t, 7.6 Hz) couples the allylic CH2 only, not the terminal CH3.
    assert nmr131["H-a"]["coupled_to"] == ["H-f"]
    assert nmr131["H-f"]["coupled_to"] == ["H-a", "H-g"]


def test_reseed_updates_coupling_partners_on_existing_database():
    """A database seeded before the coupling curation gets the curated partners at startup."""
    from app.database import SessionLocal
    from app.models import Case
    from app.seed_data import seed_database

    with TestClient(app):
        pass  # make sure the schema and seed data exist
    db = SessionLocal()
    try:
        case = db.query(Case).filter(Case.code == "NMR-131").one()
        sig = next(s for s in case.spectrum.signals if s.label == "H-a")
        sig.coupled_to = ["H-f", "H-g"]  # the old J-matched (wrong) partners
        db.commit()
        seed_database(db)
        db.refresh(sig)
        assert sig.coupled_to == ["H-f"]
    finally:
        db.close()


def test_review_reports_require_reveal_and_deduplicate():
    from app.database import SessionLocal
    from app.models import SpectrumReport

    with TestClient(app) as client:
        sid = _new_student(client, "反馈测试")
        cid = _case_id(client, "ADV-178")
        path = f"/api/cases/{cid}/report?student_id={sid}"
        assert client.post(path).status_code == 403
        case = next(c for c in EXPERIMENTAL if c["code"] == "ADV-178")
        assert _submit(client, sid, cid, case["target_smiles"])["is_correct"]
        assert client.post(path, headers={"X-Student-Token": ""}).status_code == 403
        assert client.post(path + "&signal_label=unknown").status_code == 422
        for suffix in ("", "&signal_label=H-h", "&signal_label=H-h"):
            assert client.post(path + suffix).json() == {"reported": True}
        with SessionLocal() as db:
            assert db.query(SpectrumReport).filter_by(student_id=sid, case_id=cid).count() == 2


def test_no_string_fallback_when_rdkit_is_unavailable(monkeypatch):
    from app.chemistry import validator
    from app.database import SessionLocal
    from app.models import Attempt

    with TestClient(app) as client:
        sid = _new_student(client, "判题测试")
        cid = _case_id(client, "CASE-13")
        monkeypatch.setattr(validator, "RDKIT_AVAILABLE", False)
        result = client.post(f"/api/cases/{cid}/submit", json={
            "student_id": sid, "submitted_smiles": _seed("CASE-13")["target_smiles"],
        })
        assert result.status_code == 503
        with SessionLocal() as db:
            assert not db.query(Attempt).filter_by(student_id=sid).count()


def test_anonymous_structure_cards_work_without_sending_names_or_smiles():
    with TestClient(app) as client:
        sid = _new_student(client, "匿名候选")
        cid = _case_id(client, "CASE-01")
        det = client.get(f"/api/cases/{cid}?student_id={sid}").json()
        cards = det["candidate_options"]
        assert len({o["id"] for o in cards}) == len(cards) == 4
        assert all(set(o) == {"id", "image_url"} for o in cards)
        assert all(o["image_url"].startswith("data:image/svg+xml;base64,") for o in cards)
        assert all(re.fullmatch("card_[a-f0-9]{16}", o["id"]) for o in cards)
        assert "丙酮" not in str(cards) and "acetone" not in str(cards)
        results = [client.post(f"/api/cases/{cid}/submit", json={
            "student_id": sid, "submitted_option_id": o["id"],
        }).json() for o in cards]
        assert sum(r["is_correct"] for r in results) == 1
        assert next(r["target_smiles"] for r in results if r["is_correct"]) == _seed("CASE-01")["target_smiles"]


def test_hint_blocks_doi_and_unverified_couplings(monkeypatch):
    with TestClient(app) as client:
        sid = _new_student(client, "来源保护")
        cid = _case_id(client, "ADV-001")
        for level, leak in [
            (1, "https://doi.org/10.1039/c8qo00368h"),
            (2, "H-a ↔ H-b"),
            (1, "H-a 与 H-b 相互偶合。"),
            (2, "H-a ⇄ H-b"),
            (3, "H-a 和 **H-b** 是一对耦合伙伴。"),
        ]:
            monkeypatch.setattr(tutor_service.llm_client, "generate", _leaky_llm(leak))
            hint = client.post("/api/tutor/hint", json={
                "student_id": sid, "case_id": cid, "hint_level": level,
            }).json()
            assert leak not in hint["content"] and hint["model_used"].endswith("+spoiler_guard")
