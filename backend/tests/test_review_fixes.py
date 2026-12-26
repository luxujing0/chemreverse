"""
Regression tests for the 2026-12 review fixes:
- experimental distractors are same-formula isomers and anonymous
- pre-solve views do not leak DOI / dataset ids / graded answers (coupling, shift category)
- experimental cases are graded by ppm compatibility, not by threshold-derived labels
- a wrong final structure no longer fails sub-skills the student demonstrably got right
- adaptive recommendation does not loop on a handful of cases and changes difficulty smoothly
"""
import json
import os
import re
import tempfile
from pathlib import Path

if os.environ.get("TEST_DATABASE_URL"):
    os.environ["DATABASE_URL"] = os.environ["TEST_DATABASE_URL"]
elif "DATABASE_URL" not in os.environ:
    _tmp_dir = tempfile.mkdtemp(prefix="chemreverse_test_review_")
    os.environ["DATABASE_URL"] = f"sqlite:///{(Path(_tmp_dir) / 'test.db').as_posix()}"
os.environ["GEMINI_API_KEY"] = ""

from fastapi.testclient import TestClient  # noqa: E402

from app.chemistry.isomers import flat_canonical_smiles, generate_isomer_distractors  # noqa: E402
from app.chemistry.validator import get_molecular_formula  # noqa: E402
from app.main import app  # noqa: E402
from app.seed_data import CASES_SEED, DIAGNOSTIC_QUESTIONS  # noqa: E402
from app.services.error_diagnosis import normalize_multiplicity  # noqa: E402
from app.services.provenance import redact_source_ids  # noqa: E402

SNAPSHOT = Path(__file__).resolve().parents[1] / "app" / "data" / "nmrexp_imported.json"
EXPERIMENTAL = json.loads(SNAPSHOT.read_text(encoding="utf-8"))
SOURCE_ID_RE = re.compile(r"10\.\d{4,9}/|fairnmr500_\d+")
TARGET_SMILES = {c["code"]: c["target_smiles"] for c in list(CASES_SEED) + EXPERIMENTAL}


def _new_student(client: TestClient, name: str = "review") -> int:
    r = client.post("/api/students", json={"display_name": name})
    assert r.status_code == 200
    return r.json()["id"]


def _diagnostic(client: TestClient, sid: int, n_correct: int) -> None:
    answers = [
        {"question_id": q["id"], "selected_option": q["correct_option"] if i < n_correct else "zz"}
        for i, q in enumerate(DIAGNOSTIC_QUESTIONS)
    ]
    r = client.post("/api/diagnostic/submit", json={"student_id": sid, "answers": answers})
    assert r.status_code == 200


def _submit(client: TestClient, sid: int, case_id: int, smiles: str, **extra) -> dict:
    body = {
        "student_id": sid,
        "submitted_smiles": smiles,
        "signal_analyses": [],
        "selected_fragments": [],
        "reasoning_text": "",
        "hints_used": 0,
        "max_hint_level": 0,
        "duration_seconds": 60,
        "events": [],
    }
    body.update(extra)
    r = client.post(f"/api/cases/{case_id}/submit", json=body)
    assert r.status_code == 200, r.text
    return r.json()


def _case_id(client: TestClient, code: str) -> int:
    cases = client.get("/api/cases", params={"student_id": 1}).json()["cases"]
    return next(c["id"] for c in cases if c["code"] == code)


# ---------- 1. Distractor quality ----------

def test_isomer_generator_produces_same_formula_isomers():
    target = "CCOC(=O)c1ccc(C)cc1"
    out = generate_isomer_distractors(target, n=3)
    assert len(out) == 3
    tf = get_molecular_formula(target)
    canon_t = flat_canonical_smiles(target)
    for smi in out:
        assert get_molecular_formula(smi) == tf
        assert flat_canonical_smiles(smi) != canon_t
    assert len(set(out)) == 3


