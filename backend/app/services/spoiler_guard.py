"""
Deterministic spoiler guard for AI tutor output.

The LLM is *asked* not to reveal the target molecule on hint levels 1–3 and on
wrong-answer feedback, but a prompt is not a guarantee.  Every LLM reply that
must stay spoiler-free passes through ``find_spoilers`` before it reaches the
student: the target's names are matched literally and every SMILES-looking
token is canonicalised with RDKit and compared with the target structure.
If anything matches, the reply is replaced by the curated rule-based text.
"""
from __future__ import annotations

import re
from typing import Iterable, Optional

from ..chemistry.validator import canonicalize_smiles
from .nmrexp_parser import fold_peak_text

try:  # RDKit is a hard dependency of the backend, but keep import errors local.
    from rdkit import RDLogger

    RDLogger.DisableLog("rdApp.*")
except Exception:  # pragma: no cover
    pass

# Names too generic to treat as a spoiler on their own.
_GENERIC_NAMES = {"", "候选结构", "未知化合物", "unknown", "target"}

# Runs of characters that can make up a SMILES string.
_SMILES_TOKEN = re.compile(r"[A-Za-z0-9@+\-\[\]\(\)=#$/\\%.:]{2,}")
# A token must contain at least one organic-subset atom symbol or a bracket atom.
_HAS_ATOM = re.compile(r"(Cl|Br|[BCNOSPFI]|[cnops]|\[)")
# Match the inline markup rendered by frontend/src/utils/richText.tsx.
_INLINE = re.compile(r"\*\*([^*\n]+)\*\*|`([^`\n]+)`")
_SMILES_LABEL = re.compile(r"(?<![A-Za-z])SMILES\s*[:=：]\s*", re.I)
_PAIR_ARROW = re.compile(r"[↔⇄⇆⇋⇌⇔⟷⟺]|<\s*[-=]+\s*>")
_SIGNAL = re.compile(r"(?<![a-z])H\s*[-‐‑–−]\s*([a-z]+)(?![a-z])", re.I)
_COUPLING = re.compile(r"[偶耦]合(?!\s*常数)|\bcoupl(?:e[sd]?|ing(?!\s+constants?))\b", re.I)
SAFE_GUIDANCE = "请先核对分子式和总积分，再比较不同氢环境的化学位移与裂分。"


# Placeholder names of experimental cases ("实验分子 C5H10OS (fairnmr500_051)") and
# dataset ids are not molecule names; source ids are handled by provenance redaction.
_PLACEHOLDER_NAME = re.compile(r"^实验分子")
_SOURCE_ID = re.compile(r"fairnmr\d*_\d+|^10\.\d{4,9}/", re.IGNORECASE)


def _name_variants(name: str) -> set[str]:
    name = (name or "").strip()
    if name.lower() in _GENERIC_NAMES or _PLACEHOLDER_NAME.search(name):
        return set()
    variants = {name}
    # "丁酮 (2-丁酮)" / "叔丁基甲基醚 (MTBE)": the base name and each alias count.
    # Only a parenthetical preceded by a space or written with full-width brackets is an
    # alias; brackets inside a SMILES-style name such as "CC(Cl)C" are not.
    alias_re = r"(?:\s+\(([^()]+)\)|（([^（）]+)）)"
    base = re.sub(alias_re, " ", name).strip()
    if base:
        variants.add(base)
    for a, b in re.findall(alias_re, name):
        variants.add((a or b).strip())
    return {
        v for v in variants
        if len(v) >= 2 and v.lower() not in _GENERIC_NAMES and not _SOURCE_ID.search(v)
    }


def _contains_name(text: str, name: str) -> bool:
    if re.search(r"[A-Za-z]", name):
        # English / IUPAC name: case-insensitive, not inside a longer word.
        pattern = r"(?<![A-Za-z])" + re.escape(name) + r"(?![A-Za-z])"
        return re.search(pattern, text, flags=re.IGNORECASE) is not None
    return name in text


def _smiles_tokens(text: str) -> Iterable[str]:
    for m in _SMILES_TOKEN.finditer(_SMILES_LABEL.sub("", text)):
        tok = m.group(0).strip(".:-")
        if len(tok) >= 2 and _HAS_ATOM.search(tok):
            yield tok
            # Preserve branches inside the SMILES, e.g. (O=C(C)OCC).
            if tok.startswith("(") and tok.endswith(")"):
                yield tok[1:-1]


def find_spoilers(text: str, target_smiles: str, names: Iterable[Optional[str]]) -> list[str]:
    """Return the reasons ``text`` would reveal the target (empty list if clean)."""
    if not text:
        return []
    visible = _INLINE.sub(r"\1\2", text)
    if visible != text:
        text += "\n" + visible
    reasons: list[str] = []
    for raw in names:
        for variant in _name_variants(raw or ""):
            if _contains_name(text, variant):
                reasons.append(f"name:{variant}")
                break

    target_flat = canonicalize_smiles(target_smiles, connectivity_only=True)
    if target_smiles and target_smiles in text:
        reasons.append("smiles:literal")
    elif target_flat:
        for tok in _smiles_tokens(text):
            if canonicalize_smiles(tok, connectivity_only=True) == target_flat:
                reasons.append(f"smiles:{tok}")
                break
    return reasons


def case_spoilers(text: str, case) -> list[str]:
    return find_spoilers(text, case.target_smiles, [case.target_name_zh, case.target_name_en])


def _reveals_pair(text: str) -> bool:
    # A list of observations and general advice about J are safe. Do not name
    # two signals as partners in the same sentence, even without an arrow.
    if _PAIR_ARROW.search(text):
        return True
    for sentence in re.split(r"[。！？!?；;\n]|\.(?!\d)", text):
        if _COUPLING.search(sentence) and len(set(_SIGNAL.findall(sentence.lower()))) >= 2:
            return True
    return False


def guard_reply(text: str, case, fallback: str, model_used: str) -> tuple[str, str]:
    """Return (text, model_used); replace a spoiling reply with ``fallback``."""
    if case is None:
        return text, model_used

    def unsafe(value: str) -> bool:
        visible = _INLINE.sub(r"\1\2", value)
        return bool(_reveals_pair(visible) or re.search(r"10\.\d{4,9}/|fairnmr\d*_\d+", visible, re.I)
                    or case_spoilers(value, case))

    if not unsafe(text):
        return fold_peak_text(text), model_used
    if unsafe(fallback):
        fallback = SAFE_GUIDANCE
    return fold_peak_text(fallback), model_used.removesuffix("+spoiler_guard") + "+spoiler_guard"
