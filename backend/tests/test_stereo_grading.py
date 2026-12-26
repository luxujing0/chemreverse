"""Only the absolute configuration unsupported by an exercise can be left open."""
import base64
import json
from collections import Counter
from pathlib import Path

from fastapi.testclient import TestClient
from rdkit import Chem
from sqlalchemy.orm import joinedload, selectinload

from app.chemistry import validator
from app.database import SessionLocal
from app.main import app
from app.models import Attempt, Case, ErrorRecord, MasteryRecord, Spectrum, Student, TutorConversation
from app.routers.cases import option_handle

DATA = Path(__file__).resolve().parents[1] / "app" / "data"


def _forms(smiles):
    """Use independently enumerated, re-rooted answers, not the grader's canonical strings."""
    try:
        from rdkit.Chem.rdEnumerateStereoisomers import StereoisomerEnumerator
    except ImportError:  # RDKit 2024
        from rdkit.Chem.EnumerateStereoisomers import EnumerateStereoisomers as StereoisomerEnumerator

    mol = Chem.MolFromSmiles(smiles)
    for atom in mol.GetAtoms():
        atom.SetChiralTag(Chem.ChiralType.CHI_UNSPECIFIED)
    return [Chem.MolToSmiles(m, rootedAtAtom=m.GetNumAtoms() - 1)
            for m in [mol, *StereoisomerEnumerator(mol)]]


def test_ordinary_practice_accepts_mirror_and_omission_without_claiming_identity():
    with TestClient(app) as client, SessionLocal() as db:
        student = client.post("/api/students", json={"display_name": "绝对构型复核"}).json()
        sid = student["id"]
        case = db.query(Case).filter_by(code="ADV-024").one()
        path = f"/api/cases/{case.id}"
        params = {"student_id": sid}
        before = client.get(path, params=params).json()
        assert before["review"] is None and "绝对构型" not in str(before)
        assert client.get(path + "/molecule-map", params=params).status_code == 403
        unlabelled, *pair = _forms(case.target_smiles)
        mirror, = [s for s in pair if Chem.CanonSmiles(s) != Chem.CanonSmiles(case.target_smiles)]
        for i, (answer, kind) in enumerate([(mirror, "enantiomer"), (unlabelled, "omitted"),
                                            (case.target_smiles, "exact")]):
            result = client.post(path + "/submit", json={**params, "submitted_smiles": answer}).json()
            assert result["is_correct"] and result["score"] == 100 and result["errors"] == []
            verification = result["structure_verification"]
            assert verification["is_exact_match"] is (kind == "exact")
            assert verification["match_kind"] == kind
            assert verification["submitted_canonical"] == Chem.CanonSmiles(answer)
            assert result["target_smiles"] == case.target_smiles
            assert result["reward"]["first_solve"] is (i == 0)
            assert "绝对构型" in result["stereo_note"] and "参考结构" in result["ai_feedback"]
            assert "正确推断出" not in result["ai_feedback"]
            assert "stereochemical_nmr" not in {row["code"] for row in result["updated_mastery"]}
            detail = client.get(path, params=params).json()
            assert detail["solved"] and detail["review"]["stereo_note"] == result["stereo_note"]
            assert client.get(path + "/molecule-map", params=params).status_code == 200
            attempt = db.get(Attempt, result["attempt_id"])
            assert attempt.is_correct and attempt.diagnosis_summary["match_kind"] == kind
        assert not db.query(ErrorRecord).filter_by(student_id=sid).count()


def test_student_marking_one_possible_configuration_is_not_an_assignment_of_absolute_configuration():
    with TestClient(app) as client, SessionLocal() as db:
        sid = client.post("/api/students", json={"display_name": "手绘构型"}).json()["id"]
        for code in ("ADV-011", "CASE-25", "EXP-14"):
            case = db.query(Case).filter_by(code=code).one()
            for answer in _forms(case.target_smiles)[1:]:
                res = client.post(f"/api/cases/{case.id}/submit", json={
                    "student_id": sid, "submitted_smiles": answer,
                    "signal_analyses": [{"signal_label": case.spectrum.signals[0].label, "integration_guess": 99}],
                }).json()
                assert res["is_correct"] and res["score"] == 66.7
                assert res["structure_verification"]["match_kind"] == "specified"
                assert [e["error_type"] for e in res["errors"]] == ["integration_error"]
                assert res["target_smiles"] == case.target_smiles
                assert "绝对构型" in res["stereo_note"]


