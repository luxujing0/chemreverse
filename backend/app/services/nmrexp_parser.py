"""
NMRexp Experimental ¹H NMR String Parser & RDKit Quality Gate.
Supports both:
1. Standard literature ¹H NMR text strings, e.g.:
   "1H NMR (400 MHz, CDCl3) δ 7.83 (d, J = 8.8 Hz, 2H), 7.00 (d, J = 8.8 Hz, 2H), 3.88 (s, 3H)"
2. Structured NMRexp / FairNMR500 peak-list records.

Every imported record passes RDKit SMILES canonicalization, molecular formula & IHD calculation,
and strict H-integration conservation verification.
"""
from __future__ import annotations

import re
from typing import Any, Optional

from ..chemistry.validator import (
    RDKIT_AVAILABLE,
    calculate_ihd,
    canonicalize_smiles,
    get_molecular_formula,
)

MULTIPLICITY_ZH_MAP = {
    "s": "单峰 (singlet)",
    "br s": "宽单峰 (broad singlet)",
    "d": "二重峰 (doublet)",
    "t": "三重峰 (triplet)",
    "q": "四重峰 (quartet)",
    "quint": "五重峰 (quintet)",
    "sext": "六重峰 (sextet)",
    "sept": "七重峰 (septet)",
    "dd": "双二重峰 (doublet of doublets)",
    "dt": "双三重峰 (doublet of triplets)",
    "td": "三二重峰 (triplet of doublets)",
    "ddd": "双双二重峰 (ddd)",
    "m": "多重峰 (multiplet)",
}


_BROAD_SINGLET = re.compile(r"\b(?:br\.?\s*s|bs)\b\.?", re.I)
# Keep the pre-review convention in sync with frontend/src/utils/multiplicity.ts.
FOLDED_MULTIPLETS = {"p", "quint", "sext", "sept", "oct", "nonet", "dt", "td", "ddd", "dq", "qd"}


def fold_peak_text(text: str) -> str:
    """Only mask labels in peak tables, leaving general lessons about splitting intact."""
    return re.sub(
        r"(?<=H, )([a-z]+)(?=\))",
        lambda m: "m" if m[1] in FOLDED_MULTIPLETS else m[1],
        text,
    )


def is_broad_singlet(token: str) -> bool:
    return _BROAD_SINGLET.fullmatch(token.strip()) is not None


def format_signal_short(signal: dict) -> str:
    """Keep the 's' line count while preserving broadening in the peak table."""
    mult = signal["multiplicity"]
    if mult == "s" and "宽单峰" in signal.get("multiplicity_zh", ""):
        mult = "br s"
    return f"δ {signal['ppm']:.2f} ({signal['integration']}H, {mult})"


def _extract_h_count(formula: str) -> int:
    m = re.search(r"H(\d*)", formula or "")
    if not m:
        return 0
    return int(m.group(1)) if m.group(1) else 1


_J_TOKEN = re.compile(
    r"^(?:\d?J\s*(?:\([^)]*\)|[A-Za-z0-9-]*)\s*=\s*)?(\d+(?:\.\d+)?)\s*(?:Hz)?$",
    flags=re.IGNORECASE,
)


def _parse_j_values(inside: str) -> list[float]:
    """All coupling constants of one peak, in the order the source lists them.

    Literature strings write several J values in different ways:
    ``J = 8.9, 2.3 Hz``, ``J = 7.5 Hz, 1.6 Hz``, ``J = 5.0, J = 2.9 Hz`` and ``3J = 6.04 Hz``.
    The J list starts at the first ``J =`` and runs over the following
    comma-separated numbers; it ends at the first token that is not a J value
    (for example the integration ``1H`` or a label such as ``OCH2``).
    """
    # Drop commas inside labels such as J(H,F) so they do not split the list.
    text = re.sub(r"\(([^)]*)\)", lambda m: "(" + m.group(1).replace(",", "") + ")", inside)
    start = re.search(r"(?<![A-Za-z])\d?J(?:\s*\([^)]*\)|[A-Za-z0-9-]*)\s*=", text, flags=re.IGNORECASE)
    if not start:
        return []
    tail = re.sub(r"\s+and\s+", ", ", text[start.start():], flags=re.IGNORECASE)
    values: list[float] = []
    for token in tail.split(","):
        m = _J_TOKEN.match(token.strip())
        if not m:
            break
        values.append(round(float(m.group(1)), 1))
    return values


