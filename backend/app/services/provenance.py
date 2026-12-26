"""
Provenance display policy for experimental cases.

The stored data always keeps the full, traceable source (DOI / FairNMR500 id) unchanged.
What changes is only WHEN it is shown: a DOI or dataset id is a direct lookup key for the
answer, so it is withheld from the pre-solve views and revealed once the case is solved
(or the full Level-4 solution is opened).
"""
from __future__ import annotations

import re
from typing import Optional

from ..chemistry import validator
from ..models import Case
from .practice_stems import STEMS

# "DOI: 10.1021/ol101907k" (until whitespace, comma, middle dot or closing bracket)
_DOI_RE = re.compile(r"\s*(?:·\s*)?(?:文献来源\s*)?DOI:\s*10\.[^\s,，·)）]+")
_BARE_DOI_RE = re.compile(r"10\.\d{4,9}/[^\s,，·)）]+")
# "(fairnmr500_051)", "(ID: fairnmr500_051, CDCl3)", "fairnmr500_051"
_FAIR_PAREN_RE = re.compile(r"\s*[（(]\s*(?:ID:\s*)?fairnmr500_\d+\s*[)）]")
_FAIR_ID_RE = re.compile(r"(?:ID:\s*)?fairnmr500_\d+,?\s*")

HIDDEN_SOURCE_NOTE = "（文献 DOI / 数据集编号在解出本题或查看完整解析后显示）"


def is_experimental(case: Case) -> bool:
    return bool(case.spectrum is not None and case.spectrum.data_source_type == "experimental_nmrexp")


def redact_source_ids(text: Optional[str]) -> Optional[str]:
    if not text:
        return text
    out = _DOI_RE.sub("", text)
    out = _BARE_DOI_RE.sub("", out)
    out = _FAIR_PAREN_RE.sub("", out)
    out = _FAIR_ID_RE.sub("", out)
    # Tidy separators / empty brackets left behind
    out = re.sub(r"[（(]\s*[,，]?\s*[)）]", "", out)
    out = re.sub(r"\(\s*,\s*", "(", out)
    out = re.sub(r"(\s*·\s*){2,}", " · ", out)
    out = re.sub(r"\s*·\s*$", "", out)
    out = re.sub(r"：\s*·\s*", "：", out)
    return out.strip()


def practice_title(code: str, title: str) -> str:
    """The original teaching title sometimes states the answer to the reading check."""
    return STEMS[code][0] if code in STEMS else redact_source_ids(title)


def practice_subtitle(case) -> str:
    if case.code in STEMS:
        return f"Level {case.difficulty} · 教学模拟谱"
    return redact_source_ids(case.subtitle)


def _generic_note(case: Case) -> str:
    spec = case.spectrum
    freq = getattr(spec, "frequency_mhz", None) or case.frequency_mhz
    solvent = getattr(spec, "solvent", None) or case.solvent
    return f"教学模拟谱图（{freq} MHz, {solvent}），基于标准化学位移与偶合常数参考值构建。"


def public_case_texts(case: Case, revealed: bool) -> dict:
    """Title / subtitle / clues / source note as they may be shown to this student now."""
    from .spoiler_guard import case_spoilers  # local import: spoiler_guard pulls in RDKit

    note = case.spectrum.data_source_note if case.spectrum else None
    if revealed:
        return {
            "title": case.title,
            "subtitle": case.subtitle,
            "known_clues": case.known_clues or [],
            "data_source_note": note,
            "source_revealed": True,
        }
    if case.code in STEMS and not is_experimental(case):
        return {
            "title": practice_title(case.code, case.title),
            "subtitle": practice_subtitle(case),
            "known_clues": [STEMS[case.code][1]],
            "data_source_note": _generic_note(case),
            "source_revealed": True,
        }
    if not is_experimental(case):
        # Teaching notes often say which molecule the spectrum was built from
        # ("基于异丙基苯标准位移构建"); before the solve only a generic note is shown.
        if note and case_spoilers(note, case):
            note = _generic_note(case)
        return {
            "title": case.title,
            "subtitle": case.subtitle,
            "known_clues": case.known_clues or [],
            "data_source_note": note,
            "source_revealed": True,
        }
    return {
        "title": redact_source_ids(case.title),
        "subtitle": redact_source_ids(case.subtitle),
        "known_clues": [redact_source_ids(c) for c in (case.known_clues or [])],
        "data_source_note": f"{redact_source_ids(note)} {HIDDEN_SOURCE_NOTE}" if note else None,
        "source_revealed": False,
    }


def d2o_simulation_labels(case: Case) -> set[str] | None:
    """Return removable whole peaks, or None when the teaching overlay is unsupported."""
    # ADV assignments are inferred. NMR-140 explicitly leaves OH and vinyl H interchangeable.
    if case.code.startswith("ADV-") or case.code == "NMR-140" or not validator.RDKIT_AVAILABLE:
        return None
    mol = validator.Chem.MolFromSmiles(case.target_smiles)
    if mol is None:
        return None
    capacity = sum(a.GetTotalNumHs() for a in mol.GetAtoms() if a.GetSymbol() in {"N", "O", "S"})
    # A broad line alone is not evidence of exchange. CASE-20 and EXP-24 assign a
    # chelated phenolic OH in the aldehyde shift range, outside the usual categories.
    assigned = [
        s for s in case.spectrum.signals
        if s.shift_category in {"exchangeable_acid", "exchangeable_amine", "exchangeable_amide"}
        or (s.shift_category == "formate_aldehyde" and "OH" in s.assignment_fragment)
    ]
    # Do not remove an overlapping group, or imply that unassigned H cannot exchange.
    if sum(s.integration for s in assigned) != capacity:
        return None
    return {s.label for s in assigned}