def test_exact_only_without_case_evidence_and_never_ignore_relative_configuration():
    target = "C[C@H](O)F"
    assert not validator.verify_structure("C[C@@H](O)F", target).is_exact_match
    assert not validator.verify_structure("CC(O)F", target).accepted
    for a, b in [
        ("C[C@H](O)[C@@H](Cl)F", "C[C@@H](O)[C@@H](Cl)F"),
        ("C[C@H](O)[C@@H](Cl)F", "CC(O)C(Cl)F"),
        ("C/C=C/C", "C/C=C\\C"),
        (target, "C[C@@H](F)[18OH]"),
        (target, "FCCO"),
        (target, "C[C@H](O)Cl"),
        (target, "invalid"),
    ]:
        assert not validator.verify_structure(b, a, allow_single_center=True).accepted


def test_policy_is_server_controlled_and_incompatible_exercises_stay_strict():
    from app.services.stereo_grading import allows_single_center

    with TestClient(app) as client, SessionLocal() as db:
        sid = client.post("/api/students", json={"display_name": "构型边界"}).json()["id"]
        case = db.query(Case).filter_by(code="ADV-090").one()
        wrong = case.target_smiles.replace("/C=C\\", "/C=C/").replace("@@", "@")
        res = client.post(f"/api/cases/{case.id}/submit", json={
            "student_id": sid, "submitted_smiles": wrong, "allow_single_center": True,
            "is_correct": True, "match_kind": "enantiomer", "max_hint_level": 4,
        }).json()
        assert not res["is_correct"] and res["target_smiles"] is None and not res["stereo_note"]
        assert res["structure_verification"]["match_kind"] == "none"
        assert res["errors"][0]["knowledge_point_code"] == "stereochemical_nmr"
        assert "对映体" not in res["errors"][0]["detail"]
        wrong_skeleton = client.post(f"/api/cases/{case.id}/submit", json={
            "student_id": sid, "submitted_smiles": "CCO",
        }).json()
        assert not wrong_skeleton["is_correct"]
        assert "stereochemical_nmr" not in {row["code"] for row in wrong_skeleton["updated_mastery"]}
        again = client.post(f"/api/cases/{case.id}/submit", json={
            "student_id": sid, "submitted_smiles": wrong,
        }).json()
        assert again["errors"][0]["severity"] == "recurring_gap"
        for code in ("EXP-12", "NMR-144", "EXP-23", "ADV-035", "ADV-422", "CASE-17"):
            assert not allows_single_center(db.query(Case).filter_by(code=code).one()), code
        assert allows_single_center(case)
        for obj, prop, value in [
            (case, "code", "UNREVIEWED"), (case, "solvent", "未注明"), (case.spectrum, "solvent", "D2O"),
            (case.spectrum, "nucleus", "13C"), (case, "target_smiles", "C[C@H](O)F"),
            (case, "known_clues", ["已加入手性位移试剂"]), (case, "title", "根据独立证据判断绝对构型"),
            (case.spectrum, "data_source_note", "含手性助剂"),
        ]:
            old = getattr(obj, prop)
            setattr(obj, prop, value)
            assert not allows_single_center(case), prop
            setattr(obj, prop, old)


def test_reviewed_bank_accepts_precisely_three_forms_and_keeps_alkene_or_imine_geometry():
    from app.services.stereo_grading import allows_single_center

    report = json.loads((DATA / "answer_audit.json").read_text(encoding="utf8"))
    covered = Counter()
    changed_bonds = []
    with TestClient(app), SessionLocal() as db:
        for case in db.query(Case).options(joinedload(Case.spectrum)):
            if not allows_single_center(case):
                continue
            flags = report["review"][case.code]
            assert case.code in report["blind_excluded_codes"]
            assert case.solvent in {"CDCl3", "DMSO-d6", "CD3OD", "CD2Cl2"}
            forms = _forms(case.target_smiles)
            assert len({Chem.CanonSmiles(x) for x in forms}) == len(forms) == 3, case.code
            for answer in forms:
                check = validator.verify_structure(answer, case.target_smiles, allow_single_center=True)
                assert check.accepted and not check.stereo_only_mismatch, case.code
                assert check.is_exact_match == (Chem.CanonSmiles(answer) == Chem.CanonSmiles(case.target_smiles))
                covered[check.match_kind] += 1
                if check.match_kind == "enantiomer":
                    assert "mirror_ambiguity" in flags
            for option in case.candidate_options:
                checked = validator.verify_structure(option["smiles"], case.target_smiles, allow_single_center=True)
                assert checked.accepted == checked.is_exact_match, case.code
            original = Chem.MolFromSmiles(case.target_smiles)
            for bond in original.GetBonds():
                if bond.GetStereo() not in (Chem.BondStereo.STEREOE, Chem.BondStereo.STEREOZ):
                    continue
                changed_bonds.append(case.code)
                other = Chem.Mol(original)
                inverse = Chem.BondStereo.STEREOE if bond.GetStereo() == Chem.BondStereo.STEREOZ else Chem.BondStereo.STEREOZ
                other.GetBondWithIdx(bond.GetIdx()).SetStereo(inverse)
                for other_mol in (other, original):
                    if other_mol is original:
                        other_mol = Chem.Mol(original)
                        Chem.RemoveStereochemistry(other_mol)
                    wrong = Chem.MolToSmiles(other_mol)
                    assert not validator.verify_structure(wrong, case.target_smiles, allow_single_center=True).accepted
    assert covered == {"exact": 254, "omitted": 76, "enantiomer": 76, "specified": 356}
    assert sorted(changed_bonds) == ["ADV-090", "ADV-158", "ADV-159", "ADV-159", "NMR-038"]


