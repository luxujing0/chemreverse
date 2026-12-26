"""
Deterministic consistency audit of the active bank and archived NMRexp records.

It does NOT change any data.  It flags cases whose signal annotations are
internally inconsistent or incompatible with the RDKit structure, so that a
chemist can curate them.  Checks:

  J    multiplicity vs. number of listed J values (s/br: 0, d/t/q/quint/sext/sept: 1,
       dd/dt/td: 2, ddd: 3, m: any)
  CPL  coupled_to partners are mutual, at least one of the two reports a J value, and when
       both report J values they share one (±1.0 Hz; each pair reported once)
  INT  the integrations can be obtained by grouping the molecule's H atoms per carbon /
       heteroatom (a CH3 stays 3H; CH2 / NH2 may split into 1H + 1H), i.e. no signal
       needs a fraction of a methyl group and the structure can explain every signal
  CAT  the stored shift_category needs a structural feature the molecule lacks
       (e.g. "alpha_oxygen" in a molecule without O, "aromatic" without an aromatic ring)

Usage (from backend/):
    python scripts/audit_nmrexp_assignments.py            # print summary
    python scripts/audit_nmrexp_assignments.py --check    # fail for any active warning
    python scripts/audit_nmrexp_assignments.py --write    # also write ../AUDIT_nmrexp_2026-12-14.md
"""
from __future__ import annotations

import argparse
import json
from collections import Counter
from functools import lru_cache
from pathlib import Path

from rdkit import Chem, RDLogger

RDLogger.DisableLog("rdApp.*")

import sys  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.retired_cases import RETIRED_CODES  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
SNAPSHOT = ROOT / "app" / "data" / "nmrexp_imported.json"
REPORT = ROOT.parent / "AUDIT_nmrexp_2026-12-14.md"

J_COUNT = {
    "s": {0}, "br": {0}, "d": {1}, "t": {1}, "q": {1}, "quint": {1}, "p": {1},
    "sext": {1}, "sept": {1}, "dd": {2}, "dt": {2}, "td": {2}, "dq": {2}, "qd": {2}, "ddd": {3},
}

CAT_REQUIRES = {
    "alpha_oxygen": ("an O atom", lambda f: f["O"] > 0),
    "alpha_halogen": ("a halogen", lambda f: f["X"] > 0),
    "alpha_nitrogen": ("an N atom", lambda f: f["N"] > 0),
    "alpha_sulfur": ("an S atom", lambda f: f["S"] > 0),
    "exchangeable_amide": ("an N–H / O–H", lambda f: f["XH"] > 0),
    "exchangeable_amine": ("an O–H / N–H / S–H", lambda f: f["XH"] > 0),
    "exchangeable_acid": ("a CO2H / SO3H / enol O–H", lambda f: f["acidH"] > 0),
    "alkyne": ("a C≡C", lambda f: f["triple"] > 0),
    "aromatic": ("an aromatic ring", lambda f: f["arom"] > 0),
    "alkene": ("a C=C or aromatic/hetero C–H", lambda f: f["alkene"] > 0 or f["arom"] > 0),
    "imine": ("an H–C=N group", lambda f: f["imine"] > 0),
    "formate_aldehyde": ("a C=O or chelated O–H", lambda f: f["CO"] > 0 or f["XH"] > 0),
    "alpha_carbonyl": ("a C=O / C=N / nitrile or aromatic ring", lambda f: f["CO"] + f["CN"] + f["arom"] > 0),
    "benzylic": ("an aromatic ring", lambda f: f["arom"] > 0),
}


def _features(mol) -> Counter:
    f = Counter()
    for a in mol.GetAtoms():
        sym = a.GetSymbol()
        if sym in ("O", "N", "S"):
            f[sym] += 1
        if sym in ("F", "Cl", "Br", "I"):
            f["X"] += 1
        if sym in ("O", "N", "S") and a.GetTotalNumHs() > 0:
            f["XH"] += 1
        if a.GetIsAromatic():
            f["arom"] += 1
    for b in mol.GetBonds():
        a1, a2 = b.GetBeginAtom().GetSymbol(), b.GetEndAtom().GetSymbol()
        bt = b.GetBondType()
        if bt == Chem.BondType.TRIPLE and a1 == a2 == "C":
            f["triple"] += 1
        if bt == Chem.BondType.TRIPLE and {a1, a2} == {"C", "N"}:
            f["CN"] += 1
        if bt == Chem.BondType.DOUBLE and a1 == a2 == "C":
            f["alkene"] += 1
        if bt == Chem.BondType.DOUBLE and {a1, a2} in ({"C", "O"}, {"C", "S"}, {"S", "O"}):
            f["CO"] += 1
        if bt == Chem.BondType.DOUBLE and {a1, a2} == {"C", "N"}:
            f["CN"] += 1
            carbon = b.GetBeginAtom() if a1 == "C" else b.GetEndAtom()
            if carbon.GetTotalNumHs():
                f["imine"] += 1
    acid = Chem.MolFromSmarts("[$([OX2H][CX3]=[OX1]),$([OX2H][SX4](=O)=O),$([OX2H]C=C),$([OX2H]c)]")
    f["acidH"] = len(mol.GetSubstructMatches(acid))
    return f


