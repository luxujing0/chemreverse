"""Finalize ADV-xxx experimental cases: schema, RDKit environments & shift_category, mutual coupling, and curation registry."""
from __future__ import annotations

import json
import sys
from pathlib import Path
from rdkit import Chem

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))
sys.path.insert(0, str(BACKEND_DIR / "scripts"))

from app.chemistry.validator import build_interactive_molecule_map, plausible_hh_pair  # noqa: E402
from app.retired_cases import RETIRED_CODES  # noqa: E402
from app.services.nmrexp_parser import format_signal_short  # noqa: E402
from audit_nmrexp_assignments import audit_case  # noqa: E402


def describe_atom_and_category(mol, atom_idxs: list[int], ppm: float, mult: str) -> tuple[str, str, str]:
    """Return (chemical_environment, assignment_fragment, shift_category) grounded in the RDKit molecule."""
    if len(atom_idxs) > 1:
        parts = [describe_atom_and_category(mol, [i], ppm, mult) for i in atom_idxs]
        if len(set(parts)) > 1:
            env = "、".join(dict.fromkeys(p[0] for p in parts))
            fragment = " / ".join(dict.fromkeys(p[1] for p in parts))
            categories = {p[2] for p in parts}
            return f"可能重叠的氢环境（{env}）", fragment, parts[0][2] if len(categories) == 1 else "overlap"
        return parts[0]

    elems = {a.GetSymbol() for a in mol.GetAtoms()}
    has_o = "O" in elems
    has_n = "N" in elems
    has_s = "S" in elems
    has_hal = bool(elems & {"F", "Cl", "Br", "I"})
    has_arom = any(a.GetIsAromatic() for a in mol.GetAtoms())

    if atom_idxs:
        a = mol.GetAtomWithIdx(atom_idxs[0])
        sym = a.GetSymbol()
        nh = a.GetTotalNumHs()
        if sym == "O":
            is_acid = any(
                nbr.GetSymbol() == "C"
                and any(b.GetBondTypeAsDouble() == 2.0 and b.GetOtherAtom(nbr).GetSymbol() == "O" for b in nbr.GetBonds())
                for nbr in a.GetNeighbors()
            )
            if is_acid and ppm >= 9.5:
                return "羧酸活泼氢 -COOH", "-COOH", "exchangeable_acid"
            return "羟基活泼氢 -OH", "-OH", "exchangeable_amine" if ppm < 6.0 else "exchangeable_amide"
        if sym == "N":
            category = "exchangeable_amide" if ppm >= 4.5 else "exchangeable_amine"
            if nh == 2 and not a.GetIsAromatic() and a.GetFormalCharge() == 0 and any(
                n.GetAtomicNum() == 6 and n.GetIsAromatic() for n in a.GetNeighbors()
            ):
                return "芳胺 NH₂ 上的氢", "Ar-NH2", category
            if any(
                n.GetAtomicNum() == 7 and any(
                    b.GetBondType() == Chem.BondType.DOUBLE and b.GetOtherAtom(n).GetAtomicNum() == 6
                    for b in n.GetBonds()
                )
                for n in a.GetNeighbors()
            ):
                return "腙基活泼氢 N-H", "-NH2" if nh == 2 else "-NH-", category
            return "胺基 / 酰胺活泼氢 N-H", "-NH-", category
        if a.GetIsAromatic():
            ring_hetero = any(n.GetSymbol() in ("N", "O", "S") for n in a.GetNeighbors())
            return ("杂芳环邻位 C-H" if ring_hetero else "芳香环 C-H"), "Ar-H", "aromatic"
        if any(b.GetBondTypeAsDouble() == 2.0 and b.GetOtherAtom(a).GetSymbol() == "O" for b in a.GetBonds()):
            if any(n.GetAtomicNum() == 7 for n in a.GetNeighbors()):
                return "可能为甲酰胺的甲酰氢 H–C(=O)–N", "-CHO", "formate_aldehyde"
            return "醛基质子 -CHO", "-CHO", "formate_aldehyde"
        if sym == "C" and any(
            b.GetBondType() == Chem.BondType.DOUBLE and b.GetOtherAtom(a).GetAtomicNum() == 7 for b in a.GetBonds()
        ):
            return "亚胺碳上的氢 H–C=N", "H-C=N", "imine"
        if "SP2" in str(a.GetHybridization()):
            return "烯烃质子 C=C-H", "C=C-H", "alkene"
        if str(a.GetHybridization()) == "SP":
            return "端炔质子 -C≡C-H", "-C≡CH", "alkyne"

        nbrs = [n.GetSymbol() for n in a.GetNeighbors()]
        group = {3: "甲基 -CH3", 2: "亚甲基 -CH2-", 1: "次甲基 -CH-"}.get(nh, "脂肪族 C-H")
        frag = {3: "-CH3", 2: "-CH2-", 1: "-CH-"}.get(nh, "C-H")
        if "O" in nbrs and has_o:
            return f"连氧 α-{group}", frag, "alpha_oxygen"
        if "N" in nbrs and has_n:
            return f"连氮 α-{group}", frag, "alpha_nitrogen"
        if "S" in nbrs and has_s:
            return f"连硫 α-{group}", frag, "alpha_sulfur"
        if any(x in nbrs for x in ("F", "Cl", "Br", "I")) and has_hal:
            return f"连卤素 α-{group}", frag, "alpha_halogen"
        if any(n.GetIsAromatic() for n in a.GetNeighbors()) and has_arom:
            return f"苄位 {group}", frag, "benzylic"
        if any(
            n.GetSymbol() == "C"
            and any(b.GetBondTypeAsDouble() == 2.0 and b.GetOtherAtom(n).GetSymbol() == "O" for b in n.GetBonds())
            for n in a.GetNeighbors()
        ) and has_o:
            return f"羰基 α-{group}", frag, "alpha_carbonyl"
        return group, frag, "aliphatic"

    # Fallback strictly respecting molecule element inventory
    if ppm >= 6.4 and has_arom:
        return "芳香环 C-H", "Ar-H", "aromatic"
    if ppm >= 4.7:
        return "烯烃质子 C=C-H", "C=C-H", "alkene"
    if ppm >= 3.1:
        if has_o:
            return "连氧 α-位 C-H", "-OCH-", "alpha_oxygen"
        if has_n:
            return "连氮 α-位 C-H", "-NCH-", "alpha_nitrogen"
        if has_hal:
            return "连卤素 α-位 C-H", "-CHX-", "alpha_halogen"
        if has_s:
            return "连硫 α-位 C-H", "-SCH-", "alpha_sulfur"
    return "脂肪族 C-H", "-CH2-", "aliphatic"


