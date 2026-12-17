"""Coupling-partner curation, batch 2 (2026-12-16).  Same rules as coupling1.py."""

BATCH = "2026-12-16 偶合第 2 批"
P = {
    "NMR-047": "a-c b-c",
    "NMR-048": "b-d c-e",            # OH with CH2OH; ethyl CH2 is inside H-c
    "NMR-049": "d-e",
    "NMR-050": "d-e",
    "NMR-051": "d-e",               # 24.9 Hz is 3J(H,F)
    "NMR-052": "d-e",
    "NMR-053": "c-d d-e e-f",
    "NMR-054": "c-d d-e e-f",
    "NMR-055": "d-e",               # H-4 with H-3 (inside H-d)
    "NMR-056": "c-e d-f e-f",       # each N-CH2 with its own ring CH2 (paired by matching J)
    "NMR-057": "e-f",               # geminal =CH2
    "NMR-058": "a-c b-c d-e e-f f-g",
    "NMR-060": "",                  # 51.4 Hz is 2J(H,F)
    "NMR-061": "a-b",
    "NMR-062": "c-d",
    "NMR-064": "d-e",
    "NMR-066": "a-b c-d",           # O-CH2 with CH2-CBr (inside H-d)
    "NMR-067": "d-e",
    "NMR-068": "d-e",
    "NMR-069": "a-b c-d d-e e-f",
    "NMR-070": "b-c d-e e-f",
    "NMR-071": "a-b c-d d-e e-f",
    "NMR-072": "b-c d-f",           # H-2/H-6 meta to H-4
    "NMR-073": "c-d c-e d-e",
    "NMR-074": "",                  # the d (7.9 Hz) partner sits in an unassigned multiplet
    "NMR-075": "b-c b-d e-f f-g",
    "NMR-076": "a-b c-e e-f f-g",
    "NMR-077": "c-e e-f f-g",
    "NMR-078": "a-b",
    "NMR-079": "",                  # 20.7 Hz is 3J(H,F)
    "NMR-080": "b-c",
    "NMR-081": "b-c",
    "NMR-082": "",                  # 0.9 Hz long-range partner not assignable
    "NMR-083": "b-d c-d",
    "NMR-084": "b-c d-e",           # 20.6 Hz (NH) and the NMe2 "d" are not H–H
    "NMR-085": "c-f",
    "NMR-086": "d-f",
    "NMR-087": "b-c d-f",           # allene =CH2 / ArCH2 (5J 2.1 Hz)
    "NMR-088": "a-b c-d d-e e-f",
    "NMR-089": "c-d",
    "NMR-090": "c-f",               # the NH "d" is not coupled to the CH3
    "NMR-091": "a-c",
    "NMR-092": "",                  # meta/ortho multiplets of the two rings are not assignable
    "NMR-094": "b-c c-d f-g",
    "NMR-095": "b-c c-d f-g",
    "NMR-096": "a-c c-d",
    "NMR-097": "a-b e-g",           # H-4/H-7 para 0.7 Hz; ortho partners sit in unassigned H-c/H-d
}