def _infer_shift_category(ppm: float, multiplicity: str) -> str:
    if ppm >= 10.3:
        return "exchangeable_acid"
    if ppm >= 8.9:
        return "formate_aldehyde"
    if ppm >= 6.4:
        return "aromatic"
    if ppm >= 4.7:
        return "alkene"
    if ppm >= 3.2:
        return "alpha_oxygen"
    if ppm >= 2.0:
        return "alpha_carbonyl"
    return "aliphatic"


def parse_hnmr_string(nmr_text: str) -> dict[str, Any]:
    """
    Parse a standard experimental ¹H NMR literature string into structured metadata + signals.
    """
    text = nmr_text.strip().replace("，", ",")

    # Match peak tokens like: 7.83 (d, J = 8.8 Hz, 2H) or 7.45-7.32 (m, 5H)
    peak_pattern = re.compile(
        r"(\d+(?:\.\d+)?)\s*(?:[-–—]\s*(\d+(?:\.\d+)?))?\s*\(([^)]+)\)"
    )

    # Exchange annotations such as "D2O exchange" in individual peaks are not solvents.
    first_peak = peak_pattern.search(text)
    header = text[:first_peak.start()] if first_peak else text
    freq_match = re.search(r"(?<![\d.])(\d{2,4}(?:\.\d+)?)\s*MHz\b", header, re.IGNORECASE)
    frequency_mhz = float(freq_match.group(1)) if freq_match else None
    solvent_match = re.search(
        r"\b(CDCl3|DMSO-d6|CD3OD|D2O|C6D6|CD2Cl2|Acetone-d6|CD3COCD3|CD3CN)\b",
        header,
        re.IGNORECASE,
    )
    solvent = solvent_match.group(1) if solvent_match else None

    signals: list[dict[str, Any]] = []
    for idx, match in enumerate(peak_pattern.finditer(text)):
        p1 = float(match.group(1))
        p2 = float(match.group(2)) if match.group(2) else None
        ppm = round((p1 + p2) / 2.0, 2) if p2 is not None else round(p1, 2)
        inside = match.group(3).strip()

        # Integration (e.g., 2H, 3 H)
        h_match = re.search(r"(\d+(?:\.\d+)?)\s*H\b", inside, flags=re.IGNORECASE)
        integration = int(round(float(h_match.group(1)))) if h_match else 1

        # Coupling constants (e.g., J = 8.8 Hz or J = 16.0, 7.7 Hz)
        j_values = _parse_j_values(inside)

        # Multiplicity token (first non-J, non-H token)
        mult_raw = "m"
        # Sources put the multiplicity either before or after the integral.
        tokens = _BROAD_SINGLET.sub("br s", inside)
        first_part = tokens.split(",")[0].strip().lower()
        if first_part in MULTIPLICITY_ZH_MAP:
            mult_raw = "s" if first_part == "br s" else first_part
            mult_zh = MULTIPLICITY_ZH_MAP[first_part]
        else:
            m_tok = re.search(
                r"\b(br\s*s|dd|dt|td|ddd|sept|sext|quint|s|d|t|q|m)\b",
                tokens,
                flags=re.IGNORECASE,
            )
            if m_tok:
                tok = re.sub(r"\s+", " ", m_tok.group(1).lower())
                mult_raw = "s" if tok == "br s" else tok
                mult_zh = MULTIPLICITY_ZH_MAP.get(tok, f"多重峰 ({tok})")
            else:
                mult_zh = MULTIPLICITY_ZH_MAP["m"]

        signals.append(
            {
                "label": f"H-{chr(ord('a') + idx)}",
                "ppm": ppm,
                "integration": max(1, integration),
                "multiplicity": mult_raw,
                "multiplicity_zh": mult_zh,
                "j_values_hz": j_values,
                "coupled_to": [],
                "shift_category": _infer_shift_category(ppm, mult_raw),
            }
        )

    # Sort descending by ppm and re-label H-a, H-b, ...
    signals.sort(key=lambda s: s["ppm"], reverse=True)
    for idx, sig in enumerate(signals):
        sig["label"] = f"H-{chr(ord('a') + idx)}"

    # A similar J alone does not identify coupling partners. Curate them separately.
    return {
        "frequency_mhz": frequency_mhz,
        "solvent": solvent,
        "signals": signals,
    }


