---
summary: Preserve the PSF inventory and CRD coordinates in both orders after checking the full atom axis.
issue: MolI/molsysmt#783
status: partial
opened: 2026-12-26
closed:
severity: high
verification: reproduced
area: [basic, form, convert]
guard: tests/basic/convert/mult_to_one/test_charmm_psf_crd.py::test_popc_pair_owns_one_axis
normative: devguide/forms_and_conversions.md
blocked_by: []
supersedes: []
---

# Combining CHARMM topology and coordinates in either order

## What

[MembraneMT](https://git.uibcdf.org/MolI/molsysmt/issues/783) supplied a
bundled POPC reproducer. At `4519a89f4` a PSF first could send the
CRD group index to a missing destination. Reversing the inputs could
lose a box supplied on the PSF. Both orders must retain the PSF
inventory, explicit bonds, charge assignments and force-field labels
together with the coordinates from the same CRD rows.

## How

The [composition](https://git.uibcdf.org/MolI/molsysmt/commit/c843463adc8de5c097df61a428e30f46330e69d3)
checks all rows before selection. [Card reading](https://git.uibcdf.org/MolI/molsysmt/commit/639e9f455978de350ec24472dba50a21295263f1)
retains segment boundaries, including when adjacent groups in different
segments share a number. See the [contract](../forms_and_conversions.md#complementary-charmm-cards)
and [working example](../../docs/content/user/cookbook/delivering_coordinates.md#combining-a-charmm-psf-and-crd).

```bash
python -m pytest --receptor=llm tests/basic/convert/mult_to_one/test_charmm_psf_crd.py tests/form/file_crd/test_card_access.py
```

## Why

The [pair tests](../../tests/basic/convert/mult_to_one/test_charmm_psf_crd.py)
compare 134 atoms and 133 explicit bonds against the independent inputs.
They cover both orders, paths and parsed objects, a supplied periodic
box, a nonzero test charge, a mismatch outside the selected atoms,
strict loss handling and Recorda. A swap of positions without any
change to row labels cannot be detected by these checks. Keep the
PSF for its original masses. The [development receipt](../release_1_0_status.md#graphs-and-charmm-cards-on-27-december-2026)
covers the bundled lipid. The [CHARMM-GUI replay](../release_1_0_status.md#charmm-gui-replay-on-29-december-2026)
also passed on the larger pair in both orders, as paths and as OpenMM
readers. MembraneMT's consumer confirmation remains open.
