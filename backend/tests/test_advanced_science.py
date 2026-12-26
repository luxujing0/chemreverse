"""NMRexp ml_ready/train source corrections and molecule-map regression gates."""
import json
from collections import Counter
from pathlib import Path

from rdkit import Chem

from app.chemistry.validator import build_interactive_molecule_map, plausible_hh_pair, _estimate_atom_shift_score
from app.retired_cases import RETIRED_CODES
from app.seed_data import CASES_SEED, KNOWLEDGE_POINTS_SEED
from app.services.nmrexp_parser import parse_hnmr_string
from scripts.audit_nmrexp_assignments import audit_case

DATA = Path(__file__).resolve().parents[1] / "app" / "data"
CASES = {c["code"]: c for c in json.loads((DATA / "nmrexp_imported.json").read_text(encoding="utf8"))}


def test_active_case_topics_and_future_imports_use_the_learning_catalog():
    from scripts.import_nmrexp_advanced import _infer_kps

    catalog = {kp["code"] for kp in KNOWLEDGE_POINTS_SEED}
    for case in [*CASES_SEED, *CASES.values()]:
        if case["code"] not in RETIRED_CODES:
            topics = case["knowledge_point_codes"]
            assert topics and set(topics) <= catalog, case["code"]
    assert "stereochemical_nmr" in _infer_kps([], 0, has_chiral=True)


def test_source_corrections():
    assert {"ADV-010", "ADV-107", "ADV-519", "ADV-675"} <= RETIRED_CODES
    for code, text, expected in [
        ("ADV-178", "6.72 (d, J = 3.2 Hz，1H)", [3.2]),  # 13118
        ("ADV-719", "7.58 (dt, 2H, J = 8.7 Hz, J = 8.7 Hz, 2.1 Hz)", [8.7, 2.1]),  # 15557
    ]:
        raw, = parse_hnmr_string(text)["signals"]
        assert list(dict.fromkeys(raw["j_values_hz"])) == expected
        stored, = [s for s in CASES[code]["spectrum"]["signals"] if s["ppm"] == raw["ppm"]]
        assert stored["j_values_hz"] == expected
        assert stored["multiplicity"] == raw["multiplicity"]