def test_anonymous_cards_score_the_structure_actually_drawn_and_keep_alkene_geometry():
    with TestClient(app) as client, SessionLocal() as db:
        sid = client.post("/api/students", json={"display_name": "楔线检查"}).json()["id"]
        for code in ("ADV-024", "ADV-090", "ADV-159"):
            case = db.query(Case).filter_by(code=code).one()
            path = f"/api/cases/{case.id}"
            detail = client.get(path, params={"student_id": sid}).json()
            cards = {item["id"]: item["image_url"] for item in detail["candidate_options"]}
            target, = [o for o in case.candidate_options if o["smiles"] == case.target_smiles]
            handle = option_handle(code, target["id"])
            drawn = _forms(case.target_smiles)[0]
            expected_svg = validator.render_smiles_svg(Chem.CanonSmiles(drawn), width=220, height=108)
            assert base64.b64decode(cards[handle].split(",")[1]).decode() == expected_svg
            assert len(set(cards.values())) == len(cards) == 4
            result = client.post(path + "/submit", json={
                "student_id": sid, "submitted_option_id": handle,
            }).json()
            assert result["is_correct"] and result["structure_verification"]["match_kind"] == "omitted"
            assert result["structure_verification"]["submitted_canonical"] == Chem.CanonSmiles(drawn)
            assert result["target_smiles"] == case.target_smiles


def test_atom_maps_do_not_change_identity_stereo_or_isotopes():
    for submitted, reference in [
        ("CC(=O)OC[CH3:1]", "CCOC(=O)C"),
        ("C[C@H:5](O)F", "C[C@H](O)F"),
        ("C[C@H]([CH3:1])O", "CC(C)O"),  # Mapping alone cannot create a stereocentre.
        ("[CH3:1]/C=C/C", "C/C=C/C"),
    ]:
        for a, b in [(submitted, reference), (reference, submitted)]:
            check = validator.verify_structure(a, b)
            assert check.is_exact_match and check.submitted_canonical == Chem.CanonSmiles(reference)
    for a, b in [(r"[CH3:1]/C=C\C", "C/C=C/C"), ("C[C@@H:5](O)F", "C[C@H](O)F")]:
        check = validator.verify_structure(a, b)
        assert not check.accepted and check.stereo_only_mismatch
    assert validator.verify_structure("C[C@@H:5](O)F", "C[C@H](O)F", allow_single_center=True).match_kind == "enantiomer"
    for different in ("[13CH3:1]CO", "[2H:2]OCC", "[CH3:1]OC"):
        check = validator.verify_structure(different, "CCO")
        assert check.formula_match and not check.accepted and not check.stereo_only_mismatch


def test_explicit_imine_hydrogen_preserves_stereo_but_not_a_false_connectivity_error():
    # RDKit keeps the N-H bond when it carries the direction of C=N.
    target = "N=C(N)c1ccncc1"
    marked = "[H]/N=C(/N)c1ccncc1"
    reverse = r"[H]/N=C(\N)c1ccncc1"
    for answer, reference in [(marked, target), (target, marked), (marked, reverse)]:
        check = validator.verify_structure(answer, reference)
        assert check.formula_match and check.stereo_only_mismatch
        assert not check.accepted and not check.is_exact_match
    assert validator.verify_structure(marked, marked).is_exact_match
    for different in ("[2H]/N=C(/N)c1ccncc1", "[H]/N=C(/N)c1ccccn1"):
        check = validator.verify_structure(different, target)
        assert check.valid_smiles and check.formula_match
        assert not check.accepted and not check.stereo_only_mismatch


