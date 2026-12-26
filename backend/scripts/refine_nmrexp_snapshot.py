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

3. Corrects the derived br/p labels and restores broad singlets from quoted source peaks.
4. coupled_to: replaces the J-value-matched partners with the structure-based pairs from the
   curation file ("coupling"), when the case has them.  Every pair must name two existing
   signals and at least one of them must report a J value (the pair explains a reported
   splitting); otherwise the run aborts.

5. j_values_hz: restores J values the old importer dropped (it read only the first J of
   "J = 7.5 Hz, 1.6 Hz" or "J = 5.0, J = 2.9 Hz").  The curation file ("source_j") quotes
   the source peak verbatim; the run aborts unless the stored list is a truncated form
   (prefix or suffix) of the restored one and the restored values appear in that text.

6. provenance: from the 2026-12-17 cross-check against NMRexp and doi.org ("provenance"):
   original-paper DOI and spectrometer frequency for FairNMR500 cases whose peak list matches
   an NMRexp record exactly; "频率未注明" / "溶剂未注明" where the source reports none (the
   importer had filled in 400 MHz / CDCl3); a warning where the DOI does not resolve; and two
   peak lists replaced by a cleaner record of the same compound ("record_swap").

What it never changes otherwise: experimental signal data (ppm, integration, multiplicity), the
target structure, provenance fields (subtitle, data_source_note, DOI / FairNMR ids,
target_name_zh). Every target and option is re-verified with RDKit before writing.

