"""J values the importer dropped, restored from the NMRexp source text (2026-12-17).

The old parser in app/services/nmrexp_parser.py read only the first J value when a
peak listed them as "J = 7.5 Hz, 1.6 Hz" or "J = 5.0, J = 2.9 Hz".  A full
comparison of all 229 experimental cases with their source records (Hugging Face
structure-epflai/nmrexp config ml_ready, field NMR_shift_text; dptech/FairNMR500
h_nmr_peaks) found exactly these peaks; every other δ, integration, multiplicity and
J value matches the source.  This is a transcription fix, not a new measurement:
each entry quotes the source peak verbatim, and refine_nmrexp_snapshot.py only
accepts it when the stored list is the truncated form (a prefix or suffix) of the
restored one.

Format: code -> label -> (restored J list, verbatim source peak text).
"""

BATCH = "2026-12-17 J 值按来源补全"
S = {
    "NMR-006": {
        "H-b": ([4.8, 1.4], "7.18 (dd, J = 4.8, J = 1.4 Hz, 1H)"),
    },
    "NMR-016": {
        "H-a": ([3.0, 1.5], "7.34 (dd, J = 3.0 Hz, J = 1.5 Hz, 1H)"),
        "H-b": ([5.0, 2.9], "7.26 (dd, J = 5.0, J = 2.9 Hz, 1H)"),
        "H-c": ([5.0, 1.5], "7.24 (dd, J = 5.0, J = 1.5 Hz, 1H)"),
    },
    "NMR-105": {
        "H-c": ([7.5, 1.6], "7.13 (dd, J = 7.5 Hz, 1.6 Hz, 1H)"),
    },
    "NMR-126": {
        "H-b": ([7.5, 1.3], "7.09 (dd, J = 7.5 Hz, 1.3 Hz, 1H)"),
    },
    "NMR-131": {
        "H-c": ([8.8, 3.0], "6.72 (dd, J = 8.8 Hz, 3.0 Hz, 1H)"),
    },
    "NMR-139": {
        "H-c": ([8.1, 1.9], "7.07 (dd, J = 8.1 Hz, 1.9 Hz, 1H)"),
    },
    "NMR-140": {
        "H-d": ([8.1, 1.0], "6.97 (dd, J = 8.1 Hz, 1.0 Hz, 1H)"),
    },
}


# ---------------------------------------------------------------------------
# Provenance cross-check (2026-12-17).  Every experimental case was looked up in
# NMRexp by structure (Hugging Face datasets-server /filter on SMILES) and every
# DOI was checked at doi.org (api/handles).

# FairNMR500 cases whose peak list is the same, peak for peak (δ within 0.01 ppm,
# same integrations and J values), as an NMRexp record from one paper: that paper is
# the original source.  code -> (DOI, spectrometer MHz or None when not reported).
# For EXP-17/20, match the entire ¹H peak list and canonical structure rather than
# the original SMILES spelling. See tests/test_fairnmr_provenance.py for the rows.
ORIGINAL_DOI = {
    "EXP-01": ("10.1002/anie.201201409", 500),
    "EXP-02": ("10.1021/acs.orglett.0c02697", 500),
    "EXP-03": ("10.1021/jacs.3c07317", 500),
    "EXP-04": ("10.1021/acs.orglett.7b03204", 500),
    "EXP-05": ("10.1021/acscatal.9b03442", 600),   # NMRexp file name cs9b03442_si_001
    "EXP-06": ("10.1002/anie.202406161", 600),
    "EXP-07": ("10.1021/ja1057407", 500),
    "EXP-08": ("10.1021/ol301674m", 400),
    "EXP-10": ("10.1021/acs.orglett.0c03236", 500),
    "EXP-11": ("10.1039/d3sc03824f", 400),
    "EXP-12": ("10.1021/jacs.3c02113", 400),
    "EXP-13": ("10.1039/d0ob01966f", 400),
    "EXP-14": ("10.1039/d1gc03440e", 400),
    "EXP-16": ("10.1039/d3sc00060e", 500),
    "EXP-17": ("10.1021/acs.orglett.3c02838", 400),  # ml_ready/train 1505933
    "EXP-18": ("10.1002/ejoc.201901119", 400),
    "EXP-19": ("10.1021/acs.orglett.2c01675", 400),
    "EXP-20": ("10.1039/d3qo00599b", 300),  # ml_ready/train 1449763
    "EXP-21": ("10.1021/acscatal.4c07103", 400),
    "EXP-22": ("10.1039/c9qo00400a", None),
    "EXP-23": ("10.1002/adsc.201000499", None),
    "EXP-24": ("10.1021/acs.orglett.8b01034", 300),
    "EXP-25": ("10.1021/acscatal.4c04509", 400),
    "EXP-26": ("10.1021/jacs.9b12053", 400),
    "EXP-27": ("10.1021/acs.orglett.9b01101", 300),
    "EXP-28": ("10.1002/anie.202008138", 400),
    "EXP-29": ("10.1002/chem.201501576", 500),
}

# NMRexp records that give no spectrometer frequency.  The importer filled in 400 MHz;
# the spectrum is still drawn at 400 MHz, but the text now says the frequency is not reported.
FREQ_NOT_REPORTED = ["NMR-002", "NMR-006", "NMR-008", "NMR-016", "NMR-019", "NMR-032", "NMR-064", "NMR-172"]

# NMRexp records that give no solvent (the importer filled in CDCl3).
SOLVENT_NOT_REPORTED = ["NMR-074", "NMR-096", "EXP-23"]

# DOI recorded by NMRexp that doi.org cannot resolve (checked 2026-12-17); the source
# paper could not be identified.  Kept, with the problem stated in the source note.
DOI_UNRESOLVED = ["NMR-074", "NMR-096"]

# Peak lists replaced by another NMRexp record of the same compound, because the
# original record contains a transcription error that independent papers contradict.
RECORD_SWAP = {
    "EXP-09": {
        "doi": "10.1021/acs.orglett.0c03868",
        "freq": 400,
        "text": "7.97-7.95 (m, 2H), 7.51-7.47 (m, 1H), 7.44-7.40 (m, 2H), 4.46 (t, J = 9.5 Hz, 2H), 4.08 (t, J = 9.5 Hz, 2H)",
        "reason": (
            "FairNMR500 原记录（文献来源 DOI: 10.1039/c9cc00557a）把苯环邻位 2H 写成 7.95-7.30 (m)，"
            "取中值得到的 7.62 ppm 有误；另有 5 篇独立文献给出 7.92–7.97 ppm"
        ),
    },
    "NMR-015": {
        "doi": "10.1002/anie.202003831",
        "freq": 400,
        "text": "7.96 (dd, J = 3.8, 1.3 Hz, 1H, Ar-H), 7.54 (dd, J = 5.1, 1.3 Hz, 1H, Ar-H), 7.10 (dd, J = 5.1, 3.8 Hz, 1H, Ar-H), 3.77 (s, 3H, OCH3), 3.36 (s, 3H, NCH3)",
        "reason": (
            "原记录（文献来源 DOI: 10.1021/acs.orglett.4c02314，300 MHz）的噻吩 J 值 4.8 / 6.1 / 4.9, 4.0 Hz "
            "彼此对不上；另两篇独立文献位移相同，J 值为 3.8 / 5.1 / 1.3 Hz（即现用记录）"
            "与 3.8 / 5.0 / 1.1 Hz（J. Korean Chem. Soc. 2005）"
        ),
    },
}
