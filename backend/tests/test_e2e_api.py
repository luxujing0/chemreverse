import os
import re
import tempfile
from pathlib import Path
import pytest
from fastapi.testclient import TestClient

# Use an isolated temp SQLite database for tests, unless a test database URL is given
# explicitly (e.g. TEST_DATABASE_URL=postgresql://... to run the suite against PostgreSQL).
if os.environ.get("TEST_DATABASE_URL"):
    os.environ["DATABASE_URL"] = os.environ["TEST_DATABASE_URL"]
else:
    _tmp_dir = tempfile.mkdtemp(prefix="chemreverse_test_")
    os.environ["DATABASE_URL"] = f"sqlite:///{(Path(_tmp_dir) / 'test.db').as_posix()}"
os.environ["GEMINI_API_KEY"] = ""  # Test deterministic fallback cleanly

from app.chemistry.validator import RDKIT_AVAILABLE, get_molecular_formula, verify_structure  # noqa: E402
from app.main import app  # noqa: E402
from app.seed_data import CASES_SEED  # noqa: E402


def _extract_h_count(formula: str) -> int:
    m = re.search(r"H(\d*)", formula)
    if not m:
        return 0
    return int(m.group(1)) if m.group(1) else 1


def test_seed_chemical_integrity():
    """Verify every seeded case's SMILES, molecular formula, and total H integration."""
    assert RDKIT_AVAILABLE, "RDKit should be installed in backend venv"
    for case in CASES_SEED:
        calc_formula = get_molecular_formula(case["target_smiles"])
        assert calc_formula == case["formula"], (
            f"{case['code']} formula mismatch: expected {case['formula']}, RDKit got {calc_formula}"
        )
        expected_h = _extract_h_count(case["formula"])
        total_integration = sum(s["integration"] for s in case["spectrum"]["signals"])
        assert total_integration == expected_h, (
            f"{case['code']} integration sum {total_integration} != formula H count {expected_h}"
        )
        assert case["spectrum"]["data_source_type"] in (
            "simulated_pedagogical",
            "experimental_nmrexp",
        )


def test_rdkit_canonical_matching():
    """Non-canonical equivalent SMILES must match canonical target."""
    res = verify_structure("O=C(C)C", "CC(=O)C")
    assert res.valid_smiles is True
    assert res.is_exact_match is True
    assert res.formula_match is True

    res_iso = verify_structure("CCC=O", "CC(=O)C")
    assert res_iso.valid_smiles is True
    assert res_iso.is_exact_match is False
    assert res_iso.formula_match is True


@pytest.mark.parametrize("smiles", ["CCCl", "C[C@H](O)F", "C/C=C/C", "C/C=C\\C", "c1ccccc1"])
def test_inspect_returns_editable_2d_structure_without_changing_identity(smiles):
    from rdkit import Chem

    # The editor reads coordinates and stereo bonds, without a second SMILES parser.
    data = TestClient(app).get("/api/chemistry/inspect", params={"smiles": smiles}).json()
    restored = Chem.MolFromMolBlock(data["mol_block"])
    assert restored is not None and not restored.GetConformer().Is3D()
    assert Chem.MolToSmiles(restored) == Chem.MolToSmiles(Chem.MolFromSmiles(smiles))


def test_invalid_sketch_cannot_restore_a_previous_preview():
    data = TestClient(app).get("/api/chemistry/inspect", params={"smiles": "C("}).json()
    assert not data["valid"] and data["mol_block"] is None


