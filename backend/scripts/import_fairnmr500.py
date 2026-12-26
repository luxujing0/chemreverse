"""
Batch importer for RDKit-verified undergraduate-friendly real experimental ¹H NMR spectra
from NMRexp (Hugging Face: dptech/FairNMR500).

Usage:
    cd backend
    ./.venv/Scripts/python.exe scripts/import_fairnmr500.py
"""
from __future__ import annotations

import hashlib
import json
import re
import sys
from pathlib import Path

import httpx
from rdkit import Chem

# Ensure backend/app is importable
BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))

from app.chemistry.validator import canonicalize_smiles  # noqa: E402
from app.database import Base, SessionLocal, engine  # noqa: E402
from app.models import Case, Signal, Spectrum  # noqa: E402
from app.seed_data import seed_database  # noqa: E402
from app.services.nmrexp_parser import validate_nmrexp_entry  # noqa: E402
from app.retired_cases import RETIRED_CODES  # noqa: E402
from scripts.curation.source_fixes import ORIGINAL_DOI  # noqa: E402
from scripts.import_paired_carbon import _peak_signature  # noqa: E402


def _infer_kps(signals: list[dict], ihd: float, difficulty: int) -> list[str]:
    kps: list[str] = []
    has_arom = any(6.4 <= s["ppm"] <= 8.8 for s in signals)
    has_exch = any(
        s["shift_category"] in ("exchangeable_acid", "exchangeable_amine")
        or "宽" in s["multiplicity_zh"]
        or "br" in s["multiplicity_zh"].lower()
        for s in signals
    )
    has_j = any(len(s["j_values_hz"]) > 0 for s in signals)
    has_dd = any(s["multiplicity"] in ("dd", "dt", "td", "ddd") for s in signals)

    if has_exch:
        kps.append("exchangeable_protons")
    if has_arom:
        kps.append("aromatic_substitution")
    if has_dd or has_j:
        kps.append("coupling_constant")
    if len(signals) <= 4 and any(s["integration"] >= 4 for s in signals):
        kps.append("chemical_equivalence")
    if difficulty >= 4:
        kps.append("integrated_analysis")
    if difficulty >= 5:
        kps.append("full_structure_elucidation")
    if not kps:
        kps = ["chemical_shift", "integration", "multiplicity"]
    return list(dict.fromkeys(kps))[:4]


def _infer_difficulty(heavy_atoms: int, n_signals: int, has_complex: bool, ihd: float) -> int:
    score = 2
    if heavy_atoms >= 10:
        score += 1
    if heavy_atoms >= 12 or n_signals >= 5:
        score += 1
    if has_complex or ihd >= 5:
        score += 1
    return max(2, min(5, score))


def _describe_molecule_short(formula: str, ihd: float, solvent: str, source_id: str) -> tuple[str, str]:
    title = f"【真实实验谱】{formula} 未知物解析 ({source_id})"
    subtitle = f"NMRexp 真实实验数据 · {solvent} · IHD = {ihd}"
    return title, subtitle


def _build_hints(formula: str, ihd: float, signals: list[dict], target_smiles: str, source_id: str) -> dict[str, str]:
    sig_preview = "、".join(
        f"δ {s['ppm']:.2f} ({s['integration']}H, {s['multiplicity']})" for s in signals[:4]
    )
    return {
        "1": f"先核对分子式 {formula}（不饱和度 IHD = {ihd}）与全谱 {len(signals)} 组信号：{sig_preview}。放大查看各组峰的裂分与积分比例。",
        "2": "结合位移区间判断官能团：芳香区 (6.5–8.8 ppm)、烯烃区 (4.8–6.5 ppm)、连杂原子 α-位 (3.2–4.5 ppm)、羰基 α-位/苄位 (2.0–2.9 ppm)。结合裂分与可能的邻接关系判断，不能仅凭相近的 J 值确定偶合伙伴。",
        "3": f"将推断出的关键片段代入 IHD = {ihd} 进行残余原子核算，并对比候选分子的 2D 键线式结构，排除对称性或信号组数不符的选项。",
        "4": f"完整解析（来源 {source_id}）：分子式 {formula} (IHD = {ihd})，规范 SMILES 为 {target_smiles}。全部 {len(signals)} 组实验信号积分和与分子式总氢数一致。",
    }


def _build_steps(formula: str, ihd: float, signals: list[dict], target_smiles: str, source_id: str) -> list[str]:
    steps = [
        f"计算分子式 {formula} 的不饱和度 IHD = {ihd}，确定分子中环与双键/三键的总数。",
        f"统计全谱共 {len(signals)} 组真实实验信号（来源 {source_id}），各组积分之和与分子式总氢数严格相等。",
    ]
    for s in signals[:4]:
        j_str = f", J = {', '.join(str(x) for x in s['j_values_hz'])} Hz" if s["j_values_hz"] else ""
        steps.append(
            f"信号 {s['label']}：δ {s['ppm']:.2f} ppm ({s['integration']}H, {s['multiplicity_zh']}{j_str})。"
        )
    steps.append(f"综合对称性、化学位移与偶合关系，确证目标分子结构 SMILES：{target_smiles}。")
    return steps


