"""
Large-scale importer for DOI-traceable real experimental ¹H NMR spectra from
NMRexp (Hugging Face: structure-epflai/nmrexp, config=ml_ready).

Filters strictly for undergraduate-friendly organic molecules:
- Heavy atoms <= 20 (with priority on <= 15 heavy atoms / <= 20 total atoms)
- Common organic elements only: C, H, O, N, F, Cl, Br, S
- 2 to 7 resolved ¹H NMR signals
- 100% RDKit SMILES validity & exact total H-integration conservation
- Traceable literature DOI stored in Spectrum.data_source_note

Usage:
    cd backend
    ./.venv/Scripts/python.exe scripts/import_nmrexp_large.py --target 200 --max-atoms 20
"""
from __future__ import annotations

import argparse
import hashlib
import sys
from pathlib import Path

import httpx
from rdkit import Chem

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))

from app.chemistry.validator import canonicalize_smiles  # noqa: E402
from app.database import Base, SessionLocal, engine  # noqa: E402
from app.models import Case, Signal, Spectrum  # noqa: E402
from app.seed_data import seed_database  # noqa: E402
from app.services.nmrexp_parser import validate_nmrexp_entry  # noqa: E402

ALLOWED_ELEMENTS = {"C", "H", "O", "N", "F", "Cl", "Br", "S"}


def _format_doi(filename: str) -> str:
    if not filename:
        return "NMRexp"
    # Filenames in NMRexp encode DOI slashes as underscores, e.g. 10.1021_acs.orglett.3c00718
    if "_" in filename and filename.startswith("10."):
        return filename.replace("_", "/", 1)
    return filename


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
    if heavy_atoms >= 14 or n_signals >= 5:
        score += 1
    if has_complex or ihd >= 6:
        score += 1
    return max(2, min(5, score))


def _build_hints(formula: str, ihd: float, signals: list[dict], canon: str, doi: str) -> dict[str, str]:
    sig_preview = "、".join(
        f"δ {s['ppm']:.2f} ({s['integration']}H, {s['multiplicity']})" for s in signals[:4]
    )
    coupled = [f"{s['label']}↔{','.join(s['coupled_to'])}" for s in signals if s["coupled_to"]]
    pair_text = "；".join(coupled[:3]) if coupled else "重点关注单峰对称性与位移特征区间"
    return {
        "1": f"先核对分子式 {formula}（不饱和度 IHD = {ihd}）与全谱 {len(signals)} 组真实实验信号：{sig_preview}。",
        "2": f"结合位移特征区（芳香 6.5–8.8、烯烃 4.8–6.5、α-O/X 3.2–4.5、α-C=O/苄位 2.0–2.9 ppm）与偶合关系（{pair_text}）拆分结构片段。",
        "3": f"用 IHD = {ihd} 和残余原子核算器检验推断片段，对比候选分子 2D 键线式结构排除对称性或官能团不符的选项。",
        "4": f"完整解析（文献来源 DOI: {doi}）：分子式 {formula} (IHD = {ihd})，规范 SMILES 为 {canon}，全谱 {len(signals)} 组实验信号总氢数严格守恒。",
    }


def _build_steps(formula: str, ihd: float, signals: list[dict], canon: str, doi: str) -> list[str]:
    steps = [
        f"分子式 {formula} 的不饱和度 IHD = {ihd}（实验文献来源 DOI: {doi}）。",
        f"全谱共 {len(signals)} 组经 RDKit 核验的真实实验信号，总氢积分严格守恒。",
    ]
    for s in signals[:4]:
        j_str = f", J = {', '.join(str(x) for x in s['j_values_hz'])} Hz" if s["j_values_hz"] else ""
        steps.append(
            f"信号 {s['label']}：δ {s['ppm']:.2f} ppm ({s['integration']}H, {s['multiplicity_zh']}{j_str})。"
        )
    steps.append(f"综合化学位移、积分与偶合关系，确证目标结构 SMILES：{canon}。")
    return steps


