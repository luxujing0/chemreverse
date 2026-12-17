"""Coupling-partner curation, batch 5 (2026-12-17).  Same rules as coupling1.py.

Revisits cases whose second J value was restored from the source text
(source_fixes.py): the meta couplings it reports now have a partner.
"""

BATCH = "2026-12-17 偶合第 5 批（J 补全后复核）"
P = {
    "NMR-105": "b-c c-d e-f",       # H-3: ortho H-4 (inside H-d) 7.5 Hz, meta H-5 (H-b) 1.6 Hz
    "NMR-126": "a-b b-c",           # as NMR-105; meta H-5 sits in the 5H multiplet H-a
    "NMR-140": "b-c b-d c-d",       # H-6 (H-d): ortho H-5 (H-c) 8.1 Hz, meta H-4 (H-b) 1.0 Hz
    "NMR-015": "a-b a-c b-c",       # replaced record: H-3/H-5 ⁴J = 1.3 Hz now reported
}