def test_only_unresolved_stereo_differences_pause_before_any_grading_side_effects():
    with TestClient(app) as client, SessionLocal() as db:
        sid = client.post("/api/students", json={"display_name": "暂缓记分"}).json()["id"]
        for code, answer in [
            ("ADV-158", lambda s: s.replace("N/N=C/", "N/N=C\\")),
            ("ADV-159", lambda s: s.replace("C/C(=C\\", "C/C(=C/")),
            ("ADV-046", lambda s: s.replace(")C=Cc", ")/C=C/c")),
            ("EXP-10", lambda _: r"Brc1cccc(C/C=C\[CH3:1])c1"),
            ("NMR-048", lambda s: s.replace("/", "")),
            ("EXP-03", lambda s: s.replace("N=C(N)", "[H]/N=C(/N)")),
            ("EXP-03", lambda s: s.replace("N=C(N)", r"[H]/N=C(\N)")),
            ("ADV-239", lambda s: s.replace("OC(=N)", "O/C(=N/[H])")),
            ("ADV-239", lambda s: s.replace("OC(=N)", r"O/C(=N\[H])")),
            ("EXP-23", lambda s: s.replace("C(C)(F)", "[C@](C)(F)")),
        ]:
            case = db.query(Case).filter_by(code=code).one()
            path = f"/api/cases/{case.id}"
            variant = answer(case.target_smiles)
            assert validator.verify_structure(variant, case.target_smiles).stereo_only_mismatch, code
            response = client.post(path + "/submit", json={
                "student_id": sid, "submitted_smiles": variant,
                "signal_analyses": [{"signal_label": "H-a", "integration_guess": 999}],
            })
            assert response.status_code == 200
            body = response.json()
            assert set(body) == {"status", "message", "connectivity_retry"}
            assert body["status"] == "stereo_review" and body["connectivity_retry"], code
            assert "不计" in body["message"] and case.target_smiles not in body["message"]
            assert client.get(path, params={"student_id": sid}).json()["review"] is None
        assert not db.query(Attempt).filter_by(student_id=sid).count()
        assert not db.query(ErrorRecord).filter_by(student_id=sid).count()
        assert not db.query(TutorConversation).filter_by(student_id=sid).count()
        assert all(r.attempts_count == 0 for r in db.query(MasteryRecord).filter_by(student_id=sid))
        assert db.get(Student, sid).xp == 0
        # A marked item is still graded for a wrong skeleton or an exact answer.
        for smiles, expected in [("CCO", False), (case.target_smiles, True)]:
            res = client.post(path + "/submit", json={"student_id": sid, "submitted_smiles": smiles}).json()
            assert res["is_correct"] is expected and bool(res["stereo_note"]) == expected


def test_optional_connectivity_retry_requires_a_reviewed_exercise_and_correct_constitution():
    with TestClient(app) as client, SessionLocal() as db:
        sid = client.post("/api/students", json={"display_name": "只评连接方式"}).json()["id"]
        case = db.query(Case).filter_by(code="EXP-10").one()
        other = case.target_smiles.replace("/", "\\", 1)
        path = f"/api/cases/{case.id}/submit"
        payload = {"student_id": sid, "submitted_smiles": other}
        pause = client.post(path, json=payload).json()
        ticket = pause["connectivity_retry"]
        assert len(ticket) == 32 and "10∶1" not in str(pause)
        assert not db.query(Attempt).filter_by(student_id=sid).count()
        sid2 = client.post("/api/students", json={"display_name": "另一位同学"}).json()["id"]
        retry = {**payload, "connectivity_retry": ticket}
        for modified in [
            {"student_id": sid2}, {"submitted_smiles": case.target_smiles.replace("/", "")},
            {"connectivity_retry": "0" * 32},
        ]:
            assert client.post(path, json={**retry, **modified}).status_code == 409
        assert not db.query(Attempt).filter_by(student_id=sid2).count()
        # An opt-in is a request, not authority to waive an assessed E/Z or
        # to turn a changed answer into a solved exercise.
        for code, answer in [
            ("CASE-17", r"O=C/C=C\c1ccccc1"),
            ("ADV-090", "CCO"),
            ("EXP-10", "C/C=C/Cc1ccccc1Br"),  # positional isomer
            ("EXP-10", "[13CH3]" + other[1:]),
        ]:
            target = db.query(Case).filter_by(code=code).one()
            res = client.post(f"/api/cases/{target.id}/submit", json={
                "student_id": sid, "submitted_smiles": answer, "connectivity_retry": ticket,
            })
            assert res.status_code == 409 and target.target_smiles not in res.text
        assert not db.query(Attempt).filter_by(student_id=sid).count()
        result = client.post(path, json=retry).json()
        assert client.post(path, json=retry).status_code == 409
        assert result["is_correct"] and result["score"] == 100 and result["reward"]["first_solve"]
        check = result["structure_verification"]
        assert check["match_kind"] == "connectivity" and not check["is_exact_match"]
        assert check["submitted_canonical"] == Chem.CanonSmiles(other)
        assert "连接方式" in check["message"] and "10∶1" in result["stereo_note"]
        assert "立体标注未评分" in result["ai_feedback"] and "解谱成功" not in result["ai_feedback"]
        assert "stereochemical_nmr" not in {r["code"] for r in result["updated_mastery"]}
        attempt = db.query(Attempt).filter_by(student_id=sid).one()
        assert attempt.submitted_smiles == other and attempt.diagnosis_summary["match_kind"] == "connectivity"
        assert not db.query(ErrorRecord).filter_by(student_id=sid).count()
        detail_url = f"/api/cases/{case.id}"
        reopened = client.get(detail_url, params={"student_id": sid}).json()["review"]
        assert reopened["previous_variant"] == {
            "submitted_canonical": check["submitted_canonical"], "message": check["message"],
        }
        assert ticket not in str(reopened) and "original_smiles" not in str(reopened)
        assert client.get(detail_url, params={"student_id": sid2}).json()["review"] is None
        exact = client.post(path, json={**payload, "submitted_smiles": case.target_smiles}).json()
        assert exact["is_correct"] and not exact["reward"]["first_solve"]
        assert not client.get(detail_url, params={"student_id": sid}).json()["review"]["previous_variant"]


