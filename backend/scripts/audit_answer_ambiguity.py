"""Screen active cases for grading ambiguity; never prove uniqueness from a finite bank.

Run from backend/ with:
    python scripts/audit_answer_ambiguity.py --write
    python scripts/audit_answer_ambiguity.py --check

The private report contains option evidence. Do not serve it in student responses.
The blind game presents 1H only, so even a distinct 13C table cannot rescue an
otherwise identical blind prompt. Missing experimental conditions are never inferred.
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

from rdkit import Chem
from rdkit.Chem import rdMolDescriptors

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))

from app.retired_cases import RETIRED_CODES  # noqa: E402
from app.seed_data import CASES_SEED  # noqa: E402
from scripts.audit_nmrexp_assignments import audit_case  # noqa: E402

DATA = BACKEND / "app" / "data"
OUTPUT = DATA / "answer_audit.json"
EXPERIMENTAL = "experimental_nmrexp"
SIMULATED = "simulated_pedagogical"
# These conditions provide no chiral reference in the exercise.
ACHIRAL_SOLVENTS = {"CDCl3", "C6D6", "DMSO-d6", "CD2Cl2", "CD3OD", "CD3COCD3", "CD3CN", "D2O"}
# Sudden-death scoring requires a stricter pool than ordinary practice.
BLIND_EXCLUSIONS = {
    "invalid_target", "formula_conflict", "integration_conflict", "same_experimental_h",
    "same_simulated_h", "mirror_ambiguity", "unassigned_center", "ez_no_vicinal_hh",
    "unknown_conditions", "unassigned_double_bond", "ez_unverified",
}
REASONS = {
    "invalid_target": "目标结构无法解析。",
    "formula_conflict": "目标结构的 RDKit 分子式与题面不一致。",
    "integration_conflict": "既有积分审计无法将目标氢分组成题面积分。",
    "mirror_ambiguity": "目标四面体构型的整体镜像不同，题面普通非手性溶剂无绝对构型参照。",
    "same_experimental_h": "同分子式、同已知溶剂与频率的不同结构，报告的完整实测氢谱峰表相同。",
    "same_simulated_h": "同分子式、同条件的不同教学结构给出了完全相同的模拟氢谱峰表。",
    "unknown_conditions": "实测记录缺少溶剂或频率，未参与跨题碰撞比对。",
    "unassigned_center": "结构含未指定四面体立体中心，明确构型的提交可能与标准结构字符串不同。",
    "ez_no_vicinal_hh": "指定 E/Z 双键至少一端无氢，应复核构型依据，不能直接使用跨该键的氢氢邻偶合。",
    "unassigned_double_bond": "参考结构未指定可区分的双键构型，明确标出 E/Z 的答案可能被拒绝。",
    "ez_unverified": "参考结构要求双键构型，缺少独立核对的一对烯氢邻位偶合证据，暂不用于盲解连胜。",
    "candidate_invalid": "候选结构无法解析。",
    "candidate_duplicate": "存在 RDKit 规范化后相同的候选。",
    "candidate_target_count": "精确匹配目标的候选数不为一。",
    "candidate_formula": "存在与题面分子式不同的干扰项，复核是否符合教学意图。",
    "candidate_stereo": "存在仅立体标注不同的同连接候选，需核查区分证据。",
    "teaching_integrals": "模拟题另有同式候选的理想氢等价组积分相同，仍需用位移和裂分区分。",
    "annotation": "既有审计提示 J、偶合或归属类别需复核。",
}


def _supported_alkene(case, bond):
    # A conservative admission rule for sudden-death scoring. An inferred
    # ADV assignment must not be used to validate its own stereochemistry.
    if case["code"].startswith("ADV-") or any(
        a.GetAtomicNum() != 6 or a.GetTotalNumHs() != 1
        for a in (bond.GetBeginAtom(), bond.GetEndAtom())
    ):
        return False
    peaks = [s for s in case["spectrum"]["signals"]
             if s.get("shift_category") == "alkene" and s["integration"] == 1]
    if len(peaks) != 2:
        return False
    # The blind viewer does not print J. A generic m or broad envelope
    # cannot supply the second readable splitting even if its table lists J.
    if any(s["multiplicity"] not in {"d", "dd", "dt", "td", "dq", "qd", "ddd"} for s in peaks):
        return False
    a, b = peaks
    if b["label"] not in a["coupled_to"] or a["label"] not in b["coupled_to"]:
        return False
    trans = bond.GetStereo() in (Chem.BondStereo.STEREOE, Chem.BondStereo.STEREOTRANS)
    low, high = (14, 18) if trans else (6, 11)
    return any(low <= x <= high and low <= y <= high and abs(x - y) <= 0.35 + 1e-9
               for x in a["j_values_hz"] for y in b["j_values_hz"])


def _stereo_flags(mol, solvent, case=None):
    flags = set()
    mirror = Chem.Mol(mol)
    for atom in mirror.GetAtoms():
        if atom.GetChiralTag() in (Chem.ChiralType.CHI_TETRAHEDRAL_CW, Chem.ChiralType.CHI_TETRAHEDRAL_CCW):
            atom.InvertChirality()
    # Comparing the complete reflected molecule avoids flagging a meso compound.
    if solvent in ACHIRAL_SOLVENTS and Chem.MolToSmiles(mirror) != Chem.MolToSmiles(mol):
        flags.add("mirror_ambiguity")
    if any(label == "?" for _, label in Chem.FindMolChiralCenters(
        Chem.Mol(mol), includeUnassigned=True, useLegacyImplementation=False
    )):
        flags.add("unassigned_center")
    double_bonds = [s for s in Chem.FindPotentialStereo(Chem.Mol(mol)) if s.type == Chem.StereoType.Bond_Double]
    for info in double_bonds:
        bond = mol.GetBondWithIdx(info.centeredOn)
        if info.specified != Chem.StereoSpecified.Specified:
            flags.add("unassigned_double_bond")
        elif not bond.GetBeginAtom().GetTotalNumHs() or not bond.GetEndAtom().GetTotalNumHs():
            flags.add("ez_no_vicinal_hh")
        elif case is not None and (len(double_bonds) != 1 or not _supported_alkene(case, bond)):
            flags.add("ez_unverified")
    return flags


def _ideal_h_integrals(mol):
    ranks = Chem.CanonicalRankAtoms(mol, breakTies=False)
    groups = Counter()
    for atom in mol.GetAtoms():
        if atom.GetTotalNumHs():
            groups[ranks[atom.GetIdx()]] += atom.GetTotalNumHs()
    return sorted(groups.values())


def _carbon_count(mol):
    ranks = Chem.CanonicalRankAtoms(mol, breakTies=False)
    return len({ranks[a.GetIdx()] for a in mol.GetAtoms() if a.GetAtomicNum() == 6})


def _h_signature(case):
    spec = case["spectrum"]
    note = spec.get("data_source_note") or ""
    solvent, mhz = case.get("solvent"), case.get("frequency_mhz")
    if (not solvent or solvent == "未注明" or not mhz or mhz <= 0 or "未注明" in note
            or spec.get("solvent", solvent) != solvent or spec.get("frequency_mhz", mhz) != mhz):
        return None
    peaks = tuple(sorted(
        (s["ppm"], s["integration"], s["multiplicity"], tuple(sorted(s["j_values_hz"])))
        for s in spec["signals"]
    ))
    if not peaks:
        return None
    return spec["data_source_type"], case["formula"], solvent, mhz, peaks


def _collisions(groups):
    return sorted(sorted(rows) for rows in groups.values() if len(set(rows.values())) > 1)


def build_report(cases, carbon):
    active = [c for c in cases if c["code"] not in RETIRED_CODES]
    if len({c["code"] for c in active}) != len(active):
        raise ValueError("duplicate case code")
    reviews = defaultdict(set)
    h_groups, hc_groups = defaultdict(dict), defaultdict(dict)
    teaching_matches = {}
    carbon_matches = {}
    for c in active:
        code = c["code"]
        flags = reviews[code]
        mol = Chem.MolFromSmiles(c["target_smiles"])
        if mol is None or not mol.GetNumAtoms():
            flags.add("invalid_target")
            continue
        canonical = Chem.MolToSmiles(mol)
        connectivity = Chem.MolToSmiles(mol, isomericSmiles=False)
        if rdMolDescriptors.CalcMolFormula(mol) != c["formula"]:
            flags.add("formula_conflict")
        flags.update(_stereo_flags(mol, c["solvent"], c))
        for warning in audit_case(c):
            flags.add("integration_conflict" if warning.startswith("INT ") else "annotation")

        source = c["spectrum"]["data_source_type"]
        if source not in {EXPERIMENTAL, SIMULATED}:
            raise ValueError(f"{code}: unknown source type")
        signature = _h_signature(c)
        if signature:
            h_groups[signature][code] = canonical
        elif source == EXPERIMENTAL:
            flags.add("unknown_conditions")
        pair = carbon.get(code)
        if pair:
            if (source != EXPERIMENTAL or not signature or pair["solvent"] != c["solvent"]
                    or pair["proton_frequency_mhz"] != c["frequency_mhz"]
                    or pair["frequency_mhz"] <= 0 or Chem.CanonSmiles(pair["source_smiles"]) != canonical
                    or pair["doi"] not in c["spectrum"]["data_source_note"]
                    or len(pair["shifts_ppm"]) != _carbon_count(mol)):
                raise ValueError(f"{code}: carbon pair conflicts with the active proton record")
            hc_groups[signature, pair["frequency_mhz"], tuple(sorted(pair["shifts_ppm"]))][code] = canonical

        options = []
        counts = {}
        integrals = sorted(s["integration"] for s in c["spectrum"]["signals"])
        for opt in c["candidate_options"]:
            candidate = Chem.MolFromSmiles(opt["smiles"])
            if candidate is None or not candidate.GetNumAtoms():
                flags.add("candidate_invalid")
                continue
            key = Chem.MolToSmiles(candidate)
            options.append(key)
            if pair:
                counts[opt["id"]] = _carbon_count(candidate)
            if key == canonical:
                continue
            if rdMolDescriptors.CalcMolFormula(candidate) != c["formula"]:
                flags.add("candidate_formula")
            elif Chem.MolToSmiles(candidate, isomericSmiles=False) == connectivity:
                flags.add("candidate_stereo")
            elif source == SIMULATED and _ideal_h_integrals(candidate) == integrals:
                flags.add("teaching_integrals")
                teaching_matches.setdefault(code, []).append(opt["id"])
        if len(set(options)) != len(options):
            flags.add("candidate_duplicate")
        if options.count(canonical) != 1:
            flags.add("candidate_target_count")
        if pair and len(counts) == len(options) >= 2:
            observed = len(pair["shifts_ppm"])
            if list(counts.values()).count(observed) == 1 and options.count(canonical) == 1:
                carbon_matches[code] = {"code": code, "observed_13c": observed, "option_13c_environments": counts}

    collisions = {}
    for source, flag in ((EXPERIMENTAL, "same_experimental_h"), (SIMULATED, "same_simulated_h")):
        collisions[flag] = _collisions({k: v for k, v in h_groups.items() if k[0] == source})
        for group in collisions[flag]:
            for code in group:
                reviews[code].add(flag)
    collisions["same_experimental_hc"] = _collisions(hc_groups)

    excluded = sorted(code for code, flags in reviews.items() if flags & BLIND_EXCLUSIONS)
    candidates = [carbon_matches[code] for code in sorted(carbon_matches) if not reviews[code]]
    review = {code: sorted(reviews[code]) for code in sorted(reviews) if reviews[code]}
    return {
        "schema_version": 1,
        "scope": "离线风险初筛，仅比较库内已知峰表及给定选项。理想碳等价组数不考虑重叠、构象交换等效应。候选需人工复核，不证明答案唯一，未经专家认证。",
        "summary": {
            "active": len(active),
            "experimental": sum(c["spectrum"]["data_source_type"] == EXPERIMENTAL for c in active),
            "simulated": sum(c["spectrum"]["data_source_type"] == SIMULATED for c in active),
            "paired_13c": sum(c["code"] in carbon for c in active),
            "carbon_count_selects_one_option": len(carbon_matches),
            "benchmark_candidates": len(candidates),
            "review": len(review),
            "blind_excluded": len(excluded),
            "flags": dict(sorted(Counter(flag for flags in review.values() for flag in flags).items())),
        },
        "reason_guide": REASONS,
        "blind_excluded_codes": excluded,
        "review": review,
        "collisions": collisions,
        "teaching_integral_matches": dict(sorted(teaching_matches.items())),
        "benchmark_candidates": candidates,
    }


def current_report():
    protons = json.loads((DATA / "nmrexp_imported.json").read_text(encoding="utf-8"))
    carbons = json.loads((DATA / "paired_carbon.json").read_text(encoding="utf-8"))["cases"]
    return build_report(CASES_SEED + protons, carbons)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--check", action="store_true")
    mode.add_argument("--write", action="store_true")
    args = parser.parse_args()
    report = current_report()
    if args.write:
        OUTPUT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if args.check and json.loads(OUTPUT.read_text(encoding="utf-8")) != report:
        raise SystemExit("Answer audit is stale. Run scripts/audit_answer_ambiguity.py --write")
    print(json.dumps(report["summary"], ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
