"""RDKit teaching maps must respect integrations, atom paths and stereochemistry."""
import pytest
from rdkit import Chem

from app.chemistry.validator import build_interactive_molecule_map, verify_structure
from app.seed_data import CASES_SEED


TEACHING = {c["code"]: c for c in CASES_SEED if c["spectrum"]["data_source_type"] == "simulated_pedagogical"}


def _map(code):
    case = TEACHING[code]
    signals = [dict(s, experimental=False) for s in case["spectrum"]["signals"]]
    return build_interactive_molecule_map(case["target_smiles"], signals)


def test_aromatic_pairs_only_connect_neighbours_not_opposite_ring_atoms():
    data = _map("CASE-08")
    assert sorted(data["coupling_edges"]["H-b"]) == [[4, 3], [8, 9]]
    assert sorted(data["coupling_edges"]["H-c"]) == [[3, 4], [9, 8]]


@pytest.mark.parametrize(("code", "phenyl", "side_chain"), [
    ("CASE-17", "H-b", {"H-a": [1], "H-c": [3], "H-d": [2]}),
    ("CASE-18", "H-a", {"H-b": [1], "H-c": [0], "H-d": [0]}),
    ("CASE-25", "H-a", {"H-b": [4], "H-c": [5], "H-d": [5]}),
])
def test_overlap_leaves_five_aromatic_hydrogens_and_preserves_the_side_chain(code, phenyl, side_chain):
    mol = Chem.MolFromSmiles(TEACHING[code]["target_smiles"])
    mapping = _map(code)["signal_atom_map"]
    assert set(mapping[phenyl]) == {a.GetIdx() for a in mol.GetAtoms() if a.GetIsAromatic() and a.GetTotalNumHs()}
    assert {label: mapping[label] for label in side_chain} == side_chain


@pytest.mark.parametrize(("code", "expected"), [
    ("CASE-20", {"H-a": [10], "H-b": [5], "H-c": [7], "H-d": [8], "H-e": [6]}),
    ("CASE-23", {"H-a": [2, 7], "H-b": [3, 6], "H-c": [5]}),
    ("CASE-28", {"H-a": [4], "H-b": [3], "H-c": [2]}),
    ("CASE-30", {"H-b": [8], "H-c": [6], "H-d": [7], "H-e": [5]}),
])
def test_substitution_and_coupling_patterns_break_local_shift_ties(code, expected):
    mapping = _map(code)["signal_atom_map"]
    assert {label: sorted(mapping[label]) for label in expected} == expected


def test_teaching_edges_and_highlights_follow_allowed_paths():
    for code, case in TEACHING.items():
        mol = Chem.MolFromSmiles(case["target_smiles"])
        dist = Chem.GetDistanceMatrix(mol)
        data = _map(code)
        assert all(data["signal_atom_map"].values()), code
        for s in case["spectrum"]["signals"]:
            label = s["label"]
            edges = data["coupling_edges"][label]
            assert set(data["coupled_atom_map"][label]) == {j for i, j in edges}, code
            for i, j in edges:
                assert dist[i, j] == 1 or (dist[i, j] == 2 and any(0 < k <= 3 for k in s["j_values_hz"])), code


@pytest.mark.parametrize(("experimental", "other_j", "expected"), [
    (False, [], True), (True, [], False), (True, [7.1], True),
])
def test_missing_j_only_allowed_between_adjacent_teaching_groups(experimental, other_j, expected):
    sigs = [
        dict(label="a", ppm=3.43, integration=2, coupled_to=["b"], j_values_hz=[7.1], experimental=experimental),
        dict(label="b", ppm=1.66, integration=3, coupled_to=["a"], j_values_hz=other_j, experimental=experimental),
    ]
    data = build_interactive_molecule_map("CCBr", sigs)
    assert bool(data["coupling_edges"]["a"]) == expected
    assert bool(data["coupling_edges"]["b"]) == expected


def test_four_bond_pair_does_not_move_methoxy_group_to_an_alkyl_position():
    # A supplied weak through-oxygen coupling cannot turn OMe into the terminal CH3.
    sigs = [
        dict(label="a", ppm=3.4, integration=3, coupled_to=["b"], j_values_hz=[2.1]),
        dict(label="b", ppm=3.6, integration=2, coupled_to=["a"], j_values_hz=[2.1]),
        dict(label="c", ppm=1.15, integration=3, coupled_to=[], j_values_hz=[]),
    ]
    data = build_interactive_molecule_map("COCC", sigs)
    assert data["signal_atom_map"] == {"a": [0], "b": [2], "c": [3]}


@pytest.mark.parametrize(("other_j", "expected"), [([2.9], True), ([3.1], False), ([], False)])
def test_teaching_four_bond_path_requires_a_shared_small_j(other_j, expected):
    sigs = [
        dict(label="a", ppm=4.0, integration=2, coupled_to=["b"], j_values_hz=[3.0]),
        dict(label="b", ppm=2.2, integration=3, coupled_to=["a"], j_values_hz=other_j),
    ]
    data = build_interactive_molecule_map("CC(=O)CBr", sigs)
    assert bool(data["coupling_edges"]["a"]) == expected
    assert bool(data["coupling_edges"]["b"]) == expected


@pytest.mark.parametrize(("target", "answer"), [
    ("c1ccc(C2CO2)cc1", "c1ccc([C@H]2CO2)cc1"),
    ("F[C@H](Cl)Br", "F[C@@H](Cl)Br"),
    ("C/C=C/C", "C/C=C\\C"),
])
def test_stereochemical_difference_does_not_claim_connectivity_is_wrong(target, answer):
    result = verify_structure(answer, target)
    assert result.formula_match and not result.is_exact_match
    assert "立体" in result.message and "连接方式/官能团位置" not in result.message
    assert "立体" not in verify_structure("CCC=O", "CC(=O)C").message


def test_stereo_only_mismatch_does_not_penalize_aromatic_connectivity():
    from fastapi.testclient import TestClient

    from app.database import SessionLocal
    from app.main import app
    from app.models import Case

    with TestClient(app) as client, SessionLocal() as db:
        sid = client.post("/api/students", json={"display_name": "立体化学诊断"}).json()["id"]
        # A flipped alkene remains an error even if absolute configuration is optional.
        case = db.query(Case).filter_by(code="ADV-090").one()
        wrong = case.target_smiles.replace("/C=C\\", "/C=C/")
        assert wrong != case.target_smiles
        result = client.post(f"/api/cases/{case.id}/submit", json={
            "student_id": sid, "submitted_smiles": wrong,
        }).json()
        assert not result["is_correct"] and result["target_smiles"] is None
        error, = result["errors"]
        assert error["knowledge_point_code"] == "stereochemical_nmr"
        assert "立体" in error["detail"] and "官能团连接" not in error["detail"]
        assert "对映体" not in error["detail"]
        assert {item["code"] for item in result["updated_mastery"]} == {"stereochemical_nmr"}