def test_long_mapped_answer_survives_retry_and_existing_postgres_column():
    with TestClient(app) as client, SessionLocal() as db:
        sid = client.post("/api/students", json={"display_name": "编辑器导出"}).json()["id"]
        case = db.query(Case).filter_by(code="ADV-158").one()
        mol = Chem.MolFromSmiles(case.target_smiles)
        Chem.RemoveStereochemistry(mol)
        mol = Chem.AddHs(mol)
        for atom in mol.GetAtoms():
            atom.SetAtomMapNum(atom.GetIdx() + 1)
        answer = Chem.MolToSmiles(mol, allHsExplicit=True)
        assert 256 < len(answer) <= 500
        path = f"/api/cases/{case.id}/submit"
        payload = {"student_id": sid, "submitted_smiles": answer}
        ticket = client.post(path, json=payload).json()["connectivity_retry"]
        result = client.post(path, json={**payload, "connectivity_retry": ticket}).json()
        assert result["is_correct"] and result["structure_verification"]["match_kind"] == "connectivity"
        attempt = db.get(Attempt, result["attempt_id"])
        assert len(attempt.submitted_smiles) <= 256
        assert attempt.submitted_smiles == result["structure_verification"]["submitted_canonical"]
        assert attempt.diagnosis_summary["original_smiles"] == answer and answer not in str(result)
        invalid = client.post(path, json={**payload, "submitted_smiles": "C" * 300})
        assert invalid.status_code == 422 and db.query(Attempt).filter_by(student_id=sid).count() == 1


def test_pending_retry_does_not_survive_a_reset_or_expiry(monkeypatch):
    from app.services import stereo_grading

    with TestClient(app) as client, SessionLocal() as db:
        sid = client.post("/api/students", json={"display_name": "重置练习"}).json()["id"]
        case = db.query(Case).filter_by(code="EXP-10").one()
        path = f"/api/cases/{case.id}/submit"
        payload = {"student_id": sid, "submitted_smiles": case.target_smiles.replace("/", "")}
        t1 = client.post(path, json=payload).json()["connectivity_retry"]
        assert client.post(f"/api/students/{sid}/reset").status_code == 200
        assert client.post(path, json={**payload, "connectivity_retry": t1}).status_code == 409
        t2 = client.post(path, json=payload).json()["connectivity_retry"]
        monkeypatch.setattr(stereo_grading, "monotonic", lambda: float("inf"))
        assert client.post(path, json={**payload, "connectivity_retry": t2}).status_code == 409
        assert not db.query(Attempt).filter_by(student_id=sid).count()
        assert db.get(Student, sid).xp == 0


def test_shared_profile_never_echoes_a_previous_solver_submission():
    with TestClient(app) as client, SessionLocal() as db:
        case = db.query(Case).filter_by(code="ADV-024").one()
        path = f"/api/cases/{case.id}"
        unlabelled = _forms(case.target_smiles)[0]
        result = client.post(path + "/submit", json={"student_id": 1, "submitted_smiles": unlabelled}).json()
        assert result["is_correct"] and result["structure_verification"]["match_kind"] == "omitted"
        assert not client.get(path, params={"student_id": 1}).json()["review"]["previous_variant"]


