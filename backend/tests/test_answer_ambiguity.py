"""The offline screen must distinguish direct conflicts from weak hints."""
import json
from copy import deepcopy

import pytest
from rdkit import Chem

from app.retired_cases import RETIRED_CODES
from app.seed_data import CASES_SEED
from scripts import audit_answer_ambiguity as audit

EXAMPLES = {
    c["code"]: c for c in CASES_SEED + json.loads((audit.DATA / "nmrexp_imported.json").read_text(encoding="utf8"))
}
PAIRS = json.loads((audit.DATA / "paired_carbon.json").read_text(encoding="utf8"))["cases"]


def test_committed_audit_is_current_and_benchmarks_only_rank_the_supplied_options():
    report = audit.current_report()
    assert report == json.loads(audit.OUTPUT.read_text(encoding="utf8"))
    assert not RETIRED_CODES.intersection(report["review"])
    assert report["summary"]["active"] == len(set(EXAMPLES) - RETIRED_CODES)
    assert report["summary"]["paired_13c"] == len(PAIRS)
    assert "ADV-033" in report["blind_excluded_codes"]
    assert "unassigned_center" in report["review"]["CASE-25"]
    assert "ez_no_vicinal_hh" in report["review"]["ADV-655"]
    assert "candidate_stereo" in report["review"]["CASE-17"]
    assert "opt_mp" in report["teaching_integral_matches"]["CASE-07"]
    assert {"CASE-25", "ADV-655", "EXP-23"} <= set(report["blind_excluded_codes"])
    assert not {"CASE-07", "CASE-17"}.intersection(report["blind_excluded_codes"])

    candidates = {item["code"]: item for item in report["benchmark_candidates"]}
    assert "ADV-001" not in candidates  # two options have 19 carbon classes
    assert candidates["ADV-014"]["observed_13c"] == 11
    for code, item in candidates.items():
        case = EXAMPLES[code]
        assert code not in report["review"]
        assert item["observed_13c"] == len(PAIRS[code]["shifts_ppm"])
        counts = item["option_13c_environments"]
        matching = [o["smiles"] for o in case["candidate_options"] if counts[o["id"]] == item["observed_13c"]]
        assert len(matching) == 1
        assert Chem.CanonSmiles(matching[0]) == Chem.CanonSmiles(case["target_smiles"])


def test_mirror_screen_respects_meso_symmetry_and_double_bonds():
    assert "mirror_ambiguity" in audit._stereo_flags(Chem.MolFromSmiles("C[C@H](O)F"), "CDCl3")
    assert "mirror_ambiguity" not in audit._stereo_flags(Chem.MolFromSmiles("C[C@H](O)[C@H](O)C"), "CDCl3")
    assert "mirror_ambiguity" not in audit._stereo_flags(Chem.MolFromSmiles("C[C@H](O)F"), "未注明")
    assert not audit._stereo_flags(Chem.MolFromSmiles("C/C=C/C"), "CDCl3")


def test_blind_requires_a_defined_double_bond_and_independent_splitting_evidence():
    # ADV-046 has a 15.7 Hz pair but no reference geometry. ADV-263 requires E
    # with no corresponding J, and NMR-048 merges both alkene H into one m.
    codes = ["ADV-046", "ADV-263", "NMR-048", "CASE-17", "CASE-19", "EXP-16"]
    report = audit.build_report([EXAMPLES[code] for code in codes], {})
    assert report["blind_excluded_codes"] == ["ADV-046", "ADV-263", "NMR-048"]
    assert "unassigned_double_bond" in report["review"]["ADV-046"]
    assert "ez_unverified" in report["review"]["ADV-263"]
    assert not audit._stereo_flags(Chem.MolFromSmiles("C=CCC"), "CDCl3")
    # A generic m is drawn as a single envelope in blind mode. Even an
    # accompanying printed J is unavailable to a student in that mode.
    hidden = deepcopy(EXAMPLES["CASE-19"])
    hidden["spectrum"]["signals"][0]["multiplicity"] = "m"
    assert "ez_unverified" in audit.build_report([hidden], {})["review"]["CASE-19"]
    teaching = deepcopy(EXAMPLES["CASE-17"])
    for s in teaching["spectrum"]["signals"]:
        if s["label"] == "H-d":
            s["j_values_hz"] = [9.4, 7.7]
    assert "ez_unverified" in audit.build_report([teaching], {})["review"]["CASE-17"]


