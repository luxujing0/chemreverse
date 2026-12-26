"""NMRexp ml_ready/train source corrections and molecule-map regression gates."""
import json
from pathlib import Path

from rdkit import Chem

from app.chemistry.validator import build_interactive_molecule_map, plausible_hh_pair, _estimate_atom_shift_score
from app.retired_cases import RETIRED_CODES
from app.services.nmrexp_parser import parse_hnmr_string
from scripts.audit_nmrexp_assignments import audit_case

DATA = Path(__file__).resolve().parents[1] / "app" / "data"
CASES = {c["code"]: c for c in json.loads((DATA / "nmrexp_imported.json").read_text(encoding="utf8"))}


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
    for code, case in CASES.items():
        if code in RETIRED_CODES:
            continue
        assert not audit_case(case), code
        if not code.startswith("ADV-"):
            continue
        sigs = [dict(s, experimental=True) for s in case["spectrum"]["signals"]]
        data = build_interactive_molecule_map(case["target_smiles"], sigs)
        mapping = data["signal_atom_map"]
        assert all(mapping.values()), code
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