def finalize_advanced(cases: list[dict], cur: dict) -> tuple[int, int, int]:
    """Regenerate the ADV fields in memory for both the importer and CI."""
    updated = 0
    issues = []
    before = after = 0
    for c in cases:
        if not c["code"].startswith("ADV-"):
            continue
        if c["code"] in RETIRED_CODES:
            cur["cases"].pop(c["code"], None)
            cur["coupling"].pop(c["code"], None)
            continue
        updated += 1
        # Keep exact placeholder prefix expected by apply_pubchem_name()
        c["target_name_zh"] = f"实验分子 {c['formula']}"
        c["target_name_en"] = f"Experimental {c['formula']}"

        frags = c.pop("available_fragments", None) or c.get("expected_fragments") or ["Ar-H", "-CH2-", "-CH3"]
        c["expected_fragments"] = frags

        sigs = c["spectrum"]["signals"]
        # NMRexp ml_ready/train: match the source peak, never infer missing J values.
        if c["code"] == "ADV-178":  # row 13118, full-width comma after Hz
            peak = next(s for s in sigs if s["label"] == "H-h" and s["ppm"] == 6.72)
            peak["j_values_hz"] = [3.2]
            peak["explanation"] = peak["explanation"].replace("(doublet)。", "(doublet), J = 3.2 Hz。")
        if c["code"] == "ADV-719":  # row 15557, repeated J = 8.7 Hz in a dt
            peak = next(s for s in sigs if s["label"] == "H-c" and s["ppm"] == 7.58)
            if peak["j_values_hz"] == [8.7, 8.7, 2.1]:
                peak["j_values_hz"] = [8.7, 2.1]
                peak["explanation"] = peak["explanation"].replace("8.7, 8.7, 2.1 Hz", "8.7, 2.1 Hz（原文重复列出 8.7 Hz）")
        mol = Chem.MolFromSmiles(c["target_smiles"])
        mol_map = build_interactive_molecule_map(
            c["target_smiles"], [dict(s, experimental=True) for s in sigs], width=400, height=240, case_code=c["code"]
        ) or {}
        sig_atom_map = mol_map.get("signal_atom_map", {})

        if not sig_atom_map or not all(sig_atom_map.values()):
            raise ValueError(f"Cannot assign {c['code']}")
        # Require a plausible H-H path in addition to a common J.
        for s in sigs:
            s["coupled_to"] = []
        for i in range(len(sigs)):
            for j in range(i + 1, len(sigs)):
                si, sj = sigs[i], sigs[j]
                if not any(
                    abs(a - b) <= 0.35 + 1e-9
                    for a in si["j_values_hz"] for b in sj["j_values_hz"]
                ):
                    continue
                before += 1
                if any(
                    plausible_hh_pair(mol, a, b, si["j_values_hz"], sj["j_values_hz"])
                    for a in sig_atom_map[si["label"]] for b in sig_atom_map[sj["label"]]
                ):
                    after += 1
                    si["coupled_to"].append(sj["label"])
                    sj["coupled_to"].append(si["label"])

        cur_sig_map = {}
        coupling_pairs = []
        for s in sigs:
            env, frag, cat = describe_atom_and_category(
                mol, sig_atom_map.get(s["label"], []), float(s["ppm"]), s["multiplicity"]
            )
            s["chemical_environment"] = env
            s["assignment_fragment"] = frag
            s["shift_category"] = cat
            measured = s["explanation"].split("｜归属（", 1)[0].rstrip("。")
            s["explanation"] = measured + "。｜归属（按位移、积分和 RDKit 成键路径推断，待人工复核）。"
            cur_sig_map[s["label"]] = {
                "shift_category": cat,
                "assignment_fragment": frag,
                "chemical_environment": env,
            }
            for p in s["coupled_to"]:
                if s["label"] < p:
                    coupling_pairs.append([s["label"], p])

        cur["cases"][c["code"]] = cur_sig_map
        if any(s["j_values_hz"] for s in sigs):
            cur["coupling"][c["code"]] = coupling_pairs
        else:
            cur["coupling"].pop(c["code"], None)

        # Hint 1 lists EVERY signal; Hint 2 has no auto-inferred '↔' pairs
        sig_all = "、".join(format_signal_short(s) for s in sigs)
        c["hints"]["1"] = (
            f"先核对分子式 {c['formula']}（不饱和度 IHD = {c['degree_of_unsaturation']}）"
            f"与全谱全部 {len(sigs)} 组真实实验信号：{sig_all}。"
        )
        c["hints"]["2"] = (
            "结合高场/低场化学位移特征区、各峰积分氢数与偶合常数 J 的匹配关系，逐步拆解芳香/杂环骨架与侧链取代基。"
        )
        # Step-by-step solution lists EVERY signal cleanly
        steps = [
            f"分子式 {c['formula']} 的不饱和度 IHD = {c['degree_of_unsaturation']}。",
            f"文献共报告 {len(sigs)} 组信号，总积分与 RDKit 计算的氢原子数一致。",
        ]
        for s in sigs:
            j_str = f", J = {', '.join(str(x) for x in s['j_values_hz'])} Hz" if s["j_values_hz"] else ""
            steps.append(
                f"信号 {s['label']}：δ {s['ppm']:.2f} ppm ({s['integration']}H, {s['multiplicity_zh']}{j_str})。"
            )
        steps.append(f"文献参考结构的 SMILES 为 {c['target_smiles']}。仅凭这份氢谱不一定能唯一确定结构或立体构型。")
        c["step_by_step_solution"] = steps

        # Verify zero audit warnings
        flags = audit_case(c)
        if flags:
            issues.append((c["code"], flags))

    if issues:
        raise ValueError(issues[:10])
    return updated, before, after


def main():
    data_dir = BACKEND_DIR / "app" / "data"
    snap_path = data_dir / "nmrexp_imported.json"
    cur_path = data_dir / "nmrexp_curation_2026-12-14.json"

    cases = json.loads(snap_path.read_text(encoding="utf-8"))
    cur = json.loads(cur_path.read_text(encoding="utf-8"))

    updated, before, after = finalize_advanced(cases, cur)
    snap_path.write_text(json.dumps(cases, ensure_ascii=False, indent=2), encoding="utf-8")
    cur_path.write_text(json.dumps(cur, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Finalized {updated} active ADV cases. Audit issues: 0. Coupling pairs kept: {after}/{before}")


if __name__ == "__main__":
    main()
