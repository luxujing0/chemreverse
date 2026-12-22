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
    "NMR-029": (
        "Stored structure is 2-methylindane-1,3-dione, which needs 4 aromatic H (~7.9 ppm), a CH "
        "quartet and a CH3 doublet. The spectrum shows 9.66 (1H, s), 8.06 (2H, s), two 1H triplets "
        "(2.44, 2.10) and a CH3 singlet: there is no CH2 to give triplets and the CH3 cannot be a "
        "singlet. Structure and spectrum do not match."
    ),
    "NMR-129": (
        "Integrations do not fit the structure (3-ethyl-1-phenylheptan-1-one): the benzoyl ortho "
        "signal (2H) is recorded as 1H and the branch CH (1H) as 2H. The total still matches the "
        "formula, so the automatic integration check passes, but students would be misled."
    ),
    "NMR-130": (
        "Stored structure is a free carbamic acid (R-NH-CO2H), which normally decarboxylates; the "
        "spectrum has no CO2H signal (expected > 10 ppm) and an extra 1H near 7.9 ppm. Probably a "
        "structure-recording error."
    ),
    "NMR-193": (
        "Same integration fault as NMR-129: the C(=O)CH2 doublet (2H) is recorded as 1H and the "
        "branch CH (1H) as 2H; totals still match the formula."
    ),
    # 2026-12-17 source verification (REVIEW_2026-12-14.md section 18): provenance, not chemistry.
    "NMR-074": (
        "Cited DOI 10.1021/acs.orglett.1028404 does not resolve at doi.org (handle API code 100) "
        "and no other record of this peak list was found, so the experimental spectrum cannot be "
        "traced to a publication. Re-enable once the original source is identified."
    ),
    "NMR-096": (
        "Same untraceable source as NMR-074 (DOI 10.1021/acs.orglett.1028404 does not resolve). "
        "The data look chemically consistent; withdrawn only because the source cannot be verified."
    ),
    # 2026-12-22 automated chemistry audit (audit_nmrexp_assignments.py) on ADV-001..ADV-750.
    "ADV-519": (
        "audit_case INT mismatch: integrations 1/1/1/1/1/1/2/3/2/2/1/6 cannot be partitioned "
        "from the molecule's symmetry-equivalent H groups (structure vs. spectrum mismatch)."
    ),
    "ADV-010": (
        "audit_case J mismatch: H-i (δ 2.00, q) lists 2 J values instead of 1; withdrawn pending source check."
    ),
    "ADV-107": (
        "audit_case J mismatch: H-e (δ 7.69, dd) lists only 1 J value instead of 2; withdrawn pending source check."
    ),
    "ADV-178": (
        "audit_case J mismatch: H-h (δ 6.72, d) lists 0 J values; withdrawn pending source check."
    ),
    "ADV-675": (
        "audit_case J mismatch: H-h (δ 7.08, td) lists 3 J values instead of 2; withdrawn pending source check."
    ),
    "ADV-719": (
        "audit_case J mismatch: H-c (δ 7.58, dt) lists 3 J values instead of 2; withdrawn pending source check."
    ),
}

RETIRED_CODES = frozenset(RETIRED_CASES)