def fetch_clean_fairnmr500() -> list[dict]:
    records: list[dict] = []
    print("Fetching dptech/FairNMR500 from Hugging Face Datasets Server...")
    with httpx.Client(timeout=25.0) as client:
        for offset in range(0, 500, 100):
            url = (
                "https://datasets-server.huggingface.co/rows"
                f"?dataset=dptech/FairNMR500&config=default&split=test&offset={offset}&length=100"
            )
            r = client.get(url)
            r.raise_for_status()
            for item in r.json().get("rows", []):
                row = item["row"]
                smi = row.get("gt_smiles") or ""
                mol = Chem.MolFromSmiles(smi)
                if not mol:
                    continue
                heavy = mol.GetNumHeavyAtoms()
                if heavy > 14:
                    continue
                peaks = row.get("h_nmr_peaks") or []
                if not (2 <= len(peaks) <= 6):
                    continue
                source_id = row.get("id")
                if not source_id and isinstance(row.get("fair_idx"), int):
                    source_id = f"fairnmr500_{row['fair_idx']:03d}"
                if not source_id:
                    continue
                val = validate_nmrexp_entry(
                    smiles=smi,
                    structured_peaks=peaks,
                    solvent=row.get("solvent"),
                    source_id=source_id,
                )
                if not val["valid"]:
                    continue
                val["solvent"] = val["solvent"] or "未注明"
                val["heavy_atoms"] = heavy
                val["fair_idx"] = row.get("fair_idx")
                records.append(val)

    records.sort(key=lambda x: (x["heavy_atoms"], len(x["signals"]), x["source_id"]))
    print(f"RDKit quality gate passed: {len(records)} undergraduate-friendly real experimental spectra.")
    return records


def _verified_records(records: list[dict]) -> list[dict]:
    """FairNMR500 lacks a DOI and frequency. Only reuse a curated, exact ¹H match."""
    snapshot = BACKEND_DIR / "app" / "data" / "nmrexp_imported.json"
    verified = {}
    for case in json.loads(snapshot.read_text(encoding="utf-8")):
        code = case["code"]
        if code not in ORIGINAL_DOI or code in RETIRED_CODES:
            continue
        source = re.search(r"\bfairnmr500_\d+\b", case["spectrum"]["data_source_note"])
        if source:
            verified[source.group()] = case

    matches = []
    for rec in records:
        case = verified.get(rec["source_id"])
        if (case and canonicalize_smiles(case["target_smiles"]) == rec["canonical_smiles"]
                and case["solvent"] == rec["solvent"]
                and _peak_signature(case["spectrum"]["signals"]) == _peak_signature(rec["signals"])):
            doi, mhz = ORIGINAL_DOI[case["code"]]
            matches.append(dict(rec, doi=doi, frequency_mhz=mhz))
    return matches