def test_full_adaptive_learning_loop():
    with TestClient(app) as client:
        # 1. Health check
        h = client.get("/api/health")
        assert h.status_code == 200
        assert h.json()["rdkit_available"] is True
        # Start from a clean student 1 even on a reused (persistent) test database.
        assert client.post("/api/students/1/reset").status_code == 200

        # 2. Dashboard initial state
        dash = client.get("/api/students/1/dashboard")
        assert dash.status_code == 200
        ddata = dash.json()
        assert ddata["student"]["diagnostic_completed"] is False
        assert len(ddata["mastery"]) == 12
        assert ddata["recommended_next_case"] is not None

        # 3. Diagnostic: answer chemical_shift & chemical_equivalence right, multiplicity & aromatic wrong
        dq = client.get("/api/diagnostic/questions")
        assert dq.status_code == 200
        assert len(dq.json()["questions"]) == 6

        dsub = client.post(
            "/api/diagnostic/submit",
            json={
                "student_id": 1,
                "answers": [
                    {"question_id": "diag_1", "selected_option": "b"},  # correct: chemical_shift
                    {"question_id": "diag_2", "selected_option": "a"},  # correct: chemical_equivalence
                    {"question_id": "diag_3", "selected_option": "a"},  # wrong: multiplicity
                    {"question_id": "diag_4", "selected_option": "a"},  # wrong: aromatic_substitution
                ],
            },
        )
        assert dsub.status_code == 200
        dsub_json = dsub.json()
        assert dsub_json["correct_count"] == 2
        assert dsub_json["recommended_next_case"] is not None

        # 4. Find CASE-05 (Bromoethane, multiplicity/spin_coupling)
        cases_resp = client.get("/api/cases?student_id=1")
        assert cases_resp.status_code == 200
        case5 = next(c for c in cases_resp.json()["cases"] if c["code"] == "CASE-05")

        # 5. Progressive hint Levels 1-3 must NOT spoil target name/SMILES
        for lvl in (1, 2, 3):
            hresp = client.post(
                "/api/tutor/hint",
                json={"student_id": 1, "case_id": case5["id"], "hint_level": lvl},
            )
            assert hresp.status_code == 200
            assert hresp.json()["hint_level"] == lvl

        # 6. First wrong attempt on CASE-05 with classic multiplicity confusion (2H guessed as 't' instead of 'q')
        sub1 = client.post(
            f"/api/cases/{case5['id']}/submit",
            json={
                "student_id": 1,
                "submitted_option_id": "opt_12dbe",
                "signal_analyses": [
                    {
                        "signal_label": "H-a",
                        "shift_category": "alpha_halogen",
                        "integration_guess": 2,
                        "multiplicity_guess": "t",
                        "coupled_to_guess": [],
                    }
                ],
                "reasoning_text": "因为自身有2个氢所以裂分为三重峰",
                "hints_used": 1,
                "max_hint_level": 1,
            },
        )
        assert sub1.status_code == 200
        s1 = sub1.json()
        assert s1["is_correct"] is False
        assert s1["target_smiles"] is None  # Do not spoil answer on wrong submission
        assert any(e["error_type"] == "multiplicity_error" for e in s1["errors"])

        # 7. Second wrong attempt -> should escalate multiplicity_error to recurring_gap
        sub2 = client.post(
            f"/api/cases/{case5['id']}/submit",
            json={
                "student_id": 1,
                "submitted_option_id": "opt_mebr",
                "signal_analyses": [
                    {
                        "signal_label": "H-a",
                        "multiplicity_guess": "t",
                    }
                ],
                "hints_used": 2,
                "max_hint_level": 2,
            },
        )
        assert sub2.status_code == 200
        s2 = sub2.json()
        assert any(
            e["error_type"] == "multiplicity_error" and e["severity"] == "recurring_gap"
            for e in s2["errors"]
        )

        # 8. Correct submission with equivalent SMILES "BrCC"
        sub3 = client.post(
            f"/api/cases/{case5['id']}/submit",
            json={
                "student_id": 1,
                "submitted_smiles": "BrCC",
                "signal_analyses": [
                    {
                        "signal_label": "H-a",
                        "shift_category": "alpha_halogen",
                        "integration_guess": 2,
                        "multiplicity_guess": "q",
                        "coupled_to_guess": ["H-b"],
                    },
                    {
                        "signal_label": "H-b",
                        "shift_category": "aliphatic",
                        "integration_guess": 3,
                        "multiplicity_guess": "t",
                        "coupled_to_guess": ["H-a"],
                    },
                ],
                "selected_fragments": ["-CH2CH3"],
                "hints_used": 0,
                "max_hint_level": 0,
            },
        )
        assert sub3.status_code == 200
        s3 = sub3.json()
        assert s3["is_correct"] is True
        assert s3["score"] == 100.0
        assert s3["target_name_zh"] == "溴乙烷"
        assert s3["step_by_step_solution"] is not None

        # 9. Tutor natural language Q&A
        chat = client.post(
            "/api/tutor/chat",
            json={
                "student_id": 1,
                "case_id": case5["id"],
                "message": "为什么乙基的 CH2 裂分是四重峰而不是三重峰？",
            },
        )
        assert chat.status_code == 200
        assert "n+1" in chat.json()["tutor_reply"]["content"].lower() or "相邻" in chat.json()["tutor_reply"]["content"]

        # 10. Profile analytics reflects attempts and recurring gaps
        prof = client.get("/api/students/1/profile")
        assert prof.status_code == 200
        pdata = prof.json()
        assert len(pdata["attempt_history"]) == 3
        assert pdata["total_errors"] >= 2
        assert len(pdata["recurring_gaps"]) >= 1

        # 11. RDKit 2D SVG rendering & live SMILES inspection
        svg_resp = client.get("/api/chemistry/svg?smiles=CCOC(=O)C")
        assert svg_resp.status_code == 200
        assert "<svg" in svg_resp.text

        insp = client.get("/api/chemistry/inspect?smiles=COc1ccc(C=O)cc1")
        assert insp.status_code == 200
        ij = insp.json()
        assert ij["valid"] is True
        assert ij["formula"] == "C8H8O2"
        assert ij["ihd"] == 5.0

        # 12. Multi-student adaptive contrast: Student A (weak multiplicity) vs Student B (weak chemical_shift)
        students = client.get("/api/students").json()["students"]
        sa = next(s for s in students if s["username"] == "student_a")
        sb = next(s for s in students if s["username"] == "student_b")
        rec_a = client.get(f"/api/cases/recommend?student_id={sa['id']}").json()
        rec_b = client.get(f"/api/cases/recommend?student_id={sb['id']}").json()
        assert rec_a["target_knowledge_point"]["code"] in ("multiplicity", "spin_coupling", "coupling_constant")
        assert rec_b["target_knowledge_point"]["code"] == "chemical_shift"
        assert rec_a["case_id"] != rec_b["case_id"]

        # 13. Error notebook & targeted micro-lesson quiz API
        nb = client.get("/api/students/1/error-notebook")
        assert nb.status_code == 200
        assert nb.json()["total_errors"] >= 2
        assert len(nb.json()["groups"]) >= 1

        ml = client.get("/api/students/micro-lesson/multiplicity")
        assert ml.status_code == 200
        assert len(ml.json()["questions"]) == 2

        # 14. NMRexp experimental literature string parser + RDKit verification
        nmr_parse = client.post(
            "/api/chemistry/parse-nmrexp",
            json={
                "smiles": "COc1ccc(C=O)cc1",
                "nmr_text": "1H NMR (400 MHz, CDCl3) δ 9.88 (s, 1H), 7.83 (d, J = 8.8 Hz, 2H), 7.00 (d, J = 8.8 Hz, 2H), 3.88 (s, 3H)",
                "source_id": "NMRexp_test",
            },
        )
        assert nmr_parse.status_code == 200
        npj = nmr_parse.json()
        assert npj["valid"] is True
        assert npj["formula"] == "C8H8O2"
        assert npj["parsed_h"] == 8
        assert len(npj["signals"]) == 4