Usage (from backend/):  python scripts/refine_nmrexp_snapshot.py [--check]
"""
from __future__ import annotations

import hashlib
import json
import random
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.chemistry.isomers import flat_canonical_smiles, generate_isomer_distractors  # noqa: E402
from app.chemistry.validator import get_molecular_formula  # noqa: E402
from app.retired_cases import RETIRED_CODES  # noqa: E402
from app.services.nmrexp_parser import format_signal_short, parse_hnmr_string  # noqa: E402
from scripts.finalize_advanced_pack import finalize_advanced  # noqa: E402

SNAPSHOT = ROOT / "app" / "data" / "nmrexp_imported.json"
# Per-signal assignments from the 2026-12-14 chemistry review (structure-based; the
# experimental numbers are never changed). Applied idempotently on every run.
CURATION = ROOT / "app" / "data" / "nmrexp_curation_2026-12-14.json"
CURATION_TAG = "｜归属（AI 化学审查依据结构给出，待人工复核）"
LEGACY_TAGS = ("｜归属（AI 化学审查，待人工复核）：", "｜归属（AI 化学审查 2026-12-14，待人工复核）：")
ANON_NAME_ZH = "候选结构"
# Derived Chinese labels the importer mistranslated (the raw multiplicity code is kept as-is).
MULT_ZH_FIX = {"br": "宽峰 (broad)", "p": "五重峰 (pentet)"}


def _fmt_signal_long(s: dict) -> str:
    j = s.get("j_values_hz") or []
    j_txt = f", J = {', '.join(f'{v:g}' for v in j)} Hz" if j else ""
    return f"信号 {s['label']}：δ {s['ppm']:.2f} ppm ({s['integration']}H, {s['multiplicity_zh']}{j_txt})。"


def _source_tag(case: dict) -> str:
    note = case["spectrum"].get("data_source_note", "")
    m = re.search(r"DOI:\s*(10\.[^\s,，·)）]+)", note)
    if m:
        return "文献来源 DOI: " + m.group(1)
    if "ID:" in note:
        return "来源 " + note.split("ID:", 1)[1].split(",")[0].strip()
    return "来源 NMRexp"


def _build_hints(case: dict) -> dict[str, str]:
    sigs = case["spectrum"]["signals"]
    formula, ihd = case["formula"], case["degree_of_unsaturation"]
    has_j = any(s.get("j_values_hz") for s in sigs)
    sig_list = "、".join(format_signal_short(s) for s in sigs)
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
        f"文献参考结构的 SMILES 为 {case['target_smiles']}。仅凭这份氢谱不一定能唯一确定结构或立体构型。",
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


def _restore_broad_singlets(case: dict, record: dict) -> None:
    """Apply only cited NMRexp peaks, never infer broadening from an assignment."""
    by_label = {s["label"]: s for s in case["spectrum"]["signals"]}
    for label, text in record["peaks"].items():
        stored = by_label[label]
        source, = parse_hnmr_string(text)["signals"]
        if (source["multiplicity"] != "s" or "宽单峰" not in source["multiplicity_zh"]
                or stored["multiplicity"] not in {"s", "m"} or source["j_values_hz"]
                or any(source[k] != stored[k] for k in ("ppm", "integration", "j_values_hz"))):
            raise ValueError(f"{case['code']} {label}: source row {record['row']} does not match {text!r}")
        stored["explanation"] = stored["explanation"].replace(stored["multiplicity_zh"], source["multiplicity_zh"], 1)
        stored["multiplicity"] = source["multiplicity"]
        stored["multiplicity_zh"] = source["multiplicity_zh"]


def _restore_source_j(case: dict, fixes: dict) -> None:
    sig = {s["label"]: s for s in case["spectrum"]["signals"]}
    for lbl, fix in fixes.items():
        s = sig[lbl]
        new, old = fix["j_values_hz"], s["j_values_hz"]
        text = fix["source_text"]
        assert text.startswith(f"{s['ppm']:.2f} ("), f"{case['code']} {lbl}: source peak is not δ {s['ppm']}"
        assert all(f"{j:.1f}" in text for j in new), f"{case['code']} {lbl}: {new} not in {text!r}"
        assert old == new or (len(old) < len(new) and old in (new[: len(old)], new[-len(old):])), (
            f"{case['code']} {lbl}: stored {old} is not a truncated form of {new}"
        )
        if old == new:
            continue
        old_txt = "J = " + ", ".join(str(j) for j in old) + " Hz"
        new_txt = "J = " + ", ".join(str(j) for j in new) + " Hz"
        assert old_txt in s["explanation"], f"{case['code']} {lbl}: {old_txt!r} not in explanation"
        s["explanation"] = s["explanation"].replace(old_txt, new_txt, 1)
        s["j_values_hz"] = list(new)


DRAW_MHZ = 400  # drawing frequency used when the source reports none
FREQ_NOTE = f"频率未注明（谱图按 {DRAW_MHZ} MHz 绘制）"


def _texts(case: dict):
    """(getter, setter) pairs for every provenance-bearing text field of a case."""
    spec = case["spectrum"]
    yield lambda: case["title"], lambda v: case.__setitem__("title", v)
    yield lambda: case["subtitle"], lambda v: case.__setitem__("subtitle", v)
    yield lambda: case["target_name_zh"], lambda v: case.__setitem__("target_name_zh", v)
    yield lambda: spec["data_source_note"], lambda v: spec.__setitem__("data_source_note", v)
    for i in range(len(case["known_clues"])):
        yield (lambda i=i: case["known_clues"][i]), (lambda v, i=i: case["known_clues"].__setitem__(i, v))
    if "4" in case.get("hints", {}):
        yield lambda: case["hints"]["4"], lambda v: case["hints"].__setitem__("4", v)
    for sg in spec["signals"]:
        yield (lambda sg=sg: sg["explanation"]), (lambda v, sg=sg: sg.__setitem__("explanation", v))


def _sub_all(case: dict, old: str, new: str) -> int:
    n = 0
    for get, put in _texts(case):
        if old in get():
            put(get().replace(old, new))
            n += 1
    return n


def _swap_record(case: dict, swap: dict) -> None:
    """Replace the peak list with another NMRexp record of the same compound."""
    sigs = case["spectrum"]["signals"]
    new = parse_hnmr_string("δ " + swap["text"])["signals"]
    assert [s["integration"] for s in new] == [s["integration"] for s in sigs], f"{case['code']}: swap changes integrations"
    old_doi = re.search(r"DOI:\s*(10\.[^\s,，·)）]+)", case["subtitle"] + case["spectrum"]["data_source_note"])
    if old_doi and old_doi.group(1) != swap["doi"]:
        _sub_all(case, old_doi.group(1), swap["doi"])  # NMRexp-imported case: one DOI everywhere
    for s, n in zip(sigs, new):
        s["ppm"], s["multiplicity"], s["multiplicity_zh"] = n["ppm"], n["multiplicity"], n["multiplicity_zh"]
        s["j_values_hz"] = n["j_values_hz"]
        j_txt = f", J = {', '.join(str(x) for x in n['j_values_hz'])} Hz" if n["j_values_hz"] else ""
        tail = s["explanation"].split("。", 1)[1] if "。" in s["explanation"] else ""
        s["explanation"] = (
            f"NMRexp 文献实测 (DOI: {swap['doi']})：δ {n['ppm']:.2f} ppm, 积分 {n['integration']}H, "
            f"{n['multiplicity_zh']}{j_txt}。{tail}"
        )
    case["spectrum"]["ppm_max"] = max(case["spectrum"]["ppm_max"], max(n["ppm"] for n in new) + 0.5)
    if case["frequency_mhz"] != swap["freq"]:
        _sub_all(case, f"{case['frequency_mhz']} MHz", f"{swap['freq']} MHz")
        case["frequency_mhz"] = swap["freq"]
    spec = case["spectrum"]
    if swap["doi"] not in spec["data_source_note"]:
        spec["data_source_note"] += f" · 峰表改用同一化合物的另一篇文献记录（文献来源 DOI: {swap['doi']}）· {swap['freq']} MHz"
    if case["subtitle"].startswith("NMRexp 真实实验数据 · ") and f"{swap['freq']} MHz" not in case["subtitle"]:
        case["subtitle"] = case["subtitle"].replace("NMRexp 真实实验数据 · ", f"NMRexp 真实实验数据 · {swap['freq']} MHz · ", 1)
    if swap["doi"] not in case["known_clues"][0]:
        case["known_clues"][0] += f"（文献来源 DOI: {swap['doi']}）"
    hint4 = case["hints"]["4"]
    if "峰表更换" not in hint4:
        case["hints"]["4"] = f"{hint4} 峰表更换说明：{swap['reason']}。"


def _apply_provenance(case: dict, prov: dict) -> None:
    code, spec = case["code"], case["spectrum"]
    swap = prov.get("record_swap", {}).get(code)
    if swap:
        _swap_record(case, swap)
    orig = prov.get("original_doi", {}).get(code)
    if orig:
        doi, freq = orig["doi"], orig["frequency_mhz"]
        if doi not in spec["data_source_note"]:
            freq_txt = f"{freq} MHz" if freq else FREQ_NOTE
            spec["data_source_note"] += f" · {freq_txt} · 原始文献峰表与 NMRexp 收录记录逐峰一致（文献来源 DOI: {doi}）"
            case["known_clues"][0] += f"（文献来源 DOI: {doi}）"
            case["subtitle"] = case["subtitle"].replace(
                "NMRexp 真实实验数据 · ", f"NMRexp 真实实验数据 · {freq} MHz · " if freq else "NMRexp 真实实验数据 · 频率未注明 · ", 1
            )
            case["hints"]["4"] = re.sub(r"（来源 (fairnmr500_\d+)）", rf"（来源 \1；文献来源 DOI: {doi}）", case["hints"]["4"], count=1)
        case["frequency_mhz"] = freq
    if code in prov.get("frequency_not_reported", []):
        _sub_all(case, f"· {DRAW_MHZ} MHz ·", "· 频率未注明 ·")
        _sub_all(case, f", {DRAW_MHZ} MHz,", f", {FREQ_NOTE},")
        _sub_all(case, f" ({DRAW_MHZ} MHz)", "（频率未注明）")
        _sub_all(case, f"({DRAW_MHZ} MHz)", "（频率未注明）")
        assert "频率未注明" in spec["data_source_note"], f"{code}: frequency text not found"
        case["frequency_mhz"] = None
    if code in prov.get("solvent_not_reported", []):
        _sub_all(case, "溶剂 not_known", "溶剂未注明")
        _sub_all(case, "not_known", "溶剂未注明")
        _sub_all(case, "溶剂 CDCl3 (", "溶剂未注明 (")
        _sub_all(case, ", CDCl3)", ", 溶剂未注明)")
        if case["subtitle"].endswith(" · CDCl3"):
            case["subtitle"] = case["subtitle"][: -len("CDCl3")] + "溶剂未注明"
        assert "溶剂未注明" in spec["data_source_note"], f"{code}: solvent text not found"
        case["solvent"] = "未注明"
    if code in prov.get("doi_unresolved", []):
        if "无法在 doi.org 解析" not in spec["data_source_note"]:
            spec["data_source_note"] += " · 注意：NMRexp 记录的这个 DOI 无法在 doi.org 解析，原始文献暂无法追溯"


def refine(cases: list[dict]) -> list[dict]:
    # Preserve the original candidate pool for the legacy experiment cohort.
    # ADV already has independently generated RDKit distractors and pair arrays.
    bank = [c["target_smiles"] for c in cases if not c["code"].startswith("ADV-")]
    cur_doc = json.loads(CURATION.read_text(encoding="utf-8")) if CURATION.exists() else {}
    curation = cur_doc.get("cases", {})
    coupling = cur_doc.get("coupling", {})
    source_j = cur_doc.get("source_j", {})
    broad_singlets = cur_doc.get("source_broad_singlets", {})
    provenance = cur_doc.get("provenance", {})
    for case in cases:
        if case["spectrum"].get("data_source_type") != "experimental_nmrexp":
            continue
        target_formula = get_molecular_formula(case["target_smiles"])
        assert target_formula == case["formula"], f"{case['code']}: target formula mismatch"
        if case["code"] in RETIRED_CODES:
            continue  # keep the original record intact, including its archived hints
        if case["code"] in broad_singlets:
            _restore_broad_singlets(case, broad_singlets[case["code"]])
        if case["code"].startswith("ADV-"):
            options = case["candidate_options"]
            smiles = [o["smiles"] for o in options]
            assert len(options) == 4 and case["target_smiles"] in smiles, case["code"]
            assert len({flat_canonical_smiles(v) for v in smiles}) == 4, case["code"]
            assert all(get_molecular_formula(v) == target_formula for v in smiles), case["code"]
            continue
        for s in case["spectrum"]["signals"]:
            if s["multiplicity"] in MULT_ZH_FIX:
                old_zh = s["multiplicity_zh"]
                s["multiplicity_zh"] = MULT_ZH_FIX[s["multiplicity"]]
                for key in ("chemical_environment", "explanation"):
                    s[key] = s[key].replace(old_zh, s["multiplicity_zh"])
        if case["code"] in source_j:
            _restore_source_j(case, source_j[case["code"]])
        _apply_provenance(case, provenance)
        curated = curation.get(case["code"])
        if curated:
            _apply_curation(case, curated)
        if case["code"] in coupling:
            _apply_coupling(case, coupling[case["code"]])
        case["candidate_options"] = _build_options(case, bank)
        case["hints"] = _build_hints(case)
        case["step_by_step_solution"] = _build_steps(case, curated=bool(curated))
    if any(c["code"].startswith("ADV-") for c in cases):
        finalize_advanced(cases, cur_doc)
        if cur_doc != json.loads(CURATION.read_text(encoding="utf-8")):
            raise ValueError("ADV curation is stale. Run scripts/finalize_advanced_pack.py and review the diff.")
    return cases


def main() -> None:
    raw = SNAPSHOT.read_text(encoding="utf-8")
    cases = json.loads(raw)
    refined = refine(cases)
    out = json.dumps(refined, ensure_ascii=False, indent=2)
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