def validate_nmrexp_entry(
    smiles: str,
    nmr_text: Optional[str] = None,
    structured_peaks: Optional[list[dict[str, Any]]] = None,
    solvent: Optional[str] = None,
    frequency_mhz: Optional[float] = None,
    source_id: str = "NMRexp",
) -> dict[str, Any]:
    """
    Validate an experimental NMRexp entry (either string or structured peaks) with RDKit.
    """
    canon = canonicalize_smiles(smiles)
    if not canon:
        return {"valid": False, "reason": "SMILES 无法通过 RDKit 化学结构校验"}

    formula = get_molecular_formula(canon) or ""
    ihd = calculate_ihd(canon) or 0.0
    expected_h = _extract_h_count(formula)

    solvent = (solvent or "").strip()
    if solvent.lower() in ("", "not_known", "unknown", "none", "n/a"):
        solvent = None
    if nmr_text:
        parsed = parse_hnmr_string(nmr_text)
        signals = parsed["signals"]
        solvent = parsed["solvent"] or solvent
        frequency_mhz = parsed["frequency_mhz"] or frequency_mhz
    elif structured_peaks:
        signals = []
        sorted_peaks = sorted(
            structured_peaks, key=lambda p: float(p.get("delta_ppm", 0.0)), reverse=True
        )
        for idx, p in enumerate(sorted_peaks):
            ppm = round(float(p.get("delta_ppm", 0.0)), 2)
            mult = str(p.get("multiplicity", "m")).strip().lower()
            if is_broad_singlet(mult):
                mult = "br s"
            mult_norm = "s" if mult == "br s" else mult
            j_vals = [round(float(x), 1) for x in (p.get("j_hz") or [])]
            nh = max(1, int(round(float(p.get("n_hydrogens", 1)))))
            signals.append(
                {
                    "label": f"H-{chr(ord('a') + idx)}",
                    "ppm": ppm,
                    "integration": nh,
                    "multiplicity": mult_norm,
                    "multiplicity_zh": MULTIPLICITY_ZH_MAP.get(mult, f"多重峰 ({mult})"),
                    "j_values_hz": j_vals,
                    "coupled_to": [],
                    "shift_category": _infer_shift_category(ppm, mult_norm),
                }
            )
    else:
        return {"valid": False, "reason": "未提供 ¹H NMR 字符串或峰列表"}

    total_h = sum(s["integration"] for s in signals)
    h_balanced = (total_h == expected_h) if expected_h > 0 else False

    return {
        "valid": bool(signals) and h_balanced,
        "rdkit_available": RDKIT_AVAILABLE,
        "source_id": source_id,
        "canonical_smiles": canon,
        "formula": formula,
        "degree_of_unsaturation": ihd,
        "expected_h": expected_h,
        "parsed_h": total_h,
        "h_balanced": h_balanced,
        "solvent": solvent,
        "frequency_mhz": frequency_mhz,
        "signals": signals,
        "reason": "RDKit 分子式与总氢积分校验通过"
        if (signals and h_balanced)
        else f"总氢积分不匹配：谱图积分和 {total_h}H ≠ 分子式 {formula} ({expected_h}H)",
    }
