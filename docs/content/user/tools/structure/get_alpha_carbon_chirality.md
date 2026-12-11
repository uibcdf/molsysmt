(Tutorial_Get_alpha_carbon_chirality)=
# Measure alpha-carbon chirality

Use {func}`molsysmt.structure.get_alpha_carbon_chirality` to inspect the
geometric handedness of standard amino acids and common Amber variants.
A newly inserted group can be measured as soon as it has topology and
coordinates. Work with whole peptide coordinates when using periodic boxes.
For an H5MSM trajectory, pass the structures and groups you want to measure.
The coordinate reader projects the resolved quartets in the selected structures.

```python
import molsysmt as msm

peptide = msm.build.build_peptide("AlaGlyVal")
measurement = msm.structure.get_alpha_carbon_chirality(
    peptide, group_indices=[2, 0, 1], structure_indices=[0],
)
print(measurement["group_indices"])
print(measurement["status"][0])
```

Each quartet lists the input atom indices in CA, N, C, CB order. The
unit-bearing scalar triple product is six times the signed tetrahedral
volume. A positive value gives the L-like orientation in this convention.
A reflection reverses the sign. Glycine is achiral at CA, while alternate
atom names, missing coordinates or coplanar geometry have separate statuses.
Use the statuses when deciding whether to pass a candidate to subsequent
preparation. Absolute stereochemical assignment uses {func}`molsysmt.physchem.get_cip_stereochemistry`.