def test_experimental_options_are_anonymous_same_formula_isomers():
    full = 0
    for case in EXPERIMENTAL:
        opts = case["candidate_options"]
        target_canon = flat_canonical_smiles(case["target_smiles"])
        canons = [flat_canonical_smiles(o["smiles"]) for o in opts]
        assert all(canons), f"{case['code']}: unparsable option"
        assert len(set(canons)) == len(canons), f"{case['code']}: duplicate options"
        assert canons.count(target_canon) == 1, f"{case['code']}: target must appear exactly once"
        assert len(opts) >= 2
        for o in opts:
            # Formula conservation is what makes atom counting useless
            assert get_molecular_formula(o["smiles"]) == case["formula"], case["code"]
            # Nothing in names / ids may single out the target
            assert o["name_zh"] == "候选结构" and o["name_en"] == ""
            assert not SOURCE_ID_RE.search(o["id"]) and "target" not in o["id"] and "dist" not in o["id"]
        if len(opts) == 4:
            full += 1
    # Only molecules with a genuinely tiny isomer space (e.g. adamantanol) may have fewer options
    assert full >= len(EXPERIMENTAL) - 3
    # The target must not always sit in the same slot
    positions = {[o["smiles"] for o in c["candidate_options"]].index(c["target_smiles"]) for c in EXPERIMENTAL}
    assert len(positions) >= 3


def test_experimental_hints_list_every_signal_and_hide_sources_before_level4():
    for case in EXPERIMENTAL:
        n = len(case["spectrum"]["signals"])
        assert case["hints"]["1"].count("δ ") == n, case["code"]
        for lvl in ("1", "2", "3"):
            assert not SOURCE_ID_RE.search(case["hints"][lvl])
            assert case["target_smiles"] not in case["hints"][lvl]
            assert "↔" not in case["hints"][lvl]  # no auto-inferred coupling pairs as facts
        steps_signal_lines = [s for s in case["step_by_step_solution"] if s.startswith("信号 H-")]
        assert len(steps_signal_lines) == n, case["code"]
        # Provenance is fully preserved in the stored data
        assert "NMRexp" in case["spectrum"]["data_source_note"]


def test_redact_source_ids():
    assert redact_source_ids("NMRexp 文献实测 · DOI: 10.1021/ol101907k · 400 MHz · CDCl3") == "NMRexp 文献实测 · 400 MHz · CDCl3"
    assert "fairnmr" not in redact_source_ids("【真实实验谱】C5H10OS 未知物解析 (fairnmr500_051)")


# ---------- 2. Pre-solve leakage ----------

def test_presolve_detail_hides_sources_and_graded_answers_then_reveals_after_solve():
    with TestClient(app) as client:
        sid = _new_student(client, "leak-check")
        doi_case = next(c for c in EXPERIMENTAL if "DOI:" in c["subtitle"])
        cid = _case_id(client, doi_case["code"])

        det = client.get(f"/api/cases/{cid}", params={"student_id": sid}).json()
        visible = json.dumps(
            [det["title"], det["subtitle"], det["known_clues"], det["spectrum"]["data_source_note"]],
            ensure_ascii=False,
        )
        assert not SOURCE_ID_RE.search(visible)
        assert det["source_revealed"] is False
        for s in det["spectrum"]["signals"]:
            assert s["coupled_to"] == [] and s["shift_category"] is None
            assert isinstance(s["d2o_exchangeable"], bool)
        listed = next(c for c in client.get("/api/cases", params={"student_id": sid}).json()["cases"] if c["id"] == cid)
        assert not SOURCE_ID_RE.search(listed["title"] + listed["subtitle"])

        res = _submit(client, sid, cid, doi_case["target_smiles"])
        assert res["is_correct"] is True
        det2 = client.get(f"/api/cases/{cid}", params={"student_id": sid}).json()
        assert det2["source_revealed"] is True
        assert "DOI:" in det2["subtitle"]
        assert any(s["shift_category"] for s in det2["spectrum"]["signals"])


# ---------- 3. Experimental grading ----------

