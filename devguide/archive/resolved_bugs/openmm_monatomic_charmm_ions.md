---
summary: Recognize isolated CHARMM ions in OpenMM queries and native conversions.
issue: MolI/molsysmt#778
status: resolved
opened: 2026-12-26
closed: 2026-12-30
severity: high
verification: reproduced
area: [form, convert, get, iterator]
guard: tests/form/openmm_Topology/test_inventory_ions.py::test_ion_inventory_preserves_source_labels_and_elements
normative: devguide/forms_and_conversions.md
blocked_by: []
supersedes: []
---

# Reading CHARMM ion groups in OpenMM

[MembraneMT reported the discrepancy](https://git.uibcdf.org/MolI/molsysmt/issues/778).
The two-atom example on `d1ff89432` classified both `POT` and `CLA` as
small molecules on the OpenMM topology and the native copy. Changing
the atom names had no effect. Changing the group names to K and CL
restored the count. This could hide existing salt during preparation.

Run the [inventory tests](../../../tests/form/openmm_Topology/test_inventory_ions.py)
and the [PSF read tests](../../../tests/form/file_psf/test_contract.py).
The [implementation](https://git.uibcdf.org/MolI/molsysmt/commit/1c7374cf0d2a857ab248f9121909a9e4d3a46d70)
checks the complete source group and its edges in both paths. Test a
mismatched or missing element, a bond across groups, partial selection
of a larger group and a charge supplied by the source. Restrict Recorda
evidence to the final selection, including when the chemical and
mechanical inputs must be aligned before extraction.

The [shared receipt](../../release_1_0_status.md#ion-inventory-and-replacement-on-26-december-2026)
includes a replay against each PSF. Both sources gave 34 POT and 34 CLA
through the OpenMM topology, its iterator and conversion of the parsed
PSF to MolSys. Atom positions, element symbols, names, force-field types
and charge values agreed with independent reads of the ion rows.

| Source | Atoms | PSF SHA-256 |
| --- | ---: | --- |
| MolSysMT POPC membrane | 78,974 | `4c7f752b3ace6eec0b5cce1cd881a176daf1a42aac805cab00021b7e6a5440f0` |
| MembraneMT CHARMM-GUI step 6, OpenMM member | 78,917 | `8afb2dda334a2fc69ac307a7e1d287b4235a15273650a3ce17cdb98f60204af3` |

Keep the systems separate. The second input belongs to the local
[MembraneMT archive](https://git.uibcdf.org/MolI/membranemt/src/commit/605a7d57c21c101d6b75cb7a422958968699b1ef/legacy/README.md).
The receipt records its checksum and member path. It does not redistribute
that archive. Provider tests are complete. [MembraneMT confirmed](https://git.uibcdf.org/MolI/molsysmt/issues/778#issuecomment-17072)
the inventory from both PSFs on `5be89fb6e`. The open issue is ready for
closure review.

## Resolution

The regression requires two ions in the source OpenMM topology and both native projections. It checks that the original names, IDs and elements survive classification, including a repeated group selection.

The [30 December checks](../../release_1_0_status.md#source-and-consumer-follow-up-on-30-december-2026)
passed with the consumer confirmation above.