def _h_units(mol) -> list[int]:
    """Smallest H groups that may give separate signals.

    Topologically equivalent H are grouped per heavy atom, because restricted rotation
    (amide N-CH3 pairs, enamine NH2) and diastereotopicity (isopropyl CH3 pairs, CH2 next
    to a stereocentre) can make symmetry-equivalent groups distinct in a real spectrum.
    Two H on one atom (CH2, =CH2, NH2) may likewise appear as 1H + 1H.
    """
    mh = Chem.AddHs(mol)
    units: list[int] = []
    for a in mh.GetAtoms():
        if a.GetAtomicNum() == 1:
            continue
        nh = sum(1 for n in a.GetNeighbors() if n.GetAtomicNum() == 1)
        if nh == 2:
            units.extend([1, 1])
        elif nh:
            units.append(nh)
    return units


def _integrations_feasible(integrations: list[int], units: list[int]) -> bool:
    """Can the H units be grouped (each used once) into exactly these integrations?"""
    units = sorted(units, reverse=True)
    targets = sorted(integrations, reverse=True)
    if sum(units) != sum(targets):
        return False

    @lru_cache(maxsize=None)
    def solve(i: int, remaining: tuple[int, ...]) -> bool:
        if i == len(units):
            return all(r == 0 for r in remaining)
        seen = set()
        for k, r in enumerate(remaining):
            if r >= units[i] and r not in seen:
                seen.add(r)
                nxt = list(remaining)
                nxt[k] -= units[i]
                if solve(i + 1, tuple(sorted(nxt, reverse=True))):
                    return True
        return False

    return solve(0, tuple(targets))


def audit_case(case: dict) -> list[str]:
    flags: list[str] = []
    sigs = case["spectrum"]["signals"]
    by_label = {s["label"]: s for s in sigs}
    for s in sigs:
        m = (s.get("multiplicity") or "").lower()
        nj = len(s.get("j_values_hz") or [])
        if m in J_COUNT and nj not in J_COUNT[m]:
            flags.append(f"J  {s['label']} δ{s['ppm']:.2f} '{m}' lists {nj} J value(s)")
        for p in s.get("coupled_to") or []:
            other = by_label.get(p)
            if other is None:
                flags.append(f"CPL {s['label']} → unknown partner {p}")
                continue
            if s["label"] not in (other.get("coupled_to") or []):
                flags.append(f"CPL {s['label']}→{p} not mutual")
            js, jo = s.get("j_values_hz") or [], other.get("j_values_hz") or []
            if not js and not jo:
                flags.append(f"CPL {s['label']}↔{p} neither signal reports a J value")
            elif s["label"] < p and js and jo and not any(abs(a - b) <= 1.0 + 1e-9 for a in js for b in jo):
                flags.append(f"CPL {s['label']}↔{p} share no J value ({js} vs {jo})")

    mol = Chem.MolFromSmiles(case["target_smiles"])
    if mol is None:
        return flags + ["MOL target SMILES does not parse"]
    if not _integrations_feasible([int(s["integration"]) for s in sigs], _h_units(mol)):
        flags.append(
            "INT integrations "
            + "/".join(str(s["integration"]) for s in sigs)
            + " cannot be formed from the molecule's H groups (structure vs. spectrum mismatch?)"
        )
    feats = _features(mol)
    for s in sigs:
        cat = s.get("shift_category")
        req = CAT_REQUIRES.get(cat)
        if req and not req[1](feats):
            flags.append(f"CAT {s['label']} δ{s['ppm']:.2f} labelled '{cat}' but the molecule lacks {req[0]}")
    return flags