def test_experimental_grading_accepts_chemically_valid_judgements():
    with TestClient(app) as client:
        sid = _new_student(client, "exp-grading")
        cid = _case_id(client, "EXP-01")  # HOCH2CH2SCH2CH=CH2, OH at 1.90 ppm (br)
        res = _submit(
            client,
            sid,
            cid,
            "C=CCSCCO",
            signal_analyses=[
                # OH: chemically "exchangeable", stored threshold label says "aliphatic"
                {"signal_label": "H-f", "shift_category": "exchangeable_amine", "multiplicity_guess": "br"},
                # allylic S-CH2 at 3.15: the real partner is the vinyl CH, not the O-CH2 the J-match picked
                {"signal_label": "H-d", "coupled_to_guess": ["H-a"]},
            ],
            selected_fragments=["-OH", "-CH=CH2"],
        )
        assert res["is_correct"] is True
        error_types = {e["error_type"] for e in res["errors"]}
        assert not error_types & {"shift_error", "multiplicity_error", "coupling_error", "fragment_error"}


def test_multiplicity_aliases():
    assert normalize_multiplicity("p") == normalize_multiplicity("quint")
    assert normalize_multiplicity("pent") == "quint"
    assert normalize_multiplicity("br s") == "br"


# ---------- 4. Mastery attribution ----------

def test_wrong_structure_keeps_correct_subskill_evidence():
    with TestClient(app) as client:
        sid = _new_student(client, "subskill")
        _diagnostic(client, sid, 3)
        cid = _case_id(client, "CASE-05")  # bromoethane: H-a q, H-b t
        res = _submit(
            client,
            sid,
            cid,
            "CCCl",  # wrong structure
            signal_analyses=[
                {"signal_label": "H-a", "multiplicity_guess": "q"},
                {"signal_label": "H-b", "multiplicity_guess": "t"},
            ],
        )
        assert res["is_correct"] is False
        by_code = {m["code"]: m for m in res["updated_mastery"]}
        # Every multiplicity was right: that sub-skill must not be penalised for the final answer
        assert by_code["multiplicity"]["delta"] >= 0
        # A wrong halogen does not demonstrate a failure to pair protons or measure J.
        assert set(by_code) == {"multiplicity"}
        assert any(e["error_type"] == "structure_error" for e in res["errors"])


# ---------- 5. Adaptive recommendation ----------

def _run_wrong_streak(client: TestClient, n_correct_diag: int, steps: int = 15) -> list[tuple[str, int]]:
    sid = _new_student(client, f"loop-{n_correct_diag}")
    _diagnostic(client, sid, n_correct_diag)
    rec = client.get("/api/cases/recommend", params={"student_id": sid}).json()
    seq = []
    for _ in range(steps):
        seq.append((rec["case_code"], rec["difficulty"]))
        out = _submit(client, sid, rec["case_id"], "C")  # always wrong
        rec = out["recommended_next_case"]
    return seq


def test_adaptive_engine_does_not_loop_and_changes_difficulty_smoothly():
    with TestClient(app) as client:
        for n_correct, min_distinct in ((6, 12), (0, 6)):
            seq = _run_wrong_streak(client, n_correct)
            codes = [c for c, _ in seq]
            # Previously a struggling student cycled CASE-01 → 02 → 03 forever (3 distinct in 15)
            assert len(set(codes)) >= min_distinct, codes
            for (a, da), (b, db) in zip(seq, seq[1:]):
                assert a != b, codes
                # never more than one level per step, never harder after a miss
                # (except at the L1 floor, which has only two cases in the bank)
                assert db <= da or da == 1, str(seq)
                assert da - db <= 1, str(seq)


def test_adaptive_engine_progresses_for_correct_answers():
    with TestClient(app) as client:
        sid = _new_student(client, "climber")
        _diagnostic(client, sid, 6)
        rec = client.get("/api/cases/recommend", params={"student_id": sid}).json()
        seen = []
        for _ in range(8):
            seen.append(rec["case_code"])
            out = _submit(client, sid, rec["case_id"], TARGET_SMILES[rec["case_code"]])
            assert out["is_correct"] is True
            rec = out["recommended_next_case"]
        assert len(set(seen)) == 8
