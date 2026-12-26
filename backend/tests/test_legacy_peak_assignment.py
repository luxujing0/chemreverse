"""Ambiguous aza-aromatic shifts in the student-facing review map."""
import json
from pathlib import Path

from fastapi.testclient import TestClient

from rdkit import Chem

from app.chemistry.peak_assignment import reviewed_assignment
from app.chemistry.validator import build_interactive_molecule_map, plausible_hh_pair
from app.database import SessionLocal
from app.main import app
from app.models import Case
from app.retired_cases import RETIRED_CODES


def test_legacy_maps_match_the_exact_structure_order_and_do_not_force_long_range_lines():
    root = Path(__file__).resolve().parents[1] / "app" / "data"
    records = json.loads((root / "review_atom_maps.json").read_text(encoding="utf8"))
    cases = json.loads((root / "nmrexp_imported.json").read_text(encoding="utf8"))
    active = {
        c["code"]: c for c in cases
        if c["code"] not in RETIRED_CODES
        and (c["code"].startswith(("EXP-", "NMR-")) or c["code"] in records)
    }
    assert records.keys() <= active.keys()
    suppressed = set()
    for code, case in active.items():
        smiles = case["target_smiles"]
        mol = Chem.MolFromSmiles(smiles)
        signals = [dict(s, experimental=True) for s in case["spectrum"]["signals"]]
        data = build_interactive_molecule_map(smiles, signals, case_code=code)
        mapping = data["signal_atom_map"]
        if code in records:
            assert data["assignment_note"] and mapping == records[code]["atoms"], code
            assert reviewed_assignment(code, smiles + "C", signals) is None
            assert reviewed_assignment(code, smiles, signals[:-1]) is None
        for s in signals:
            label, js = s["label"], s["j_values_hz"]
            for other in signals:
                partner, other_js = other["label"], other["j_values_hz"]
                if label >= partner or partner not in s["coupled_to"]:
                    continue
                if not any(abs(a-b) <= 0.35 + 1e-9 for a in js for b in other_js):
                    continue
                if not any(plausible_hh_pair(mol, i, j, js, other_js) for i in mapping[label] for j in mapping[partner]):
                    suppressed.add((code, label, partner))
                    assert not any(j in mapping[partner] for i, j in data["coupling_edges"][label])
    # Two five-bond paths and a four-bond thiophene pair above 3 Hz.
    # Keep the source values, withhold the links and explain them in review.
    assert suppressed == {
        ("EXP-02", "H-a", "H-c"), ("NMR-018", "H-b", "H-c"), ("NMR-118", "H-a", "H-b"),
    }


def test_review_uses_stored_signals_only_after_solve_or_walkthrough():
    with TestClient(app) as client, SessionLocal() as db:
        student = client.post("/api/students", json={"display_name": "归属核对"}).json()
        sid = student["id"]
        ester = db.query(Case).filter_by(code="NMR-019").one()
        path = f"/api/cases/{ester.id}/molecule-map?student_id={sid}"
        assert client.get(path).status_code == 403
        answer = {"student_id": sid, "submitted_smiles": ester.target_smiles}
        assert client.post(f"/api/cases/{ester.id}/submit", json=answer).json()["is_correct"]
        assert client.get(path, headers={"X-Student-Token": ""}).status_code == 403
        data = client.get(path).json()
        assert data["signal_atom_map"]["H-e"] == [10]
        assert data["coupling_edges"]["H-a"] == [[9, 10]]
        assert "乙酯" in data["assignment_note"]

        ring = db.query(Case).filter_by(code="EXP-29").one()
        hint = {"student_id": sid, "case_id": ring.id, "hint_level": 4}
        assert client.post("/api/tutor/hint", json=hint).status_code == 200
        data = client.get(f"/api/cases/{ring.id}/molecule-map?student_id={sid}&theme=light").json()
        assert data["signal_atom_map"]["H-c"] == data["signal_atom_map"]["H-d"] == [11, 13]
        assert not data["coupling_edges"]["H-c"]


def _example():
    snapshot = Path(__file__).resolve().parents[1] / "app" / "data" / "nmrexp_imported.json"
    case = next(c for c in json.loads(snapshot.read_text(encoding="utf8")) if c["code"] == "EXP-06")
    # Match the review payload. It does not carry the text assignment or multiplicity.
    fields = ("label", "ppm", "integration", "j_values_hz", "coupled_to")
    signals = [{**{k: s[k] for k in fields}, "experimental": True} for s in case["spectrum"]["signals"]]
    return case["target_smiles"], signals


def test_pyridine_alpha_shift_tie_respects_the_resolved_vicinal_pair():
    smiles, signals = _example()
    data = build_interactive_molecule_map(smiles, signals)
    mapping = data["signal_atom_map"]
    assert mapping["H-a"] == [4]  # isolated CH next to the nitrogen
    assert mapping["H-b"] == [6] and mapping["H-c"] == [7]
    assert data["coupling_edges"]["H-b"] == [[6, 7]]
    assert data["coupling_edges"]["H-c"] == [[7, 6]]
    # Automatic pair generation must never feed back into atom assignment.
    unlinked = [dict(s, coupled_to=[]) for s in signals]
    assert build_interactive_molecule_map(smiles, unlinked)["signal_atom_map"] == mapping


def test_inferred_links_cannot_break_a_tie_without_matching_vicinal_j():
    smiles, signals = _example()
    no_j = [dict(s, j_values_hz=[]) for s in signals]
    baseline = build_interactive_molecule_map(smiles, no_j)["signal_atom_map"]
    for left, right in [([5.2], []), ([5.2], [4.8]), ([2.8], [2.8])]:
        signals[1]["j_values_hz"], signals[2]["j_values_hz"] = left, right
        data = build_interactive_molecule_map(smiles, signals)
        assert data["signal_atom_map"] == baseline