# Remaining flags checked one by one on 2026-12-17 against the source record and, where one
# exists, other papers on the same compound (NMRexp search by structure).  See REVIEW §十七.
VERIFIED = {
    "EXP-01": "原始文献 DOI 10.1002/anie.201201409（500 MHz）峰表与本题逐峰一致；NMRexp 中没有同一化合物的其他记录。"
              "HO-CH2 记为 dd (7.3, 4.6 Hz) 而 S-CH2 为 t (6.0 Hz)，两者应互相偶合（³J ≈ 6 Hz）；"
              "这是原文的报告方式（HO-CH2 还可能与 OH 偶合），结构与位移无误，数值按原文保留。",
    "EXP-23": "原始文献 DOI 10.1002/adsc.201000499（频率、溶剂均未注明）峰表一致；NMRexp 中没有其他记录。"
              "对位二取代苯两组 2H 的邻位 J 应相同（约 8.8 Hz），原文 9.0 / 5.7 Hz 不一致，5.7 Hz 很可能是原文笔误；"
              "两个 H–F 偶合（CH3-CF 22.8 Hz、CH3-C(=O) ⁴J 5.1 Hz）与结构相符。数值按原文保留。",
    "NMR-018": "与原文一致，不是错误：噻吩 H-2 记为 d (3.2 Hz)，未分辨出与 H-4 的 ⁴J ≈ 1.4 Hz（H-4 一侧已报告 1.4 Hz）。",
    "NMR-163": "与原文一致，不是错误：H-7 报告了与 H-4 的对位 ⁵J = 0.4 Hz，H-4 一侧未分辨；H-4 与 H-6 的间位 2.3 Hz 两侧一致。",
    "NMR-173": "原文 DOI 10.1002/ajoc.201700681（250 MHz）峰表一致；NMRexp 中没有其他记录。"
               "对位二取代苯两组 2H 的邻位 J 应相同（约 8.2 Hz），原文 7.3 / 8.3 Hz 不一致，很可能是 250 MHz 下读数误差；"
               "位移与结构相符，数值按原文保留。",
}