def stream_nmrexp_records(target_count: int, max_heavy_atoms: int, max_pages: int = 80) -> list[dict]:
    """Stream clean <= max_heavy_atoms ¹H NMR records from structure-epflai/nmrexp."""
    collected: list[dict] = []
    seen_canon: set[str] = set()

    print(f"Streaming structure-epflai/nmrexp (target={target_count}, max_heavy_atoms={max_heavy_atoms})...")
    with httpx.Client(timeout=25.0) as client:
        for page in range(max_pages):
            if len(collected) >= target_count:
                break
            offset = page * 100
            url = (
                "https://datasets-server.huggingface.co/rows"
                f"?dataset=structure-epflai/nmrexp&config=ml_ready&split=train&offset={offset}&length=100"
            )
            try:
                r = client.get(url)
                if r.status_code != 200:
                    continue
                rows = r.json().get("rows", [])
                if not rows:
                    break
            except Exception as exc:
                print(f"  page {page} skipped ({exc})")
                continue

            for item in rows:
                row = item["row"]
                if row.get("NMR_type") != "1H NMR":
                    continue
                smi = (row.get("SMILES") or "").strip()
                shift_text = (row.get("NMR_shift_text") or "").strip()
                if not smi or not shift_text or "." in smi:
                    continue

                mol = Chem.MolFromSmiles(smi)
                if not mol:
                    continue
                heavy = mol.GetNumHeavyAtoms()
                if heavy < 4 or heavy > max_heavy_atoms:
                    continue
                # Ensure only common undergraduate organic elements
                elems = {a.GetSymbol() for a in mol.GetAtoms()}
                if not elems.issubset(ALLOWED_ELEMENTS):
                    continue

                freq_raw = str(row.get("NMR_frequency") or "400")
                freq_digits = "".join(ch for ch in freq_raw if ch.isdigit())
                # Records without a frequency are drawn at 400 MHz but labelled "频率未注明";
                # records without a solvent are labelled "未注明" (never silently CDCl3 / 400 MHz).
                freq_mhz = int(freq_digits) if freq_digits else 400
                freq_short = f"{freq_mhz} MHz" if freq_digits else "频率未注明"
                solvent = str(row.get("NMR_solvent") or "").strip()
                if solvent.lower() in ("", "not_known", "unknown"):
                    solvent = "未注明"
                doi = _format_doi(str(row.get("Filename") or ""))

                # Prepend header so parse_hnmr_string captures MHz and solvent cleanly
                full_text = f"1H NMR ({freq_mhz} MHz, {solvent}) δ {shift_text}"
                val = validate_nmrexp_entry(
                    smiles=smi,
                    nmr_text=full_text,
                    solvent=solvent,
                    frequency_mhz=freq_mhz,
                    source_id=doi,
                )
                if not val["valid"]:
                    continue
                if not (2 <= len(val["signals"]) <= 7):
                    continue
                canon = val["canonical_smiles"]
                if canon in seen_canon:
                    continue

                seen_canon.add(canon)
                val["heavy_atoms"] = heavy
                val["doi"] = doi
                val["solvent"] = solvent
                val["freq_short"] = freq_short
                val["freq_note"] = freq_short if freq_digits else "频率未注明（谱图按 400 MHz 绘制）"
                collected.append(val)
                if len(collected) >= target_count:
                    break

            if (page + 1) % 10 == 0:
                print(f"  scanned {(page + 1) * 100} rows -> collected {len(collected)} verified spectra...")

    collected.sort(key=lambda x: (x["heavy_atoms"], len(x["signals"]), x["formula"]))
    print(f"Finished scanning! Collected {len(collected)} RDKit-verified NMRexp spectra.")
    return collected