def import_into_db(records: list[dict]) -> int:
    matched = _verified_records(records)
    print(f"FairNMR500: {len(matched)}/{len(records)} candidate lists match curated DOI records.")
    records = matched
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        seed_database(db)

        existing_cases = db.query(Case).all()
        existing_canon_smiles = {
            canonicalize_smiles(c.target_smiles) for c in existing_cases if c.target_smiles
        }
        existing_codes = {c.code for c in existing_cases}

        # Build distractor pool from all existing + newly fetched molecules
        distractor_pool = [
            {
                "smiles": canonicalize_smiles(c.target_smiles) or c.target_smiles,
                "formula": c.formula,
                "name_zh": c.target_name_zh,
                "name_en": c.target_name_en,
            }
            for c in existing_cases
        ] + [
            {
                "smiles": r["canonical_smiles"],
                "formula": r["formula"],
                "name_zh": f"候选分子 {r['formula']} ({r['source_id']})",
                "name_en": r["canonical_smiles"],
            }
            for r in records
        ]

        imported = 0
        next_exp_num = 1
        for rec in records:
            canon = rec["canonical_smiles"]
            if canon in existing_canon_smiles:
                continue

            while f"EXP-{next_exp_num:02d}" in existing_codes:
                next_exp_num += 1
            code = f"EXP-{next_exp_num:02d}"
            existing_codes.add(code)
            existing_canon_smiles.add(canon)

            signals = rec["signals"]
            has_complex = any(s["multiplicity"] in ("dd", "dt", "td", "ddd") for s in signals)
            difficulty = _infer_difficulty(
                rec["heavy_atoms"], len(signals), has_complex, rec["degree_of_unsaturation"]
            )
            kps = _infer_kps(signals, rec["degree_of_unsaturation"], difficulty)
            title, subtitle = _describe_molecule_short(
                rec["formula"], rec["degree_of_unsaturation"], rec["solvent"], rec["source_id"]
            )

            frequency = f"{rec['frequency_mhz']} MHz" if rec["frequency_mhz"] else "频率未注明"
            solvent = rec["solvent"] if rec["solvent"] != "未注明" else "溶剂未注明"
            # Pick 3 distinct distractors closest in formula length / heavy atoms
            distractors = []
            seen_d = {canon}
            for cand in distractor_pool:
                csmi = cand["smiles"]
                if csmi in seen_d:
                    continue
                # Prefer same formula or similar heavy atom count
                cmol = Chem.MolFromSmiles(csmi)
                if cmol and abs(cmol.GetNumHeavyAtoms() - rec["heavy_atoms"]) <= 3:
                    seen_d.add(csmi)
                    distractors.append(cand)
                if len(distractors) >= 3:
                    break

            options = [
                {
                    "id": f"opt_target_{rec['source_id']}",
                    "name_zh": f"实验分子 ({rec['formula']})",
                    "name_en": rec["source_id"],
                    "smiles": canon,
                    "formula": rec["formula"],
                }
            ]
            for idx, d in enumerate(distractors):
                options.append(
                    {
                        "id": f"opt_dist_{rec['source_id']}_{idx}",
                        "name_zh": d["name_zh"],
                        "name_en": d["name_en"],
                        "smiles": d["smiles"],
                        "formula": d["formula"],
                    }
                )
            # Deterministically shuffle options so target is not always option 0
            options.sort(
                key=lambda o: hashlib.md5(f"{rec['source_id']}:{o['smiles']}".encode()).hexdigest()
            )

            max_ppm = max(s["ppm"] for s in signals)
            ppm_max = round(max(6.0, min(14.0, max_ppm + 1.2)), 1)

            case = Case(
                code=code,
                title=title,
                subtitle=f"{subtitle} · {frequency}",
                difficulty=difficulty,
                is_diagnostic=False,
                formula=rec["formula"],
                degree_of_unsaturation=rec["degree_of_unsaturation"],
                solvent=rec["solvent"],
                frequency_mhz=rec["frequency_mhz"],
                known_clues=[
                    f"真实实验谱图 · 来源：NMRexp / FairNMR500 ({rec['source_id']})",
                    f"分子式 {rec['formula']}，不饱和度 IHD = {rec['degree_of_unsaturation']}，溶剂 {rec['solvent']}。",
                    f"全谱共 {len(signals)} 组实验信号，积分之和 {rec['parsed_h']}H 与分子式严格一致。",
                ],
                knowledge_point_codes=kps,
                target_name_zh=f"实验分子 {rec['formula']} ({rec['source_id']})",
                target_name_en=canon,
                target_smiles=canon,
                candidate_options=options,
                expected_fragments=[],
                step_by_step_solution=_build_steps(
                    rec["formula"], rec["degree_of_unsaturation"], signals, canon, rec["source_id"]
                ),
                hints=_build_hints(
                    rec["formula"], rec["degree_of_unsaturation"], signals, canon, rec["source_id"]
                ),
            )
            db.add(case)
            db.flush()

            spectrum = Spectrum(
                case_id=case.id,
                nucleus="1H",
                solvent=rec["solvent"],
                frequency_mhz=rec["frequency_mhz"],
                ppm_min=0.0,
                ppm_max=ppm_max,
                data_source_type="experimental_nmrexp",
                data_source_note=(
                    f"真实实验谱图 · 来源：NMRexp / FairNMR500 (ID: {rec['source_id']}, {solvent})"
                    f" · {frequency} · 文献来源 DOI: {rec['doi']}"
                ),
            )
            db.add(spectrum)
            db.flush()

            for s in signals:
                db.add(
                    Signal(
                        spectrum_id=spectrum.id,
                        label=s["label"],
                        ppm=s["ppm"],
                        integration=s["integration"],
                        multiplicity=s["multiplicity"],
                        multiplicity_zh=s["multiplicity_zh"],
                        j_values_hz=s["j_values_hz"],
                        coupled_to=s["coupled_to"],
                        chemical_environment=f"实验归属信号 δ {s['ppm']:.2f} ppm ({s['integration']}H, {s['multiplicity_zh']})",
                        assignment_fragment=rec["formula"],
                        shift_category=s["shift_category"],
                        explanation=(
                            f"来自 NMRexp ({rec['source_id']}) 真实实验记录：δ {s['ppm']:.2f} ppm, "
                            f"积分 {s['integration']}H, {s['multiplicity_zh']}"
                            + (
                                f", J = {', '.join(str(x) for x in s['j_values_hz'])} Hz"
                                if s["j_values_hz"]
                                else ""
                            )
                            + "。"
                        ),
                    )
                )

            imported += 1

        db.commit()
        total_cases = db.query(Case).count()
        total_exp = (
            db.query(Spectrum)
            .filter(Spectrum.data_source_type == "experimental_nmrexp")
            .count()
        )
        print(f"Imported {imported} new NMRexp real experimental cases!")
        print(f"Database totals -> Total Cases: {total_cases} | Real Experimental (NMRexp): {total_exp}")
        return imported
    finally:
        db.close()


if __name__ == "__main__":
    recs = fetch_clean_fairnmr500()
    import_into_db(recs)