def test_equivalent_options_are_not_an_extra_blind_solution():
    case = deepcopy(EXAMPLES["CASE-01"])
    case["candidate_options"].append({"id": "same", "smiles": "O=C(C)C"})
    report = audit.build_report([case], {})
    assert {"candidate_duplicate", "candidate_target_count"} <= set(report["review"]["CASE-01"])
    assert not report["blind_excluded_codes"]


def _artificial_collision():
    # A copied table with a different structure simulates a source mix-up. The
    # fixture is never persisted or used as another experimental measurement.
    original = EXAMPLES["ADV-001"]
    other = deepcopy(original)
    other["code"] = "TEST"
    other["target_smiles"] = next(o["smiles"] for o in original["candidate_options"] if o["id"] == "opt_c")
    other["spectrum"]["signals"].reverse()
    for peak in other["spectrum"]["signals"]:
        peak["j_values_hz"].reverse()
    return original, other


def test_same_h_table_stays_unsafe_for_blind_even_if_carbon_tables_differ():
    first, second = _artificial_collision()
    pair = PAIRS[first["code"]]
    other_pair = dict(pair, source_smiles=second["target_smiles"])
    paired = {first["code"]: pair, second["code"]: other_pair}
    codes = ["ADV-001", "TEST"]
    report = audit.build_report([first, second], paired)
    assert report["blind_excluded_codes"] == codes
    assert report["collisions"]["same_experimental_hc"] == [codes]
    other_pair["shifts_ppm"] = [x + 0.01 for x in pair["shifts_ppm"]]
    report = audit.build_report([second, first], paired)
    assert report["collisions"]["same_experimental_hc"] == []
    assert report["collisions"]["same_experimental_h"] == [codes]
    assert report["blind_excluded_codes"] == codes


@pytest.mark.parametrize("difference", ["source", "solvent", "field", "unknown", "ppm", "J", "same_structure"])
def test_weak_evidence_and_same_structure_are_not_conflicts(difference):
    first, second = _artificial_collision()
    spec = second["spectrum"]
    if difference == "source":
        spec["data_source_type"] = audit.SIMULATED
    elif difference == "solvent":
        second["solvent"] = spec["solvent"] = "C6D6"
    elif difference == "field":
        second["frequency_mhz"] = spec["frequency_mhz"] = 300
    elif difference == "unknown":
        spec["data_source_note"] = "频率未注明"
    elif difference == "ppm":
        spec["signals"][0]["ppm"] += 0.01
    elif difference == "J":
        spec["signals"][0]["j_values_hz"].append(0.1)
    else:
        mol = Chem.MolFromSmiles(first["target_smiles"])
        second["target_smiles"] = Chem.MolToSmiles(mol, rootedAtAtom=3, canonical=False)
    report = audit.build_report([first, second], {})
    assert report["blind_excluded_codes"] == (["TEST"] if difference == "unknown" else [])
    assert not report["collisions"]["same_experimental_h"]


def test_conflicting_formula_and_impossible_integrations_are_not_blind_tasks():
    wrong_formula = deepcopy(EXAMPLES["CASE-01"])
    wrong_formula["formula"] = "C2H6O"
    wrong_count = deepcopy(EXAMPLES["CASE-02"])
    wrong_count["spectrum"]["signals"][0]["integration"] = 2
    report = audit.build_report([wrong_formula, wrong_count, EXAMPLES["ADV-519"]], {})
    assert report["blind_excluded_codes"] == ["CASE-01", "CASE-02"]
    assert "formula_conflict" in report["review"]["CASE-01"]
    assert "integration_conflict" in report["review"]["CASE-02"]


def test_carbon_benchmark_rejects_broken_source_links():
    pair = dict(PAIRS["ADV-014"], source_smiles="CO")
    with pytest.raises(ValueError, match="carbon pair"):
        audit.build_report([EXAMPLES["ADV-014"]], {"ADV-014": pair})
