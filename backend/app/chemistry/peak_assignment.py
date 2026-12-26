"""Bounded, deterministic teaching assignments for experimental ¹H peak lists.

Reported shifts, integrals and J values are observations. Atom indices are
hypotheses and are never used to decide whether a structure is correct.
"""
import json
from functools import lru_cache
from pathlib import Path


# These are teaching interpretations of the legacy peak annotations, not
# measurements. Indices belong to the exact stored SMILES traversal.
_REVIEW_MAPS = json.loads(
    (Path(__file__).resolve().parents[1] / "data" / "review_atom_maps.json").read_text(encoding="utf8")
)


def reviewed_assignment(code, smiles, signals):
    record = _REVIEW_MAPS.get(code)
    if record and record["smiles"] == smiles and record["atoms"].keys() == {s["label"] for s in signals}:
        return record
    return None


def _resolved_vinyl_pair(mol, signals, shifts):
    """Prefer the lone CH=CH unit for an isolated pair of large vinyl couplings."""
    bonds = [
        b for b in mol.GetBonds() if b.GetBondTypeAsDouble() == 2 and not b.IsInRing()
        and all(a.GetAtomicNum() == 6 and a.GetTotalNumHs() == 1
                for a in (b.GetBeginAtom(), b.GetEndAtom()))
    ]
    if len(bonds) != 1:
        return {}
    peaks = [s for s in signals if s["integration"] == 1 and 5 <= s["ppm"] <= 8.5
             and any(14 <= j <= 18 for j in s.get("j_values_hz") or [])]
    if len(peaks) != 2 or not any(
        14 <= x <= 18 and 14 <= y <= 18 and abs(x - y) <= 0.35 + 1e-9
        for x in peaks[0]["j_values_hz"] for y in peaks[1]["j_values_hz"]
    ):
        return {}
    bond = bonds[0]
    atoms = [bond.GetBeginAtomIdx(), bond.GetEndAtomIdx()]
    atoms.sort(key=shifts.get, reverse=True)
    return {s["label"]: [i] for s, i in zip(peaks, atoms)}


def _resolve_pyridine_ties(mol, signals, shifts, mapping):
    """Use measured vicinal J values to break equal pyridine alpha-CH predictions.

    Do not consult coupled_to here. Those links can be inferred from this fit.
    """
    peaks = {mapping[s["label"]][0]: s for s in signals if s["integration"] == 1}

    def neighbours(atom):
        return [a for a in atom.GetNeighbors() if a.GetTotalNumHs()]

    for n in mol.GetAtoms():
        if n.GetAtomicNum() != 7 or not n.GetIsAromatic() or n.GetDegree() != 2 or not n.IsInRingSize(6):
            continue
        # One alpha CH is isolated. The other has a single neighbouring beta CH.
        left, right = sorted(n.GetNeighbors(), key=lambda a: len(neighbours(a)))
        adjacent = neighbours(right)
        if neighbours(left) or len(adjacent) != 1:
            continue
        sites = (left, right, adjacent[0])
        if not all(a.GetIsAromatic() and a.GetAtomicNum() == 6 and a.GetIdx() in peaks for a in sites):
            continue
        i, j, k = (a.GetIdx() for a in sites)
        if shifts[i] != shifts[j]:
            continue
        ji, jj, jk = (peaks[idx].get("j_values_hz") or [] for idx in (i, j, k))
        if jj or len(ji) != 1 or len(jk) != 1:
            continue
        if 3 < ji[0] <= 10 and 3 < jk[0] <= 10 and abs(ji[0] - jk[0]) <= 0.35 + 1e-9:
            mapping[peaks[i]["label"]], mapping[peaks[j]["label"]] = [j], [i]
            peaks[i], peaks[j] = peaks[j], peaks[i]


def fit_experimental_peaks(mol, signals, estimates, ranks):
    """Minimize shift error across all peaks at once, subject to the H inventory.

    Within each kind of group, allocate higher predicted shifts first. The
    search only needs the number of units already allocated in each queue.
    This avoids enumerating atom permutations in large aromatic overlaps.
    """
    if not signals or len(signals) > 16 or mol.GetNumAtoms() > 32:
        return None
    counts = {i: mol.GetAtomWithIdx(i).GetTotalNumHs() for i in estimates}
    total = sum(counts.values())
    if total > 48 or sum(s["integration"] for s in signals) != total:
        return None
    shifts = dict(estimates)
    for i in counts:
        atom = mol.GetAtomWithIdx(i)
        if atom.GetIsAromatic() or atom.GetAtomicNum() != 6:
            continue
        if any(b.GetBondTypeAsDouble() == 2 and b.GetOtherAtom(atom).GetAtomicNum() == 6
               for b in atom.GetBonds()):
            if counts[i] == 2:
                shifts[i] = 5.2
            elif any(a.GetIsAromatic() for a in atom.GetNeighbors()):
                shifts[i] = 6.8

    fixed = _resolved_vinyl_pair(mol, signals, shifts)
    used = {i for group in fixed.values() for i in group}
    pending = [s for s in signals if s["label"] not in fixed]
    methyl, labile, paired, single = [], [], [], []
    size = {}
    for i in counts:
        size[ranks[i]] = size.get(ranks[i], 0) + counts[i]
    for i in sorted(counts, key=lambda k: (-shifts[k], ranks[k], k)):
        if i in used:
            continue
        if counts[i] == 3:
            methyl.append(i)  # never split a methyl across two peaks
        elif mol.GetAtomWithIdx(i).GetAtomicNum() in (7, 8, 16):
            labile.extend([i] * counts[i])
        elif size[ranks[i]] > 1:
            paired.extend([i] * counts[i])  # allow a CH2 to contribute two 1H peaks
        else:
            single.append(i)

    @lru_cache(maxsize=None)
    def fit(pos, m, x, p, u):
        if pos == len(pending):
            return 0.0, ()
        s = pending[pos]
        need, ppm = int(s["integration"]), float(s["ppm"])
        best = None
        for nm in range(min(need // 3, len(methyl) - m) + 1):
            left = need - 3 * nm
            for nx in range(min(left, len(labile) - x) + 1):
                rest = left - nx
                for np in range(max(0, rest - len(single) + u), min(rest, len(paired) - p) + 1):
                    nu = rest - np
                    tail = fit(pos + 1, m + nm, x + nx, p + np, u + nu)
                    if tail is None:
                        continue
                    ch = methyl[m:m + nm] * 3 + paired[p:p + np] + single[u:u + nu]
                    xh = labile[x:x + nx]
                    # Exchangeable protons span a wider range and may be
                    # unresolved. Prefer isolated peaks over mixed overlaps.
                    cost = sum((shifts[i] - ppm) ** 2 for i in ch)
                    cost += sum(0.25 * (shifts[i] - ppm) ** 2 for i in xh)
                    if xh and (ch or s.get("j_values_hz")):
                        cost += 1.0
                    indices = tuple(dict.fromkeys(ch + xh))
                    cost += 0.3 * (len({ranks[i] for i in indices}) - 1)
                    cost += tail[0]
                    if best is None or cost < best[0]:
                        best = cost, (indices,) + tail[1]
        return best

    answer = fit(0, 0, 0, 0, 0)
    fit.cache_clear()
    if answer is None:
        return None
    mapping = {**fixed, **{s["label"]: list(group) for s, group in zip(pending, answer[1])}}
    _resolve_pyridine_ties(mol, signals, shifts, mapping)
    return mapping
