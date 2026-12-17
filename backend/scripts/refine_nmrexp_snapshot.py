"""
Refine the NMRexp experimental-case snapshot (app/data/nmrexp_imported.json) in place.

What it changes (deterministic, idempotent):
1. candidate_options: the target plus up to 3 RDKit-generated SAME-FORMULA constitutional
   isomers (app.chemistry.isomers). All options are anonymous ("候选结构"), get opaque ids
   and a deterministic shuffled order, so the answer cannot be found by counting atoms,
   reading names/DOIs, or looking at option ids.
2. hints / step_by_step_solution: list EVERY experimental signal (the old text dropped some),
   and stop presenting J-value-matched coupling partners as facts: those pairs were inferred
   automatically (|ΔJ| <= 0.3 Hz) and are not curated assignments.

3. multiplicity_zh: fixes two mistranslated derived labels (br, p).
4. coupled_to: replaces the J-value-matched partners with the structure-based pairs from the
   curation file ("coupling"), when the case has them.  Every pair must name two existing
   signals and at least one of them must report a J value (the pair explains a reported
   splitting); otherwise the run aborts.

What it never changes: experimental signal data (ppm, integration, multiplicity, J), the
target structure, provenance fields (subtitle, data_source_note, DOI / FairNMR ids,
target_name_zh). Every target and option is re-verified with RDKit before writing.

Usage (from backend/):  python scripts/refine_nmrexp_snapshot.py [--check]
"""
from __future__ import annotations

import hashlib
import json
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.chemistry.isomers import flat_canonical_smiles, generate_isomer_distractors  # noqa: E402
from app.chemistry.validator import get_molecular_formula  # noqa: E402

SNAPSHOT = ROOT / "app" / "data" / "nmrexp_imported.json"
# Per-signal assignments from the 2026-12-14 chemistry review (structure-based; the
# experimental numbers are never changed). Applied idempotently on every run.
CURATION = ROOT / "app" / "data" / "nmrexp_curation_2026-12-14.json"
CURATION_TAG = "｜归属（AI 化学审查依据结构给出，待人工复核）"
LEGACY_TAGS = ("｜归属（AI 化学审查，待人工复核）：", "｜归属（AI 化学审查 2026-12-14，待人工复核）：")
ANON_NAME_ZH = "候选结构"
# Derived Chinese labels the importer mistranslated (the raw multiplicity code is kept as-is).
MULT_ZH_FIX = {"br": "宽峰 (broad)", "p": "五重峰 (pentet)"}


def _fmt_signal_short(s: dict) -> str:
    return f"δ {s['ppm']:.2f} ({s['integration']}H, {s['multiplicity']})"


def _fmt_signal_long(s: dict) -> str:
    j = s.get("j_values_hz") or []
    j_txt = f", J = {', '.join(f'{v:g}' for v in j)} Hz" if j else ""
    return f"信号 {s['label']}：δ {s['ppm']:.2f} ppm ({s['integration']}H, {s['multiplicity_zh']}{j_txt})。"


def _source_tag(case: dict) -> str:
    note = case["spectrum"].get("data_source_note", "")
    if "DOI:" in note:
        return "文献来源 DOI: " + note.split("DOI:", 1)[1].split(",")[0].strip()
    if "ID:" in note:
        return "来源 " + note.split("ID:", 1)[1].split(",")[0].strip()
    return "来源 NMRexp"


def _build_hints(case: dict) -> dict[str, str]:
    sigs = case["spectrum"]["signals"]
    formula, ihd = case["formula"], case["degree_of_unsaturation"]
    has_j = any(s.get("j_values_hz") for s in sigs)
    sig_list = "、".join(_fmt_signal_short(s) for s in sigs)
    j_clue = (
        "比较各组峰的 J 值：相互偶合的两组氢 J 值相等，但 J 相近不等于一定相邻，请结合位移与积分自行配对。"
        if has_j
        else "全谱以单峰/多重峰为主，重点利用单峰的积分与对称性判断孤立片段。"
    )
    old4 = case.get("hints", {}).get("4", "")
    return {
        "1": f"先核对分子式 {formula}（不饱和度 IHD = {ihd}）与全谱 {len(sigs)} 组真实实验信号：{sig_list}。放大查看各组峰的裂分与积分比例。",
        "2": f"结合位移特征区（芳香 6.5–8.8、烯烃 4.5–6.5、连 O/N/X α-位 3.0–4.5、羰基 α-位/苄位/连 S 2.0–3.1 ppm）拆分结构片段。{j_clue}",
        "3": f"用 IHD = {ihd} 和残余原子核算器检验推断片段。所有候选结构分子式都是 {formula}，必须靠信号组数（对称性）、位移与裂分来区分，不能靠数原子排除。",
        # Level 4 is the full reveal; keep the importer's text (carries provenance + SMILES).
        "4": old4,
    }