def test_diagnostic_difficulty_calibration():
    """5/6 and 6/6 diagnostic scorers must skip Level 1-2 and receive Level 4-5 cases."""
    with TestClient(app) as client:
        # Reset student 1 and score 5/6 (miss only diag_6 stereochemical_nmr)
        client.post("/api/students/1/reset")
        r5 = client.post(
            "/api/diagnostic/submit",
            json={
                "student_id": 1,
                "answers": [
                    {"question_id": "diag_1", "selected_option": "b"},
                    {"question_id": "diag_2", "selected_option": "a"},
                    {"question_id": "diag_3", "selected_option": "b"},
                    {"question_id": "diag_4", "selected_option": "d"},
                    {"question_id": "diag_5", "selected_option": "b"},
                    {"question_id": "diag_6", "selected_option": "a"},  # wrong
                ],
            },
        )
        assert r5.status_code == 200
        rec5 = r5.json()["recommended_next_case"]
        assert rec5["difficulty"] >= 4, f"5/6 scorer should get Level >=4, got {rec5}"

        # Reset and score 6/6 -> must get Level 5
        client.post("/api/students/1/reset")
        r6 = client.post(
            "/api/diagnostic/submit",
            json={
                "student_id": 1,
                "answers": [
                    {"question_id": "diag_1", "selected_option": "b"},
                    {"question_id": "diag_2", "selected_option": "a"},
                    {"question_id": "diag_3", "selected_option": "b"},
                    {"question_id": "diag_4", "selected_option": "d"},
                    {"question_id": "diag_5", "selected_option": "b"},
                    {"question_id": "diag_6", "selected_option": "b"},
                ],
            },
        )
        assert r6.status_code == 200
        rec6 = r6.json()["recommended_next_case"]
        assert rec6["difficulty"] == 5, f"6/6 scorer should get Level 5, got {rec6}"

        # Independent student creation must initialize all 12 KPs cleanly
        created = client.post(
            "/api/students",
            json={"display_name": "麻雀测试号", "major": "有机化学"},
        )
        assert created.status_code == 200
        new_id = created.json()["id"]
        dash_new = client.get(f"/api/students/{new_id}/dashboard")
        assert dash_new.status_code == 200
        assert dash_new.json()["student"]["display_name"] == "麻雀测试号"
        assert len(dash_new.json()["mastery"]) == 12
