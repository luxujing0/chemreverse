"""Peak lists do not establish a spectrometer frequency, solvent, DOI or coupling assignment."""
import json
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.services.nmrexp_parser import parse_hnmr_string, validate_nmrexp_entry
from scripts import import_fairnmr500 as fair, import_nmrexp_large as large

TEXT = "3.44 (q, J = 7 Hz, 4H), 1.20 (t, J = 7 Hz, 6H)"
PEAKS = [
    {"delta_ppm": 3.44, "multiplicity": "q", "j_hz": [7], "n_hydrogens": 4},
    {"delta_ppm": 1.20, "multiplicity": "t", "j_hz": [7], "n_hydrogens": 6},
]


@pytest.mark.parametrize("data", [{"nmr_text": TEXT}, {"structured_peaks": PEAKS}])
def test_parser_preserves_observations_without_inventing_conditions_or_partners(data):
    result = TestClient(app).post("/api/chemistry/parse-nmrexp", json={"smiles": "CCOCC", **data})
    assert result.status_code == 200
    parsed = result.json()
    assert parsed["valid"] and parsed["parsed_h"] == 10
    assert parsed["solvent"] is None and parsed["frequency_mhz"] is None
    assert all(sig["j_values_hz"] == [7] and sig["coupled_to"] == [] for sig in parsed["signals"])
    explicit = validate_nmrexp_entry("CCOCC", **data, solvent="DMSO-d6", frequency_mhz=600)
    assert (explicit["solvent"], explicit["frequency_mhz"]) == ("DMSO-d6", 600)


@pytest.mark.parametrize("header,solvent,mhz", [
    ("1H NMR (500 MHz) δ ", "DMSO-d6", 500),
    ("1H NMR (CD3OD) δ ", "CD3OD", 600),
    ("1H NMR (400.13 MHz, CD3COCD3) δ ", "CD3COCD3", 400.13),
])
def test_header_overrides_only_supplied_fields(header, solvent, mhz):
    parsed = validate_nmrexp_entry("CCOCC", header + TEXT, solvent="DMSO-d6", frequency_mhz=600)
    assert (parsed["solvent"], parsed["frequency_mhz"]) == (solvent, mhz)


def test_d2o_exchange_comment_is_not_a_solvent_header():
    assert parse_hnmr_string("δ 3.1 (br s, 1H, D2O exchange)")["solvent"] is None


def _mock_row(monkeypatch, row):
    def respond(client, url):
        rows = [{"row": row}] if "offset=0&" in url else []
        return httpx.Response(200, request=httpx.Request("GET", url), json={"rows": rows})
    monkeypatch.setattr(httpx.Client, "get", respond)


def test_large_import_requires_a_doi_and_preserves_unknown_conditions(monkeypatch):
    row = {"NMR_type": "1H NMR", "SMILES": "CCOCC", "NMR_shift_text": TEXT}
    _mock_row(monkeypatch, row)
    assert large.stream_nmrexp_records(1, 10, 1) == []
    row["Filename"] = "10.1002_anie.201201409"
    rec, = large.stream_nmrexp_records(1, 10, 1)
    assert rec["frequency_mhz"] is None and rec["freq_short"] == "频率未注明"
    assert rec["solvent"] == "未注明"
    row.update(NMR_frequency="500.0 MHz", NMR_solvent="DMSO-d6")
    rec, = large.stream_nmrexp_records(1, 10, 1)
    assert rec["frequency_mhz"] == 500 and rec["solvent"] == "DMSO-d6"
    row["NMR_frequency"] = "400.13 MHz"
    assert large.stream_nmrexp_records(1, 10, 1) == []  # No integer conversion or decimal loss.


def test_fair_import_needs_verified_structure_and_peak_table(monkeypatch):
    row = {"gt_smiles": "CCOCC", "h_nmr_peaks": PEAKS}
    _mock_row(monkeypatch, row)
    assert fair.fetch_clean_fairnmr500() == []  # A page offset is not a record identifier.
    row["id"] = "fairnmr500_406"
    rec, = fair.fetch_clean_fairnmr500()
    assert rec["frequency_mhz"] is None and rec["solvent"] == "未注明"
    data = Path(__file__).resolve().parents[1] / "app" / "data" / "nmrexp_imported.json"
    case = next(c for c in json.loads(data.read_text(encoding="utf-8")) if c["code"] == "EXP-20")
    verified = dict(rec, canonical_smiles=case["target_smiles"], signals=case["spectrum"]["signals"], solvent="CDCl3")
    different = dict(verified, signals=[dict(s, ppm=s["ppm"] + 0.02) for s in verified["signals"]])
    match, = fair._verified_records([rec, different, verified])
    assert match["frequency_mhz"] == 300 and match["doi"] == "10.1039/d3qo00599b"


def test_advanced_import_rejects_ambiguous_metadata_and_keeps_inferred_links_private():
    from scripts import import_nmrexp_advanced as advanced

    assert advanced._extract_frequency("400.13 MHz", TEXT) is None
    assert advanced._extract_frequency(400.13, TEXT) is None
    assert advanced._extract_frequency(None, "1H NMR (400 MHz, CDCl3) " + TEXT) == 400
    assert advanced._normalize_solvent("", "3.2 (br s, 1H, D2O exchange)") is None
    assert advanced._normalize_solvent("CDCl3/DMSO-d6", TEXT) is None
    assert advanced._normalize_solvent("CDCl3", TEXT) == "CDCl3"
    peak = {"label": "H-a", "coupled_to": ["H-b"], "ppm": 3.44, "integration": 4, "multiplicity": "q"}
    hints = advanced._build_hints("C4H10O", 0, [peak], "CCOCC", "10.1000/example")
    for level in ("1", "2", "3"):
        assert not any(token in hints[level] for token in ("↔", "H-b", "CCOCC", "10.1000/"))