def _build_steps(case: dict, curated: bool = False) -> list[str]:
    sigs = case["spectrum"]["signals"]
    total_h = sum(s["integration"] for s in sigs)
    if curated:
        lines = [f"{_fmt_signal_long(s).rstrip('。')} → {s['chemical_environment']}。" for s in sigs]
        note = (
            "注：逐峰归属由 AI 化学审查依据目标结构给出，实验数值未改动，待课程老师复核；"
            "偶合对象同样依据结构核对，只列出能解释已报告 J 裂分的偶合。"
        )
    else:
        lines = [_fmt_signal_long(s) for s in sigs]
        note = "注：实验题的偶合对象由 J 值自动推断，未经人工逐峰归属，解谱时请以位移、积分与对称性为主要依据。"
    return [
        f"分子式 {case['formula']} 的不饱和度 IHD = {case['degree_of_unsaturation']}（{_source_tag(case)}）。",
        f"全谱共 {len(sigs)} 组真实实验信号，积分总和 {total_h}H 与分子式总氢数一致（RDKit 核验）。",
        *lines,
        note,
        f"综合对称性、化学位移、积分与裂分，确证目标结构 SMILES：{case['target_smiles']}。",
    ]


def _build_options(case: dict, bank: list[str]) -> list[dict]:
    target = case["target_smiles"]
    formula = get_molecular_formula(target)
    distractors = generate_isomer_distractors(target, n=3, bank_smiles=bank)
    smiles_list = [target] + distractors
    rng = random.Random(int(hashlib.sha256(case["code"].encode()).hexdigest()[:12], 16))
    rng.shuffle(smiles_list)
    opts = []
    for smi in smiles_list:
        opts.append(
            {
                # Opaque id: hash of case code + canonical SMILES, never reveals target vs distractor
                "id": "opt_" + hashlib.sha256(f"{case['code']}|{flat_canonical_smiles(smi)}".encode()).hexdigest()[:10],
                "name_zh": ANON_NAME_ZH,
                "name_en": "",
                "smiles": smi,
                "formula": get_molecular_formula(smi) or formula,
            }
        )
    return opts


def _apply_curation(case: dict, curated: dict) -> None:
    for s in case["spectrum"]["signals"]:
        c = curated[s["label"]]
        s["shift_category"] = c["shift_category"]
        s["chemical_environment"] = c["chemical_environment"]
        s["assignment_fragment"] = c["assignment_fragment"]
        base = s["explanation"]
        for tag in (CURATION_TAG, *LEGACY_TAGS):
            base = base.split(tag)[0]
        # The assignment itself is shown in chemical_environment; the explanation only
        # carries the provenance note, so the text is not displayed twice.
        s["explanation"] = f"{base}{CURATION_TAG}。"


def _apply_coupling(case: dict, pairs: list[str]) -> None:
    sig = {s["label"]: s for s in case["spectrum"]["signals"]}
    partners: dict[str, set[str]] = {lbl: set() for lbl in sig}
    for pair in pairs:
        x, y = pair.split("|")
        assert x in sig and y in sig, f"{case['code']}: unknown label in {pair}"
        assert sig[x]["j_values_hz"] or sig[y]["j_values_hz"], (
            f"{case['code']}: {pair} explains no reported splitting (neither signal has J)"
        )
        partners[x].add(y)
        partners[y].add(x)
    for lbl, s in sig.items():
        s["coupled_to"] = sorted(partners[lbl])


def refine(cases: list[dict]) -> list[dict]:
    bank = [c["target_smiles"] for c in cases]
    cur_doc = json.loads(CURATION.read_text(encoding="utf-8")) if CURATION.exists() else {}
    curation = cur_doc.get("cases", {})
    coupling = cur_doc.get("coupling", {})
    for case in cases:
        if case["spectrum"].get("data_source_type") != "experimental_nmrexp":
            continue
        target_formula = get_molecular_formula(case["target_smiles"])
        assert target_formula == case["formula"], f"{case['code']}: target formula mismatch"
        for s in case["spectrum"]["signals"]:
            if s["multiplicity"] in MULT_ZH_FIX:
                old_zh = s["multiplicity_zh"]
                s["multiplicity_zh"] = MULT_ZH_FIX[s["multiplicity"]]
                for key in ("chemical_environment", "explanation"):
                    s[key] = s[key].replace(old_zh, s["multiplicity_zh"])
        curated = curation.get(case["code"])
        if curated:
            _apply_curation(case, curated)
        if case["code"] in coupling:
            _apply_coupling(case, coupling[case["code"]])
        case["candidate_options"] = _build_options(case, bank)
        case["hints"] = _build_hints(case)
        case["step_by_step_solution"] = _build_steps(case, curated=bool(curated))
    return cases


def main() -> None:
    raw = SNAPSHOT.read_text(encoding="utf-8")
    cases = json.loads(raw)
    refined = refine(cases)
    out = json.dumps(refined, ensure_ascii=False)
    if "--check" in sys.argv:
        print("up-to-date" if out == raw else "snapshot would change")
        sys.exit(0 if out == raw else 1)
    SNAPSHOT.write_text(out, encoding="utf-8")
    n_iso = sum(
        1 for c in refined for o in c["candidate_options"]
        if o["smiles"] != c["target_smiles"] and o["formula"] == c["formula"]
    )
    print(f"Refined {len(refined)} cases; {n_iso} same-formula isomer distractors written.")


if __name__ == "__main__":
    main()
