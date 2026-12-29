---
summary: Keep generated AutoDock W rows separate from the physical PDBQT atom axis.
issue: MolI/molsysmt#807
status: resolved
opened: 2026-12-28
closed: 2026-12-28
verification: measured
area: [form, pdbqt]
guard: tests/form/file_pdbqt/test_hydrated_poses.py::test_interleaved_sites_keep_physical_atom_serials_and_branches
normative: devguide/forms_and_conversions.md
blocked_by: []
supersedes: []
---

# Recovering physical atoms and generated sites from a hydrated PDBQT ligand

## What

[BindingMT #2](https://git.uibcdf.org/MolI/bindingmt/issues/2) needs a
physical atom axis and a separate record of generated positions. The
ordinary reader rejects AutoDock type `W`. Treating this type as an
element or truncating the last two rows would give a false inventory.
The [provider issue](https://git.uibcdf.org/MolI/molsysmt/issues/807)
identifies the original 1UW6 input and two-pose control.

## How

Use the [public reader](../../../docs/content/user/tools/form/read_pdbqt_poses.md)
on the original UTF-8 payload. The BindingMT shared data directory
`water-docking-20261228` supplies both controls.

| Input relative to that directory | SHA-256 | Input positions selected |
| --- | --- | --- |
| `reference/example/hydrated_docking/solution/1uw6_ligand.pdbqt` | `d4f80a938e3348c537d98770d7b65ec20908025275c55b24c61448e97565d5ac` | 0 |
| `evidence/probe.pdbqt` | `dd6621344aaded47e8e8d9f77816077ac0b6325a5726cd4dd0b5d2cfb51648c5` | 1, 0 |

File and text returned equal reports, retained physical serials 1–12
and 14 and preserved the H-parent remark. Site 13 belonged to branch
1→7 and site 15 to 2→14. The two MODEL labels returned in order 2, 1.
The original payload remained unchanged. For each pose, all 13 physical
coordinates and both site positions matched the fixed columns in nm
within 1e−12 nm. Reopened Recorda operations reproduced both hashes and
the requested axis. The automated guard also exercises nonconsecutive
serials, invalid records and changes outside the selected models.

## Why

The [form contract](../../forms_and_conversions.md#native-autodock4-pdbqt-subset)
requires an explicit opt-in. Projected text retains serials for ordinary
getters. Only a separate source map can justify coordinates on an earlier
chemical axis. Water decisions remain with BindingMT.
[BindingMT confirmed](https://git.uibcdf.org/MolI/molsysmt/issues/807#issuecomment-20922)
the prepared ligand and fresh raw poses at `bad67eb7` with MolSysMT
`1e838a157`. The physical preparation matched the dry control byte for
byte and Recorda retained both input digests. All 91 consumer checks
passed. The guard detects removal of HD 14 or loss of either branch
when generated rows are interleaved. Processed derivatives with blank
charges remain outside this contract.
