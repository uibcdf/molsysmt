---
summary: Preserve existing labels and prevent new ion ID collisions during water replacement.
issue: MolI/molsysmt#779
status: resolved
opened: 2026-12-26
closed: 2026-12-30
severity: medium
verification: reproduced
area: [build, solvation]
guard: tests/build/test_add_ions.py::test_fresh_ion_ids_preserve_source_maps_and_labels
normative: devguide/recorda_provenance.md
blocked_by: []
supersedes: []
---

# Keeping identifiers when water becomes salt

The [MembraneMT example](https://git.uibcdf.org/MolI/molsysmt/issues/779)
uses a 2 nm cube and one K⁺ and one Cl⁻ with seed 17. On `d1ff89432`
the new blocks started their own atom, group and molecule labels, yielding
798 unique atom IDs for 800 atoms and 266 labels each for 268 groups
and 268 molecules. The atom maps remained correct. Queries by a specific
label could include an unintended site.

The [fix](https://git.uibcdf.org/MolI/molsysmt/commit/3b093053e0999fdced6d70350560e43112e02437)
shares the label allocator with solvent construction. Reserve all input
labels on each axis before removing water, then allocate unused positive
decimal strings across the two added populations together. Keep ambiguous
or missing input labels as supplied. This policy concerns atom, group and
molecule IDs in the native output. Use positional maps for identity.

Run [the placement tests](../../../tests/build/test_add_ions.py) and
[the solvation label checks](../../../tests/build/solvate/test_source_identifiers.py).
The [shared receipt](../../release_1_0_status.md#ion-inventory-and-replacement-on-26-december-2026)
covers 800, 268 and 268 distinct output IDs in the original example,
custom string labels, multiple calls, repeated seeds, unchanged inputs,
H5MSM, retained labels by position and the Recorda capture policy.
[MembraneMT confirmed](https://git.uibcdf.org/MolI/molsysmt/issues/779#issuecomment-17073)
the 800, 268 and 268 distinct output labels on `5be89fb6e`. The open
issue is ready for closure review.

## Resolution

The regression requires every fresh atom, group and molecule label to be absent from the complete source axis. It checks retained labels through the map, uniqueness after a second placement and exact persistence through H5MSM.

The [30 December checks](../../release_1_0_status.md#source-and-consumer-follow-up-on-30-december-2026)
passed with the consumer confirmation above.