def test_stereo_learning_path_recommendations_and_results_use_the_same_evidence():
    kp = "stereochemical_nmr"
    with TestClient(app) as client, SessionLocal() as db:
        sid = client.post("/api/students", json={"display_name": "专项练习"}).json()["id"]
        summaries = client.get("/api/cases", params={"student_id": sid}).json()["cases"]
        listed = {c["code"] for c in summaries if kp in c["knowledge_point_codes"]}
        path = client.get(f"/api/students/{sid}/learning-path").json()["items"]
        related = next(row["related_cases"] for row in path if row["knowledge_point"]["code"] == kp)
        assert listed == {c["code"] for c in related}
        assert {"CASE-17", "CASE-25", "CASE-27", "CASE-33", "ADV-090", "NMR-038", "ADV-261"} <= listed
        assert not {"ADV-024", "ADV-011", "ADV-158", "ADV-159", "ADV-422"} & listed
        for code in ("ADV-024", "ADV-090", "ADV-158", "ADV-261", "CASE-25"):
            case = db.query(Case).filter_by(code=code).one()
            url = f"/api/cases/{case.id}"
            detail = client.get(url, params={"student_id": sid}).json()
            assert (kp in detail["knowledge_point_codes"]) == (code in listed)
            res = client.post(url + "/submit", json={
                "student_id": sid, "submitted_smiles": case.target_smiles,
            }).json()
            gains = {r["code"] for r in res["updated_mastery"] if r["delta"] > 0}
            # The optional CASE-25 question tests diastereotopy. Just drawing
            # the constitution cannot demonstrate that the CH2 protons differ.
            assert (kp in gains) == (code in listed and code != "CASE-25"), code
            if code == "CASE-25":
                from app.services.reading_checks import reading_check
                check = reading_check(case)
                assert check.knowledge_point_code == kp
                other = client.post("/api/students", json={"display_name": "非对映异位氢"}).json()["id"]
                answer = client.post(url + "/submit", json={
                    "student_id": other, "submitted_smiles": case.target_smiles,
                    "reading_answer": {"code": check.code, "choice": check.answer},
                }).json()
                assert kp in {r["code"] for r in answer["updated_mastery"] if r["delta"] > 0}
            recommended = client.get("/api/cases/recommend", params={"student_id": sid, "focus_kp": kp}).json()
            assert recommended["case_code"] in listed


def test_every_scored_alkene_has_independent_vicinal_evidence_and_requires_the_geometry():
    from app.services.stereo_grading import ALKENE_PAIRS, pending_stereo, review_note

    with TestClient(app) as client, SessionLocal() as db:
        sid = client.post("/api/students", json={"display_name": "双键证据核查"}).json()["id"]
        cases = db.query(Case).options(joinedload(Case.spectrum).selectinload(Spectrum.signals)).all()
        audit = json.loads((DATA / "answer_audit.json").read_text(encoding="utf8"))
        pending = {c.code for c in cases if pending_stereo(c)}
        assert len(pending) == 62 and pending <= set(audit["blind_excluded_codes"])
        strict = {c.code: c for c in cases if c.code in ALKENE_PAIRS}
        assert len(strict) == len(ALKENE_PAIRS) == 19
        for code, case in strict.items():
            assert code not in pending
            target = Chem.MolFromSmiles(case.target_smiles)
            bond, = [b for b in target.GetBonds() if b.GetStereo() != Chem.BondStereo.STEREONONE]
            assert all(a.GetAtomicNum() == 6 and a.GetTotalNumHs() == 1
                       for a in [bond.GetBeginAtom(), bond.GetEndAtom()])
            geometry = "E" if bond.GetStereo() == Chem.BondStereo.STEREOE else "Z"
            assert f"{geometry} 构型" in review_note(case)
            bond.SetStereo(Chem.BondStereo.STEREOZ if geometry == "E" else Chem.BondStereo.STEREOE)
            response = client.post(f"/api/cases/{case.id}/submit", json={
                "student_id": sid, "submitted_smiles": Chem.MolToSmiles(target),
            }).json()
            assert not response["is_correct"] and not response["stereo_note"], code
            detail = response["errors"][0]["detail"]
            assert "E/Z" in detail and "J 值" in detail and "标注与" in detail
            assert "E 构型" not in detail and "Z 构型" not in detail
            assert [r["code"] for r in response["updated_mastery"]] == ["stereochemical_nmr"]
            Chem.RemoveStereochemistry(target)
            unmarked = client.post(f"/api/cases/{case.id}/submit", json={
                "student_id": sid, "submitted_smiles": Chem.MolToSmiles(target),
            }).json()
            assert not unmarked["is_correct"] and not unmarked["stereo_note"], code
            assert "未标明" in unmarked["errors"][0]["detail"] and "E/Z" in unmarked["errors"][0]["detail"]
            by_label = {s.label: s for s in case.spectrum.signals}
            a, b = (by_label[label] for label in ALKENE_PAIRS[code])
            # Teaching overlays cannot support their own verdict. Missing J must suspend it.
            a.coupled_to, b.coupled_to = [], []
            assert not pending_stereo(case)
            a.j_values_hz = []
            assert pending_stereo(case)