def main() -> None:
    ap = argparse.ArgumentParser()
    from app.seed_data import CASES_SEED

    ap.add_argument("--write", action="store_true")
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()
    cases = CASES_SEED + json.loads(SNAPSHOT.read_text(encoding="utf-8"))
    results = [(c, audit_case(c)) for c in cases]
    flagged = [(c, f) for c, f in results if f]
    kinds = Counter(fl.split()[0] for _, f in flagged for fl in f)
    print(f"cases: {len(cases)}  flagged: {len(flagged)}  by check: {dict(kinds)}")
    for name, retired in (("active", False), ("retired", True)):
        subset = [(c, flags) for c, flags in results if (c["code"] in RETIRED_CODES) == retired]
        print(f"{name}: {len(subset)} cases, {sum(len(f) for _, f in subset)} warnings")
    active_flags = [(c["code"], flags) for c, flags in flagged if c["code"] not in RETIRED_CODES]
    if args.check and active_flags:
        raise SystemExit(f"Active assignment warnings: {active_flags}")
    if not args.write:
        return
    active = [c for c in cases if c["code"] not in RETIRED_CODES]
    experimental = sum(c["spectrum"]["data_source_type"] == "experimental_nmrexp" for c in active)
    lines = [
        "# 氢谱题库标注一致性审计（2026-12-14 建立，2026-12-26 更新）",
        "",
        "由 `backend/scripts/audit_nmrexp_assignments.py` 自动生成，**只读，不修改数据**。",
        "检查范围包括基础题和导入快照。零告警只说明通过下列规则，逐峰归属与结构唯一性仍需人工复核。",
        "",
        f"- 在用 {len(active):,} 道，其中实验题 {experimental} 道、模拟题 {len(active) - experimental} 道，告警 {sum(len(f) for _, f in active_flags)} 条。",
        f"- 归档实验题 {sum(c['code'] in RETIRED_CODES for c in cases)} 道，告警 {sum(len(f) for c, f in flagged if c['code'] in RETIRED_CODES)} 条。",
        "- 含归档题的统计为 " + "，".join(f"{k} {v} 条" for k, v in sorted(kinds.items())) + "。",
        "- 复核 EXP-17 与 EXP-20 后，全部在用实验题均已关联 DOI。10 道频率未注明，EXP-23 还缺溶剂。",
        "",
        "检查项说明：",
        "",
        "- **J**：裂分类型与列出的 J 值个数不符（如 `dd` 只有 1 个 J）。",
        "- **CPL**：偶合对象不互相对应、两个信号都没有报告 J，或两者都报告了 J 却没有相同的值（±1.0 Hz）。2026-12-16 起偶合对象已依据结构核对（`coupling` 字段），剩下的提示是来源数据 J 值本身不一致或只在一侧报告，逐条说明见 REVIEW 第十六节；学生作答时不计分。",
        "- **INT**：积分无法由分子中各原子上的氢组合得到（CH3 必须整组 3H；CH2、NH2 允许拆成 1H + 1H；旋转受阻与非对映异位已考虑）。出现这条通常说明目标结构与谱图不符，是最需要优先核对的一类。",
        "- 2026-12-14 化学审查已对原先 CAT 提示的 35 道题逐峰归属（`app/data/nmrexp_curation_2026-12-14.json`），并下架 EXP-15、NMR-017。",
        "- **J**：2026-12-16 版本的 9 条 J 提示经 2026-12-17 与 NMRexp 原文逐峰比对，并非来源不完整，而是旧解析器只读到第一个 J（`J = 7.5 Hz, 1.6 Hz`、`J = 5.0, J = 2.9 Hz` 等写法）；解析器已修复，7 道题的 9 个峰已按原文补全（`source_fixes.py`）。",
        "- **CAT**：位移类别需要的结构特征在分子里不存在（如无氧分子标成“连氧 α-位”）。这些类别是导入时按 ppm 阈值生成的，解题后会显示给学生，判分已改为按 ppm 区间，不受影响。",
        "",
        "| 题号 | 目标 SMILES | 提示 |",
        "|---|---|---|",
    ]
    for c, f in flagged:
        code = f"{c['code']}（已下架）" if c["code"] in RETIRED_CODES else c["code"]
        lines.append(f"| {code} | `{c['target_smiles']}` | " + "<br>".join(x.replace("|", "\\|") for x in f) + " |")
    lines += [
        "", "## 原始记录复核（2026-12-26 更新）", "",
        "按 DOI 和 RDKit 规范结构匹配 [NMRexp](https://huggingface.co/datasets/structure-epflai/nmrexp) 的 "
        "`ml_ready/train`，行号从 0 开始。保留文献实验峰表与教学归属的区别。", "",
        "- ADV-178（13118）原文 `6.72 (d, J = 3.2 Hz，1H)`，修复全角逗号造成的漏读。",
        "- ADV-719（15557）原文 `7.58 (dt, 2H, J = 8.7 Hz, J = 8.7 Hz, 2.1 Hz)`，重复值只列一次。",
        "- ADV-010（8033）、ADV-107（8571）、ADV-675（15188）的原文与表中异常一致，无法唯一修正，暂时下架。ADV-519 积分不匹配，暂时下架。",
        "- ADV-253（13395，[论文](https://doi.org/10.1039/c6gc03066a)）总氢数吻合，但参考结构只有 3 个芳氢，7.02–7.39 ppm 有四组各 1H，另有 10.01 ppm 单峰和 3.80 ppm 的 3H 双峰（2.5 Hz）。暂时下架，保留原始记录，等待原谱及独立归属。该疑点超出自动积分检查的范围。",
        "- 23 道题的 29 组宽单峰已按 NMRexp 原文恢复。27 组原记作 m，另 2 组缺少峰宽标记。原始行号及峰文本见精校文件的 source_broad_singlets。宽峰本身不能证明发生交换。",
        "- ADV-039（8222，[补充材料](https://doi.org/10.1021/jacs.5b05252.s001) S3、S42）的 6.20 和 3.87 ppm 分别为 1H 和 2H 宽单峰。与桥连 NH 和芳胺 NH₂ 的对应是教学推断。",
        "- ADV 配对要求两侧 J 值相差不超过 0.35 Hz。含氢重原子图距离为 0 或 1 时允许配对，"
        "图距离为 2 时要求对应的两个 J 值都不超过 3 Hz。位移和原子归属仍是教学推断。",
        "", "## 旧题复核记录（2026-12-17）", "",
        "2026-12-22 撤下以下前四题中双方没有共同 J 值支持的连线。NMR-173 的差值恰为 1.0 Hz，按原容差保留。所有实验读数保持不变。", "",
    ]
    lines += [f"- **{code}**：{note}" for code, note in VERIFIED.items()]
    lines += ["- **EXP-15、NMR-017**：已下架，恢复前需要核对原始文献。"]
    REPORT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"wrote {REPORT}")


if __name__ == "__main__":
    main()
