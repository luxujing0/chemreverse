"""
Cases withdrawn from student use.  Their data stay untouched in the snapshot
(provenance is preserved for later correction); they are simply not seeded into
new databases, not listed and not recommended.

Add an entry only with a reproducible reason; remove it once the case is fixed
against the original source.
"""

RETIRED_CASES: dict[str, str] = {
    # 2026-12-14 review, AUDIT_nmrexp_2026-12-14.md (check INT).
    "EXP-15": (
        "Stored structure CC(C)(C)CCC(=O)OC(C)(C)C has no O-CH2 and no CH(CH3)2, but the "
        "spectrum shows δ 4.05 (2H, t) and δ 0.90 (12H, d). Structure and spectrum do not "
        "match; correct against fairnmr500_493 before re-enabling."
    ),
    # 2026-12-14 chemistry review (manual).
    "NMR-017": (
        "Stored structure is 1-adamantanol (OC12CC3CC(CC(C3)C1)C2), which has no methyl group, "
        "but the spectrum has δ 0.87 (3H, d, J = 6.1 Hz); δ 2.52 also coincides with the "
        "DMSO-d5 residual signal. Structure and spectrum do not match."
    ),
}

RETIRED_CODES = frozenset(RETIRED_CASES)