def test_unresolved_exercises_explain_the_limit_and_keep_supporting_evidence_out_of_hints():
    from app.services.stereo_grading import allows_connectivity_only, pending_stereo, review_note

    with TestClient(app) as client, SessionLocal() as db:
        sid = client.post("/api/students", json={"display_name": "原谱复核"}).json()["id"]
        cases = {c.code: c for c in db.query(Case).options(joinedload(Case.spectrum)) if pending_stereo(c)}
        records = json.loads((DATA / "stereo_review_evidence.json").read_text(encoding="utf8"))["pending"]
        assert len(cases) == 62 and cases.keys() == records.keys()
        assert len({r["row"] for r in records.values()}) == len(records)
        for case in cases.values():
            item = records[case.code]
            note = review_note(case)
            assert allows_connectivity_only(case) and item["note"] in note and "不计对错" in note, case.code
            assert item["doi"] in case.spectrum.data_source_note and item["row"] >= 0
            if "location" in item:
                assert "补充材料" in note and item["location"] in note
            elif "article" in item:
                assert "正文" in note and item["article"] in note
            else:
                assert "NMRexp" in note and "补充材料" not in note
        for code, marker in [("EXP-10", "10∶1"), ("NMR-190", "5∶1"), ("EXP-03", "7∶1")]:
            case = cases[code]
            ctx = {"student_id": sid, "case_id": case.id}
            assert marker in review_note(case)
            for level in range(1, 5):
                hint = client.post("/api/tutor/hint", json={**ctx, "hint_level": level}).json()["content"]
                assert (marker in hint) == (level == 4)
            detail = client.get(f"/api/cases/{case.id}", params={"student_id": sid}).json()
            assert marker in detail["review"]["stereo_note"] and not detail["solved"]
        assert "16.4 Hz" in review_note(cases["ADV-158"])
        assert "N=N" in review_note(cases["NMR-194"])
        assert "重叠" in review_note(cases["ADV-263"])
        assert "未注明" in review_note(cases["EXP-23"])
        assert "轴手性" in review_note(cases["ADV-035"])
        assert "E-17 和 Z-17" in review_note(cases["ADV-237"])
        for code, row in (("ADV-649", 2), ("ADV-650", 6)):
            assert f"表 2 第 {row} 行底物" in review_note(cases[code])
            mol = Chem.MolFromSmiles(cases[code].target_smiles)
            marked = [b.GetStereo() for b in mol.GetBonds() if b.GetStereo() != Chem.BondStereo.STEREONONE]
            assert marked == [Chem.BondStereo.STEREOZ]


def test_a_changed_exercise_cannot_reuse_a_review_or_grant_credit_for_its_stereo():
    from app.services.stereo_grading import allows_connectivity_only, pending_stereo, review_note

    with TestClient(app), SessionLocal() as db:
        for code, detail in [("EXP-10", "10∶1"), ("ADV-261", "支持参考结构")]:
            case = db.query(Case).filter_by(code=code).one()
            peak = case.spectrum.signals[0]
            assert detail in review_note(case)
            for obj, field, change in [
                (case, "target_smiles", "C/C=C/C"), (case, "known_clues", ["已补充空间相关证据"]),
                (case.spectrum, "data_source_type", "simulated_pedagogical"),
                (case.spectrum, "data_source_note", "另一份实验记录"),
                (peak, "ppm", peak.ppm + 0.1), (peak, "j_values_hz", [17.9]),
            ]:
                old = getattr(obj, field)
                setattr(obj, field, change)
                assert pending_stereo(case) and not allows_connectivity_only(case)
                assert detail not in review_note(case)
                setattr(obj, field, old)


