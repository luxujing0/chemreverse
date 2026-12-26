"""Read-only NMRexp ¹³C peak lists. Keep source identifiers behind the normal reveal gate."""
from __future__ import annotations

import json
from pathlib import Path

from ..models import Case

_PATH = Path(__file__).resolve().parents[1] / "data" / "paired_carbon.json"
_PAIRS = json.loads(_PATH.read_text(encoding="utf-8"))["cases"]


def has_carbon(code: str, data_source_type: str, solvent: str, frequency_mhz: int | None) -> bool:
    pair = _PAIRS.get(code)
    return bool(
        pair and data_source_type == "experimental_nmrexp"
        and pair["solvent"] == solvent and pair["proton_frequency_mhz"] == frequency_mhz
    )


def carbon_spectrum(case: Case, *, revealed: bool) -> dict | None:
    if not case.spectrum or not has_carbon(
        case.code, case.spectrum.data_source_type, case.solvent, case.frequency_mhz
    ):
        return None
    pair = _PAIRS[case.code]
    if pair["doi"] not in case.spectrum.data_source_note:
        return None
    public = {
        "nucleus": "13C",
        "data_source_type": "experimental_nmrexp",
        "solvent": pair["solvent"],
        "frequency_mhz": pair["frequency_mhz"],
        "shifts_ppm": pair["shifts_ppm"],
    }
    if revealed:
        public["doi"] = pair["doi"]
    return public
