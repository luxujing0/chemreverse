"""Names for experimental targets from PubChem (app/data/compound_names_pubchem.json)."""
import json
import os
import tempfile
from pathlib import Path

if os.environ.get("TEST_DATABASE_URL"):
    os.environ["DATABASE_URL"] = os.environ["TEST_DATABASE_URL"]
elif "DATABASE_URL" not in os.environ:
    _tmp_dir = tempfile.mkdtemp(prefix="chemreverse_test_names_")
    os.environ["DATABASE_URL"] = f"sqlite:///{(Path(_tmp_dir) / 'test.db').as_posix()}"
os.environ["GEMINI_API_KEY"] = ""

from fastapi.testclient import TestClient  # noqa: E402
from rdkit import Chem  # noqa: E402

from app.database import SessionLocal  # noqa: E402
from app.main import app  # noqa: E402
from app.models import Case  # noqa: E402
from app.retired_cases import RETIRED_CODES  # noqa: E402
from app.seed_data import PUBCHEM_NAMES, apply_pubchem_name  # noqa: E402
from app.services.spoiler_guard import find_spoilers  # noqa: E402

DATA = Path(__file__).resolve().parents[1] / "app" / "data"
NAMES = json.loads(PUBCHEM_NAMES.read_text(encoding="utf-8"))
SNAPSHOT = {c["code"]: c for c in json.loads((DATA / "nmrexp_imported.json").read_text(encoding="utf-8"))}


def test_every_name_matches_its_structure():
    assert set(NAMES) == set(SNAPSHOT)
    named = 0
    for code, rec in NAMES.items():
        assert rec["smiles"] == SNAPSHOT[code]["target_smiles"], code
        key = Chem.MolToInchiKey(Chem.MolFromSmiles(rec["smiles"]))
        assert rec["inchikey"] == key, code  # the lookup used the full InChIKey of this structure
        if rec["status"] == "ok":
            named += 1
            assert isinstance(rec["cid"], int) and rec["cid"] > 0
            assert rec["name"] == rec["iupac_name"] or rec["name"] == rec["title"]
            assert 2 <= len(rec["name"]) <= 110
            assert not rec["name"].upper().startswith(("SCHEMBL", "CHEMBL", "ZINC", "DTXSID", "CID"))
    assert named >= 150


def test_names_reach_the_database_and_never_leak_before_solving():
    with TestClient(app) as client:
        db = SessionLocal()
        try:
            cases = {c.code: c for c in db.query(Case).all()}
        finally:
            db.close()
        sid = client.post("/api/students", json={"display_name": "命名测试"}).json()["id"]
        checked = 0
        for code, rec in NAMES.items():
            if code in RETIRED_CODES or code not in cases:
                continue
            case = cases[code]
            if rec["status"] != "ok":
                assert case.target_name_zh.startswith("实验分子"), code
                continue
            assert case.target_name_zh == rec["name"], code
            assert case.target_name_en == f"PubChem CID {rec['cid']}", code
            # Nothing shown before the answer may contain the name: title, clues, options,
            # and hint levels 1-3.
            pre = [case.title, case.subtitle, *case.known_clues,
                   *(o.get("name_zh", "") + " " + o.get("name_en", "") for o in case.candidate_options),
                   *(case.hints.get(str(level), "") for level in (1, 2, 3))]
            for text in pre:
                hits = [r for r in find_spoilers(text, "", [case.target_name_zh]) if r.startswith("name:")]
                assert not hits, (code, text, hits)
            checked += 1

        # The unsolved case page carries no name; a correct answer reveals it.
        code = next(c for c, r in NAMES.items() if r["status"] == "ok" and c not in RETIRED_CODES and c in cases)
        case = cases[code]
        detail = client.get(f"/api/cases/{case.id}", params={"student_id": sid}).text
        assert NAMES[code]["name"] not in detail
        res = client.post(f"/api/cases/{case.id}/submit", json={
            "student_id": sid, "submitted_smiles": case.target_smiles, "signal_analyses": [],
            "selected_fragments": [], "reasoning_text": "", "duration_seconds": 30, "events": []}).json()
        assert res["is_correct"]
        assert res["target_name_zh"] == NAMES[code]["name"]
        assert res["target_name_en"] == f"PubChem CID {NAMES[code]['cid']}"
    assert checked >= 140


def test_changed_structure_keeps_placeholder():
    code, rec = next((c, r) for c, r in NAMES.items() if r["status"] == "ok")
    cdata = dict(SNAPSHOT[code])
    assert apply_pubchem_name(cdata)["target_name_zh"] == rec["name"]
    cdata["target_smiles"] = "CCO"
    assert apply_pubchem_name(cdata)["target_name_zh"].startswith("实验分子")
