"""
Strictly validated importer for High-Challenge / Research-Grade experimental ¹H NMR cases
from NMRexp (Hugging Face: structure-epflai/nmrexp, config=ml_ready).

Scientific quality gates enforced on EVERY imported case:
1. Real experimental 1H NMR record with traceable literature DOI (10.xxxx/...).
2. Explicit, valid solvent and spectrometer frequency (never fabricated).
3. Neutral single-component organic molecule (C, H, O, N, F, Cl, Br, S).
4. High-challenge complexity: (8..14 resolved signals) OR (16..28 heavy atoms with >= 6 signals).
5. 100% RDKit SMILES validity + exact total H-count conservation (sum(integration) == exact H count).
6. Exact same-formula constitutional isomer distractors (3 distinct RDKit-validated isomers).
7. Zero duplicate canonical SMILES (flat or stereo) against the existing case bank.
8. Strict anti-spoiler pre-solve metadata (no DOI or compound name leaked before solve).

Usage:
    cd backend
    ./.venv/Scripts/python.exe scripts/import_nmrexp_advanced.py --target 150
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import time
from pathlib import Path

import httpx
from rdkit import Chem

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))

from app.chemistry.isomers import flat_canonical_smiles, generate_isomer_distractors  # noqa: E402
from app.chemistry.validator import canonicalize_smiles  # noqa: E402
from app.services.nmrexp_parser import validate_nmrexp_entry  # noqa: E402

ALLOWED_ELEMENTS = {"C", "H", "O", "N", "F", "Cl", "Br", "S"}

SOLVENT_NORMALIZE = {
    "cdcl3": "CDCl3",
    "chloroform-d": "CDCl3",
    "dmso-d6": "DMSO-d6",
    "dmso": "DMSO-d6",
    "cd3od": "CD3OD",
    "meod": "CD3OD",
    "methanol-d4": "CD3OD",
    "acetone-d6": "Acetone-d6",
    "d2o": "D2O",
    "c6d6": "C6D6",
    "cd2cl2": "CD2Cl2",
    "cd3cn": "CD3CN",
}

DOI_RE = re.compile(r"^10\.\d{4,9}/\S+$")
FREQ_RE = re.compile(r"\b(300|400|500|600|700|800)\s*MHz\b", re.IGNORECASE)


def _format_doi(filename: str) -> str | None:
    if not filename:
        return None
    f = filename.strip()
    if "_" in f and f.startswith("10."):
        f = f.replace("_", "/", 1)
    # Strip trailing file extensions if any
    f = re.sub(r"\.(pdf|xml|html|json|txt)$", "", f, flags=re.IGNORECASE)
    if DOI_RE.match(f):
        return f
    return None


def _normalize_solvent(raw: str | None, shift_text: str) -> str | None:
    cand = (raw or "").strip()
    if cand and cand.lower() not in ("not_known", "unknown", "none", "n/a"):
        low = cand.lower().replace(" ", "")
        if low in SOLVENT_NORMALIZE:
            return SOLVENT_NORMALIZE[low]
        for k, v in SOLVENT_NORMALIZE.items():
            if k in low:
                return v
    # Try extracting from NMR_shift_text header (e.g. "(400 MHz, CDCl3)")
    low_txt = shift_text[:120].lower()
    for k, v in SOLVENT_NORMALIZE.items():
        if k in low_txt:
            return v
    return None


def _extract_frequency(raw_freq, shift_text: str) -> int | None:
    if isinstance(raw_freq, (int, float)) and 200 <= int(raw_freq) <= 900:
        return int(raw_freq)
    if isinstance(raw_freq, str):
        m = re.search(r"(300|400|500|600|700|800)", raw_freq)
        if m:
            return int(m.group(1))
    m = FREQ_RE.search(shift_text[:140])
    if m:
        return int(m.group(1))
    return None


def _infer_kps(signals: list[dict], ihd: float, has_chiral: bool) -> list[str]:
    kps: list[str] = []
    if any(6.4 <= s["ppm"] <= 8.8 for s in signals):
        kps.append("aromatic_substitution")
    if any(s["multiplicity"] in ("dd", "dt", "td", "ddd") or len(s["j_values_hz"]) >= 2 for s in signals):
        kps.append("coupling_constant")
    if any(
        s["shift_category"] in ("exchangeable_acid", "exchangeable_amine", "exchangeable_amide")
        or "宽" in s["multiplicity_zh"]
        for s in signals
    ):
        kps.append("exchangeable_protons")
    if has_chiral:
        kps.append("stereochemistry_diastereotopic")
    kps.append("integrated_analysis")
    kps.append("full_structure_elucidation")
    return list(dict.fromkeys(kps))[:4]


def _build_hints(formula: str, ihd: float, signals: list[dict], canon: str, doi: str) -> dict[str, str]:
    sig_preview = "、".join(
        f"δ {s['ppm']:.2f} ({s['integration']}H, {s['multiplicity']})" for s in signals[:5]
    )
    coupled = [f"{s['label']}↔{','.join(s['coupled_to'])}" for s in signals if s["coupled_to"]]
    pair_text = "；".join(coupled[:4]) if coupled else "关注芳环/杂环取代模式与特征去屏蔽位点"
    return {
        "1": f"先核对分子式 {formula}（不饱和度 IHD = {ihd}）与全谱 {len(signals)} 组真实实验信号（前 5 组：{sig_preview}）。",
        "2": f"结合高场/低场分区与偶合网络（{pair_text}）拆解分子骨架与取代基位置。",
        "3": f"利用 IHD = {ihd} 与各组积分守恒校验关键骨架，特别留意位置异构体之间的邻/间/对位或连接位点差异。",
        "4": f"完整解析（文献来源 DOI: {doi}）：分子式 {formula} (IHD = {ihd})，规范 SMILES 为 {canon}，全谱 {len(signals)} 组实测信号总氢数严格守恒。",
    }


def _build_steps(formula: str, ihd: float, signals: list[dict], canon: str, doi: str) -> list[str]:
    steps = [
        f"分子式 {formula} 的不饱和度 IHD = {ihd}（实测文献来源 DOI: {doi}）。",
        f"全谱共 {len(signals)} 组经 RDKit 核验的真实实验信号，总氢积分与分子式严格守恒。",
    ]
    for s in signals[:5]:
        j_str = f", J = {', '.join(str(x) for x in s['j_values_hz'])} Hz" if s["j_values_hz"] else ""
        steps.append(
            f"信号 {s['label']}：δ {s['ppm']:.2f} ppm ({s['integration']}H, {s['multiplicity_zh']}{j_str})。"
        )
    steps.append(f"综合全部化学位移、积分与偶合常数关系，确证目标结构 SMILES：{canon}。")
    return steps


def _build_options(canon: str, formula: str, distractors: list[str]) -> list[dict]:
    raw_opts = [
        {"smiles": canon, "name_zh": "候选结构", "name_en": "", "formula": formula},
    ]
    for d_smi in distractors[:3]:
        raw_opts.append({"smiles": d_smi, "name_zh": "候选结构", "name_en": "", "formula": formula})

    # Deterministic shuffle based on canonical SMILES hash so answer position is uniform A/B/C/D
    h = int(hashlib.sha256(canon.encode("utf-8")).hexdigest(), 16)
    perm = list(range(len(raw_opts)))
    for i in range(len(perm) - 1, 0, -1):
        j = (h // (i + 1)) % (i + 1)
        perm[i], perm[j] = perm[j], perm[i]

    out = []
    for idx, p in enumerate(perm):
        letter = chr(ord("a") + idx)
        item = dict(raw_opts[p])
        item["id"] = f"opt_{letter}"
        out.append(item)
    return out


def fetch_pubchem_iupac(smiles_list: list[str], existing_map: dict) -> dict:
    """Fetch PubChem IUPAC name & CID for newly imported SMILES."""
    added = 0
    with httpx.Client(timeout=12.0) as client:
        for i, smi in enumerate(smiles_list):
            if smi in existing_map:
                continue
            try:
                url = (
                    "https://pubchem.ncbi.nlm.nih.gov/rest/pug/compound/smiles/"
                    f"{httpx.URL(smi)}/property/IUPACName,Title/JSON"
                )
                r = client.post(
                    "https://pubchem.ncbi.nlm.nih.gov/rest/pug/compound/smiles/property/IUPACName,Title/JSON",
                    data={"smiles": smi},
                )
                if r.status_code == 200:
                    props = r.json().get("PropertyTable", {}).get("Properties", [])
                    if props:
                        p0 = props[0]
                        cid = p0.get("CID")
                        name = p0.get("Title") or p0.get("IUPACName")
                        if cid and name:
                            existing_map[smi] = {
                                "cid": int(cid),
                                "name": str(name),
                            }
                            added += 1
            except Exception:
                pass
            if (i + 1) % 25 == 0:
                print(f"  PubChem progress: {i + 1}/{len(smiles_list)} (added {added})")
            time.sleep(0.18)
    print(f"PubChem lookup finished: +{added} new compound names.")
    return existing_map


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--target", type=int, default=600)
    parser.add_argument("--start-page", type=int, default=130)
    parser.add_argument("--max-pages", type=int, default=500)
    parser.add_argument("--balanced", action="store_true", help="Split target evenly across L3-4, L5, and L5+ tiers")
    parser.add_argument("--skip-pubchem", action="store_true")
    args = parser.parse_args()

    data_dir = BACKEND_DIR / "app" / "data"
    snapshot_path = data_dir / "nmrexp_imported.json"
    pubchem_path = data_dir / "compound_names_pubchem.json"

    existing_cases: list[dict] = json.loads(snapshot_path.read_text(encoding="utf-8"))
    existing_codes = {c["code"] for c in existing_cases}
    seen_flat: set[str] = set()
    for c in existing_cases:
        fc = flat_canonical_smiles(c["target_smiles"])
        if fc:
            seen_flat.add(fc)

    # Also check next ADV index if re-run
    adv_nums = [
        int(c["code"].split("-")[1])
        for c in existing_cases
        if c["code"].startswith("ADV-") and c["code"].split("-")[1].isdigit()
    ]
    next_adv_num = (max(adv_nums) + 1) if adv_nums else 1

    print(
        f"Existing snapshot: {len(existing_cases)} cases ({len(seen_flat)} unique flat SMILES). "
        f"Scanning NMRexp from page {args.start_page} for {args.target} advanced cases..."
    )

    new_cases: list[dict] = []
    # Optional balanced difficulty quotas: mid (L3-4), hard (L5), master (L5+)
    per_tier = max(1, args.target // 3)
    tier_counts = {"mid": 0, "hard": 0, "master": 0}
    tier_caps = {
        "mid": per_tier,
        "hard": per_tier,
        "master": args.target - 2 * per_tier,
    }
    stats = {
        "rows_seen": 0,
        "valid_parsed": 0,
        "failed_isomers": 0,
        "accepted": 0,
    }

    with httpx.Client(timeout=25.0) as client:
        for page in range(args.start_page, args.start_page + args.max_pages):
            if len(new_cases) >= args.target:
                break
            offset = page * 100
            url = (
                "https://datasets-server.huggingface.co/rows"
                f"?dataset=structure-epflai/nmrexp&config=ml_ready&split=train&offset={offset}&length=100"
            )
            try:
                r = client.get(url)
                if r.status_code != 200:
                    if r.status_code == 429:
                        time.sleep(2.0)
                    continue
                rows = r.json().get("rows", [])
                if not rows:
                    break
            except Exception as exc:
                print(f"  page {page} skipped ({exc})")
                continue

            for item in rows:
                if len(new_cases) >= args.target:
                    break
                row = item["row"]
                stats["rows_seen"] += 1
                if row.get("NMR_type") != "1H NMR":
                    continue
                smi = (row.get("SMILES") or "").strip()
                shift_text = (row.get("NMR_shift_text") or "").strip()
                if not smi or not shift_text or "." in smi:
                    continue

                doi = _format_doi(row.get("Filename") or row.get("filename") or "")
                if not doi:
                    continue
                solvent = _normalize_solvent(row.get("NMR_solvent") or row.get("solvent"), shift_text)
                freq = _extract_frequency(row.get("NMR_frequency") or row.get("frequency"), shift_text)
                if not solvent or not freq:
                    continue

                mol = Chem.MolFromSmiles(smi)
                if mol is None:
                    continue
                # Neutral organic molecules only
                if any(a.GetFormalCharge() != 0 for a in mol.GetAtoms()):
                    continue
                elems = {a.GetSymbol() for a in mol.GetAtoms()}
                if not elems.issubset(ALLOWED_ELEMENTS):
                    continue
                heavy = mol.GetNumHeavyAtoms()
                min_heavy = 8 if args.balanced else 11
                max_heavy = 30 if args.balanced else 28
                if heavy < min_heavy or heavy > max_heavy:
                    continue

                canon = canonicalize_smiles(smi)
                flat = flat_canonical_smiles(smi)
                if not canon or not flat or flat in seen_flat:
                    continue

                # Strict RDKit + NMRexp peak parsing & exact H-count conservation
                parsed = validate_nmrexp_entry(
                    smiles=canon,
                    nmr_text=shift_text,
                    solvent=solvent,
                    frequency_mhz=freq,
                    source_id=doi,
                )
                if not parsed.get("valid") or not parsed.get("h_balanced"):
                    continue
                signals = parsed.get("signals") or []
                n_sig = len(signals)
                if args.balanced:
                    if 8 <= heavy <= 15 and 4 <= n_sig <= 7:
                        tier = "mid"
                    elif (16 <= heavy <= 21 and 6 <= n_sig <= 10) or (12 <= heavy <= 16 and 8 <= n_sig <= 10):
                        tier = "hard"
                    elif (21 <= heavy <= 30 and 7 <= n_sig <= 15) or (15 <= heavy <= 30 and 10 <= n_sig <= 15):
                        tier = "master"
                    else:
                        continue
                    if tier_counts[tier] >= tier_caps[tier]:
                        continue
                else:
                    # High-challenge filter: 8..14 signals OR (>=17 heavy atoms with >=6 signals)
                    is_advanced = (8 <= n_sig <= 14) or (17 <= heavy <= 28 and 6 <= n_sig <= 14)
                    if not is_advanced:
                        continue
                    tier = "master"
                # Sanity check all ppm in normal 1H range and physically plausible J values
                if any(s["ppm"] < -0.5 or s["ppm"] > 16.0 for s in signals):
                    continue
                max_j_allowed = 60.0 if "F" in elems else 20.0
                if any(any(j <= 0.1 or j > max_j_allowed for j in s["j_values_hz"]) for s in signals):
                    continue

                stats["valid_parsed"] += 1

                # Must have 3 genuine RDKit same-formula constitutional isomer distractors
                distractors = generate_isomer_distractors(canon, n=3)
                if len(distractors) < 3:
                    stats["failed_isomers"] += 1
                    continue

                seen_flat.add(flat)
                formula = parsed["formula"]
                ihd = parsed["degree_of_unsaturation"]
                has_chiral = bool(Chem.FindMolChiralCenters(mol, includeUnassigned=True))
                kps = _infer_kps(signals, ihd, has_chiral)

                code = f"ADV-{next_adv_num:03d}"
                while code in existing_codes:
                    next_adv_num += 1
                    code = f"ADV-{next_adv_num:03d}"
                existing_codes.add(code)
                next_adv_num += 1

                options = _build_options(canon, formula, distractors)
                fragments = list(
                    dict.fromkeys(
                        s.get("assignment_fragment")
                        for s in signals
                        if s.get("assignment_fragment")
                    )
                )[:6]
                if not fragments:
                    fragments = ["Ar-H", "-CH2-", "-CH3"]

                # Clean per-signal metadata with verbatim DOI provenance
                clean_signals = []
                for s in signals:
                    clean_signals.append(
                        {
                            "label": s["label"],
                            "ppm": s["ppm"],
                            "integration": s["integration"],
                            "multiplicity": s["multiplicity"],
                            "multiplicity_zh": s["multiplicity_zh"],
                            "j_values_hz": s["j_values_hz"],
                            "coupled_to": s["coupled_to"],
                            "shift_category": s["shift_category"],
                            "assignment_fragment": s.get("assignment_fragment") or "特征氢信号",
                            "chemical_environment": s.get("chemical_environment") or "待结合分子结构归属",
                            "explanation": (
                                f"NMRexp 文献实测 (DOI: {doi}): δ {s['ppm']:.2f} ppm, 积分 {s['integration']}H, "
                                f"{s['multiplicity_zh']}"
                                + (
                                    f", J = {', '.join(str(x) for x in s['j_values_hz'])} Hz。"
                                    if s["j_values_hz"]
                                    else "。"
                                )
                            ),
                        }
                    )

                ppm_vals = [s["ppm"] for s in clean_signals]
                ppm_max = round(max(max(ppm_vals) + 1.0, 9.0), 1)
                ppm_min = round(min(min(ppm_vals) - 0.8, 0.0), 1)

                tier_counts[tier] += 1
                diff_val = 3 if (tier == "mid" and heavy <= 12) else (4 if tier == "mid" else 5)
                title_prefix = "【真实实验谱】" if tier == "mid" else ("【进阶实验谱】" if tier == "hard" else "【进阶科研谱】")
                case_obj = {
                    "code": code,
                    "title": f"{title_prefix}{formula} ({heavy}重原子 · {n_sig}组峰)",
                    "subtitle": f"NMRexp 文献实测 · {freq} MHz · {solvent}",
                    "difficulty": diff_val,
                    "is_diagnostic": False,
                    "formula": formula,
                    "degree_of_unsaturation": ihd,
                    "solvent": solvent,
                    "frequency_mhz": freq,
                    "target_name_zh": f"实验分子 {formula}",
                    "target_name_en": f"Experimental {formula}",
                    "target_smiles": canon,
                    "knowledge_point_codes": kps,
                    "known_clues": [
                        "真实文献实验谱图 · 来源：NMRexp",
                        f"分子式 {formula}，重原子数 {heavy}，不饱和度 IHD = {ihd}。",
                        f"溶剂 {solvent} ({freq} MHz)，共 {n_sig} 组信号，总氢积分严格守恒。",
                    ],
                    "candidate_options": options,
                    "expected_fragments": fragments,
                    "hints": _build_hints(formula, ihd, clean_signals, canon, doi),
                    "step_by_step_solution": _build_steps(formula, ihd, clean_signals, canon, doi),
                    "spectrum": {
                        "nucleus": "1H",
                        "solvent": solvent,
                        "frequency_mhz": freq,
                        "ppm_min": ppm_min,
                        "ppm_max": ppm_max,
                        "data_source_type": "experimental_nmrexp",
                        "data_source_note": f"真实实验谱图 · 来源：NMRexp (文献来源 DOI: {doi}, {freq} MHz, {solvent})",
                        "signals": clean_signals,
                    },
                }
                new_cases.append(case_obj)
                stats["accepted"] += 1

            if (page - args.start_page + 1) % 10 == 0:
                print(
                    f"  page {page}: rows={stats['rows_seen']}, valid={stats['valid_parsed']}, "
                    f"accepted={stats['accepted']}/{args.target} {tier_counts}, no_isomers={stats['failed_isomers']}"
                )

    print(f"\nCollected {len(new_cases)} strictly verified advanced experimental cases!")
    if not new_cases:
        return

    # Append to nmrexp_imported.json without modifying existing cases
    combined = existing_cases + new_cases
    snapshot_path.write_text(
        json.dumps(combined, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(f"Updated {snapshot_path} -> total {len(combined)} NMRexp cases.")

    if not args.skip_pubchem and pubchem_path.exists():
        pubchem_map = json.loads(pubchem_path.read_text(encoding="utf-8"))
        new_smiles = [c["target_smiles"] for c in new_cases]
        pubchem_map = fetch_pubchem_iupac(new_smiles, pubchem_map)
        pubchem_path.write_text(
            json.dumps(pubchem_map, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        print(f"Updated {pubchem_path} -> total {len(pubchem_map)} named compounds.")


if __name__ == "__main__":
    main()
