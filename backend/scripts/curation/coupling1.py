"""Coupling-partner curation, batch 1 (2026-12-16).

P[code] lists every H–H coupling pair ("c-e" = H-c with H-e) that explains a REPORTED
splitting: at least one signal of the pair reports a J value, and the structure puts the
two groups within coupling range (geminal, vicinal, or a known long-range path such as
allylic/propargylic 4J, aromatic meta, or the furan/thiophene ring couplings).
J values that are H–F couplings never create a partner.  Pairs are structure-based
(AI chemistry review, pending human review); measured values are never changed.
Run `python scripts/curation/merge.py`, then `python scripts/refine_nmrexp_snapshot.py`.
"""

BATCH = "2026-12-16 偶合第 1 批"
P = {
    "EXP-01": "d-a d-b",        # omit discordant CH2OH–SCH2; allylic CH2 with =CH (7.2) and =CH2 (0.9)
    "EXP-02": "a-c",                # 5J ring CH2 / vinyl CH3 (1.4 Hz)
    "EXP-04": "d-e",                # cyclopropyl CH / CH2
    "EXP-05": "a-d b-d",            # each N-CH2 with its own CH2OH; the two chains are not coupled
    "EXP-06": "b-c",
    "EXP-08": "c-d",                # H-3 with H-2 (inside H-c)
    "EXP-09": "d-e",
    "EXP-10": "a-b b-c d-e",        # H-5 with H-4 (in H-a) and H-6; ArCH2 with =CH
    "EXP-11": "a-c b-e d-e",        # furan H-5/H-4 and H-3/H-4
    "EXP-12": "b-d",                # vinyl / bridgehead
    "EXP-13": "c-d",
    "EXP-14": "a-b",
    "EXP-16": "c-d c-f d-f",        # pyrazole d's are 3J(H,F) only
    "EXP-17": "c-f d-f d-e",
    "EXP-18": "b-c c-d",
    "EXP-20": "a-b",
    "EXP-23": "",                # CH3 doublets are H–F couplings
    "EXP-24": "d-e",
    "EXP-25": "a-c a-e",            # S-CH with C≡CH (4J) and the cyclohexyl CH (in H-e)
    "EXP-27": "",                   # 31.4 Hz "d" is two singlets; no H–H splitting reported
    "EXP-28": "a-b c-d c-e d-e c-f",
    "EXP-29": "c-d",                # geminal ring O-CH2 protons
    "NMR-001": "a-c",
    "NMR-002": "b-c",
    "NMR-003": "",                  # N-OMe / N-Me "d" have no H partner
    "NMR-005": "a-b d-e",
    "NMR-006": "a-b",
    "NMR-007": "a-b a-c b-c",
    "NMR-008": "b-c d-e",           # C≡C-CH2 couples the next CH2, not the CH3
    "NMR-009": "a-c b-c d-e",
    "NMR-010": "a-b a-c b-c",       # 46–48 / 19.6 Hz are H–F
    "NMR-011": "a-b a-c e-f",       # H-3/H-5 (a) with H-4 and H-6; ethyl
    "NMR-014": "b-c",
    "NMR-015": "a-c b-c",
    "NMR-016": "a-b a-c b-c",       # 3-substituted thiophene: all three ring H couple
    "NMR-018": "b-c c-d e-f",
    "NMR-019": "a-e b-c d-f",
    "NMR-020": "e-f",
    "NMR-025": "b-c",
    "NMR-026": "a-b",
    "NMR-027": "a-b",
    "NMR-030": "b-c",
    "NMR-031": "b-c",
    "NMR-032": "a-e b-c d-f",
    "NMR-033": "b-c d-e",
    "NMR-034": "e-f",
    "NMR-035": "b-c b-d",
    "NMR-037": "e-f",
    "NMR-038": "b-c c-d d-e d-f e-f",
    "NMR-039": "a-b a-c b-c d-e e-f f-g",
    "NMR-040": "a-b",
    "NMR-041": "a-b",
    "NMR-043": "a-b",
}