def import_into_db(records: list[dict]) -> int:
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        seed_database(db)
        existing_cases = db.query(Case).all()
        existing_canon = {
            canonicalize_smiles(c.target_smiles) for c in existing_cases if c.target_smiles
        }
        existing_codes = {c.code for c in existing_cases}

        distractor_pool = [
            {
                "smiles": canonicalize_smiles(c.target_smiles) or c.target_smiles,
                "formula": c.formula,
                "name_zh": c.target_name_zh,
                "name_en": c.target_name_en,
                "heavy": (Chem.MolFromSmiles(c.target_smiles).GetNumHeavyAtoms() if Chem.MolFromSmiles(c.target_smiles) else 10),
            }
            for c in existing_cases
        ] + [
            {
                "smiles": r["canonical_smiles"],
                "formula": r["formula"],
                "name_zh": f"实验候选 {r['formula']}",
                "name_en": r["doi"],
                "heavy": r["heavy_atoms"],
            }
            for r in records
        ]

        imported = 0
        seq = 1
        for rec in records:
            canon = rec["canonical_smiles"]
            if canon in existing_canon:
                continue

            while f"NMR-{seq:03d}" in existing_codes:
                seq += 1
            code = f"NMR-{seq:03d}"
            existing_codes.add(code)
            existing_canon.add(canon)

            signals = rec["signals"]
            has_complex = any(s["multiplicity"] in ("dd", "dt", "td", "ddd") for s in signals)
            difficulty = _infer_difficulty(
                rec["heavy_atoms"], len(signals), has_complex, rec["degree_of_unsaturation"]
            )
            kps = _infer_kps(signals, rec["degree_of_unsaturation"], difficulty)
            doi = rec["doi"]

            distractors = []
            seen_d = {canon}
            for cand in distractor_pool:
                csmi = cand["smiles"]
                if csmi in seen_d:
                    continue
                if abs(cand["heavy"] - rec["heavy_atoms"]) <= 2:
                    seen_d.add(csmi)
                    distractors.append(cand)
                if len(distractors) >= 3:
                    break

            options = [
                {
                    "id": f"opt_t_{code}",
                    "name_zh": f"实验分子 ({rec['formula']})",
                    "name_en": f"DOI: {doi}",
                    "smiles": canon,
                    "formula": rec["formula"],
                }
            ]
            for idx, d in enumerate(distractors):
                options.append(
                    {
                        "id": f"opt_d_{code}_{idx}",
                        "name_zh": d["name_zh"],
                        "name_en": d["name_en"],
                        "smiles": d["smiles"],
                        "formula": d["formula"],
                    }
                )
            options.sort(
                key=lambda o: hashlib.md5(f"{code}:{o['smiles']}".encode()).hexdigest()
            )

            max_ppm = max(s["ppm"] for s in signals)
            ppm_max = round(max(6.0, min(14.5, max_ppm + 1.2)), 1)

            case = Case(
                code=code,
                title=f"【真实实验谱】{rec['formula']} ({rec['heavy_atoms']}重原子 · {len(signals)}组峰)",
                subtitle=f"NMRexp 文献实测 · DOI: {doi} · {rec['freq_short']} · {rec['solvent'] if rec['solvent'] != '未注明' else '溶剂未注明'}",
                difficulty=difficulty,
                is_diagnostic=False,
                formula=rec["formula"],
                degree_of_unsaturation=rec["degree_of_unsaturation"],
                solvent=rec["solvent"],
                frequency_mhz=rec["frequency_mhz"],
                known_clues=[
                    f"真实文献实验谱图 · 来源：NMRexp (DOI: {doi})",
                    f"分子式 {rec['formula']}，重原子数 {rec['heavy_atoms']}，不饱和度 IHD = {rec['degree_of_unsaturation']}。",
                    f"溶剂 {rec['solvent']}（{rec['freq_short']}），共 {len(signals)} 组信号，积分和 {rec['parsed_h']}H 严格守恒。",
                ],
                knowledge_point_codes=kps,
                target_name_zh=f"实验分子 {rec['formula']} (DOI: {doi})",
                target_name_en=canon,
                target_smiles=canon,
                candidate_options=options,
                expected_fragments=[],
                step_by_step_solution=_build_steps(
                    rec["formula"], rec["degree_of_unsaturation"], signals, canon, doi
                ),
                hints=_build_hints(
                    rec["formula"], rec["degree_of_unsaturation"], signals, canon, doi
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
                data_source_note=f"真实实验谱图 · 来源：NMRexp (DOI: {doi}, {rec['freq_note']}, {rec['solvent']})",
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
                        chemical_environment=f"文献实测信号 δ {s['ppm']:.2f} ppm ({s['integration']}H, {s['multiplicity_zh']})",
                        assignment_fragment=rec["formula"],
                        shift_category=s["shift_category"],
                        explanation=(
                            f"NMRexp 文献实测 (DOI: {doi})：δ {s['ppm']:.2f} ppm, "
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
        print(f"Imported {imported} new DOI-traceable NMRexp cases!")
        print(f"Database totals -> Total Cases: {total_cases} | Real Experimental (NMRexp): {total_exp}")
        return imported
    finally:
        db.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--target", type=int, default=200)
    parser.add_argument("--max-atoms", type=int, default=20)
    parser.add_argument("--max-pages", type=int, default=90)
    args = parser.parse_args()

    recs = stream_nmrexp_records(
        target_count=args.target,
        max_heavy_atoms=args.max_atoms,
        max_pages=args.max_pages,
    )
    import_into_db(recs)