def test_active_experimental_audit_and_displayed_edges():
    for case in [*CASES_SEED, *CASES.values()]:
        code = case["code"]
        if code in RETIRED_CODES:
            continue
        assert not audit_case(case), code
        if case["spectrum"]["data_source_type"] != "experimental_nmrexp":
            continue
        sigs = [dict(s, experimental=True) for s in case["spectrum"]["signals"]]
        data = build_interactive_molecule_map(case["target_smiles"], sigs, case_code=code)
        mapping = data["signal_atom_map"]
        assert all(mapping.values()), code
        inventory = {a["atom_idx"]: a["num_h"] for a in data["atoms"]}
        uses = Counter(i for group in mapping.values() for i in group)
        assert uses.keys() == inventory.keys(), code
        assert all(n == 1 or n == inventory[i] == 2 for i, n in uses.items()), code
        for s in sigs:
            assert sum(inventory[i] // uses[i] for i in mapping[s["label"]]) == s["integration"], code
        if not code.startswith("ADV-"):
            continue
        dist = Chem.GetDistanceMatrix(Chem.MolFromSmiles(case["target_smiles"]))
        for sig in sigs:
            label = sig["label"]
            for partner in sig["coupled_to"]:
                other = next(s for s in sigs if s["label"] == partner)
                assert any(
                    abs(x-y) <= 0.35000001 and (dist[i,j] <= 1 or (dist[i,j] == 2 and max(x,y) <= 3))
                    for x in sig["j_values_hz"] for y in other["j_values_hz"]
                    for i in mapping[label] for j in mapping[partner]
                ), (code, label, partner)
            for i, j in data["coupling_edges"][label]:
                assert i != j and dist[i,j] <= 2, code


def test_topology_and_ring_substitution():
    mol = Chem.MolFromSmiles("CCCCC")
    assert plausible_hh_pair(mol, 1, 1, [14], [14])
    assert plausible_hh_pair(mol, 0, 1, [7], [7.35])
    assert not plausible_hh_pair(mol, 0, 1, [7], [7.4])
    assert plausible_hh_pair(mol, 0, 2, [3], [2.9])
    assert not plausible_hh_pair(mol, 0, 2, [3], [3.1])
    assert not plausible_hh_pair(mol, 0, 3, [2], [2])
    pyridine = Chem.MolFromSmiles("n1ccccc1")
    alpha, beta, para = [_estimate_atom_shift_score(pyridine.GetAtomWithIdx(i)) for i in (1, 2, 3)]
    assert alpha > para > beta


def _experimental_map(code):
    case = CASES[code]
    sigs = [dict(s, experimental=True) for s in case["spectrum"]["signals"]]
    return build_interactive_molecule_map(case["target_smiles"], sigs)["signal_atom_map"]


def test_downfield_overlap_does_not_steal_methyl_groups():
    # The 7.38 ppm envelope (3H) is not the methyl of the N-methylamide.
    mapping = _experimental_map("ADV-259")
    assert mapping["H-g"] == [0]
    assert set(mapping["H-h"] + mapping["H-i"]) == {7, 17}
    assert not {0, 7, 17}.intersection(mapping["H-b"])
    assert mapping["H-f"] == [1]  # isolated 5.94 ppm peak vs 16.4 Hz alkene
    assert _experimental_map("ADV-665")["H-g"] == [0]


def test_resolved_large_j_alkene_pair_and_overlap():
    for code, labels, atoms in [
        ("ADV-046", ("H-a", "H-e"), {4, 5}),
        ("ADV-271", ("H-d", "H-e"), {11, 12}),
    ]:
        mapping = _experimental_map(code)
        assert {mapping[label][0] for label in labels} == atoms
    # The single NH cannot account for the six-proton aromatic envelope.
    mapping = _experimental_map("ADV-267")
    assert 1 not in mapping["H-a"] and mapping["H-d"] == [1]


def test_formamide_formyl_proton_is_not_described_as_an_aldehyde():
    for code in ("ADV-089", "ADV-090"):
        formyl, = [s for s in CASES[code]["spectrum"]["signals"] if s["assignment_fragment"] == "-CHO"]
        assert "甲酰胺" in formyl["chemical_environment"] and "醛基" not in formyl["chemical_environment"]


def test_adv090_vinyl_pair_is_distinct_from_the_aromatic_abx_pattern():
    case = CASES["ADV-090"]
    sigs = {s["label"]: dict(s, experimental=True) for s in case["spectrum"]["signals"]}
    review = build_interactive_molecule_map(case["target_smiles"], list(sigs.values()), case_code=case["code"])
    mapping = review["signal_atom_map"]
    # NMRexp train row 8492. The atom indices and partners are teaching inferences.
    assert [sigs[k]["ppm"] for k in ("H-f", "H-g", "H-h")] == [6.45, 5.74, 4.26]
    assert sigs["H-f"]["j_values_hz"] == [11.0]
    assert sigs["H-g"]["j_values_hz"] == [11.0, 10.1]
    assert sigs["H-h"]["j_values_hz"] == [10.1, 6.4, 6.4]
    assert [mapping[k] for k in ("H-f", "H-g", "H-h", "H-i", "H-k")] == [[6], [7], [8], [9], [9]]
    assert [mapping[k] for k in ("H-c", "H-d", "H-e")] == [[26], [4], [3]]
    assert all(sigs[k]["shift_category"] == "aromatic" for k in ("H-c", "H-d", "H-e"))
    assert all(sigs[k]["shift_category"] == "alkene" for k in ("H-f", "H-g"))
    assert sigs["H-e"]["coupled_to"] == ["H-c", "H-d"]
    assert sigs["H-g"]["coupled_to"] == ["H-f", "H-h"]
    assert sigs["H-h"]["coupled_to"] == ["H-g", "H-i", "H-k"]
    assert review["coupling_edges"]["H-f"] == [[6, 7]]
    assert mapping["H-m"] == [19, 20, 21]  # all three methyls of the tert-butyl group
    assert "教学推断" in review["assignment_note"]


def test_mixed_envelope_lists_both_environments_without_grading_one_as_the_answer():
    from scripts.finalize_advanced_pack import describe_atom_and_category

    mol = Chem.MolFromSmiles("C=Cc1ccccc1")
    env, fragment, category = describe_atom_and_category(mol, [1, 3], 6.92, "m")
    assert category == "overlap"
    assert "重叠" in env and "芳香环" in env and "烯烃" in env
    assert "Ar-H" in fragment and "C=C-H" in fragment