def test_stereo_instructions_respect_the_walkthrough_boundary_and_work_without_an_llm():
    from app.services.micro_lessons import get_micro_lesson

    with TestClient(app) as client, SessionLocal() as db:
        sid = client.post("/api/students", json={"display_name": "立体化学答疑"}).json()["id"]
        case = db.query(Case).filter_by(code="ADV-090").one()
        context = {"student_id": sid, "case_id": case.id}
        reply = client.post("/api/tutor/chat", json={**context, "message": "氢谱能定绝对构型和 E/Z 吗？"})
        text = reply.json()["tutor_reply"]["content"]
        assert "对映体" in text and "双键" in text
        assert case.target_smiles not in text and "Z 构型" not in text
        for level in range(1, 5):
            hint = client.post("/api/tutor/hint", json={**context, "hint_level": level}).json()["content"]
            assert ("支持参考结构的 Z 构型" in hint) == (level == 4)
            assert ("单个手性中心的绝对构型" in hint) == (level == 4)
        detail = client.get(f"/api/cases/{case.id}", params={"student_id": sid}).json()
        assert "11 Hz" in detail["review"]["stereo_note"] and not detail["solved"]
        lesson = get_micro_lesson("stereochemical_nmr")
        assert "对映体" in lesson["core_rule"]
        assert "双键" in lesson["questions"][1]["prompt"]


def test_pending_scope_is_the_same_for_exact_cards_and_confirmed_connectivity():
    from app.services.stereo_grading import assessed_topics, pending_stereo

    with TestClient(app) as client, SessionLocal() as db:
        cases = {c.code: c for c in db.query(Case).options(joinedload(Case.spectrum)) if pending_stereo(c)}
        unassessed = {"stereochemical_nmr", "full_structure_elucidation"}
        for case in cases.values():
            assert not unassessed.intersection(assessed_topics(case)), case.code
        case = cases["EXP-10"]
        path = f"/api/cases/{case.id}/submit"
        card = next(o for o in case.candidate_options if o["smiles"] == case.target_smiles)
        for method in ("card", "exact", "retry"):
            sid = client.post("/api/students", json={"display_name": "证据范围"}).json()["id"]
            payload = {"student_id": sid}
            if method == "card":
                payload["submitted_option_id"] = option_handle(case.code, card["id"])
            else:
                payload["submitted_smiles"] = case.target_smiles
            if method == "retry":
                payload["submitted_smiles"] = case.target_smiles.replace("/", "")
                payload["connectivity_retry"] = client.post(path, json=payload).json()["connectivity_retry"]
            result = client.post(path, json=payload).json()
            assert result["is_correct"] and result["reward"]["first_solve"]
            assert result["structure_verification"]["connectivity_only"]
            assert "立体标注未评分" in result["ai_feedback"]
            gains = {r["code"] for r in result["updated_mastery"]}
            assert "integrated_analysis" in gains and not gains.intersection(unassessed)
            attempt = db.get(Attempt, result["attempt_id"])
            assert not set(attempt.diagnosis_summary["assessed_kps"]).intersection(unassessed)


def test_geometry_credit_requires_an_actual_choice_between_configurations():
    from app.services.stereo_grading import ALKENE_PAIRS

    with TestClient(app) as client, SessionLocal() as db:
        sid = client.post("/api/students", json={"display_name": "构型选择依据"}).json()["id"]
        for code in ALKENE_PAIRS:
            case = db.query(Case).filter_by(code=code).one()
            option = next(o for o in case.candidate_options
                          if Chem.CanonSmiles(o["smiles"]) == Chem.CanonSmiles(case.target_smiles))
            result = client.post(f"/api/cases/{case.id}/submit", json={
                "student_id": sid, "submitted_option_id": option_handle(code, option["id"]),
            }).json()
            assert result["is_correct"], code
            gains = {r["code"] for r in result["updated_mastery"]}
            assert ("stereochemical_nmr" in gains) == (code == "CASE-17"), code
            assert ("候选卡" in str(result["correct_judgments"])) == (code != "CASE-17"), code


def test_teaching_geometry_does_not_give_away_the_verdict_before_review():
    with TestClient(app) as client, SessionLocal() as db:
        sid = client.post("/api/students", json={"display_name": "自行判断顺反"}).json()["id"]
        for code in ("CASE-17", "CASE-19"):
            case = db.query(Case).filter_by(code=code).one()
            detail = client.get(f"/api/cases/{case.id}", params={"student_id": sid}).json()
            public = [detail[k] for k in ("title", "subtitle", "known_clues", "available_fragments")]
            public.append(detail["spectrum"]["data_source_note"])
            assert "-CH=CH-" in detail["available_fragments"]
            assert not any(word in str(public) for word in ("反式", "顺式", "trans", "cis-"))
            for level in (1, 2, 3):
                hint = client.post("/api/tutor/hint", json={
                    "student_id": sid, "case_id": case.id, "hint_level": level,
                }).json()["content"]
                assert not any(word in hint for word in ("锁定 trans", "证明为反式", "拼合得", "反式双键"))
            if code == "CASE-19":
                signal = next(s for s in detail["spectrum"]["signals"] if s["label"] == "H-a")
                assert signal["multiplicity"] == "dq" and signal["j_values_hz"] == [15.5, 6.9]
