---
summary: Measure full-column H5MSM UTF-8 decoding separately from native identity queries.
issue: MolI/molsysmt#806
status: resolved
opened: 2026-12-28
closed: 2026-12-29
verification: measured
area: [form, h5msm]
guard: tests/form/file_h5msm/test_selected_atom_columns.py::test_full_text_columns_keep_labels_mask_order_and_storage
normative: devguide/h5msm_format.md
blocked_by: []
supersedes: []
---

# Reading full text columns from H5MSM

## What

The [HP35 report](https://git.uibcdf.org/MolI/molsysmt/issues/806)
identified a cost in the conversion of stored strings to the native
topology. [Native label queries](native_label_queries.md)
run later on the in-memory system. Keep the two measurements separate.

## How

Compare [d02ab6243](https://git.uibcdf.org/MolI/molsysmt/commit/d02ab62439887324cf07e7f36104a3471e9318c2)
with [ff676c255](https://git.uibcdf.org/MolI/molsysmt/commit/ff676c255bd9d6b2eff58ef0b8c594289e9c80a4).
The two exported packages shared the same data and Rust extension.
The only changed Python source in the timed package was
`molsysmt/form/_h5msm05_topology.py`. Its SHA-256 changed from
`189f7e83b48718bf13fb506fc714674bd4ae51550dd1564e9c0b8f550e22b5f8`
to `43305267a3660027c705c87e7b230cd60639c7e340b209f9c2190d577a2d08bf`.

Use the two `hp35-section.msv` archives and commands in the
[reproducer](https://git.uibcdf.org/MolI/molsysmt/issues/806).
Verify the SHA-256 of each extracted `structure.h5msm` before timing.

| Atoms | SHA-256 |
| ---: | --- |
| 104,856 | `85755ed116b8ed52b0cf21513ef98f137a43e3712c266685b0fb6c9de8e7398f` |
| 314,568 | `992cab9c8dfb31bbfd3a021ad38e1507364801c1f6069a2e62d8070cc0d7c11a` |

On Ixtlilton the run used Linux, Python 3.14.10, NumPy 2.5.5,
h5py 3.16.0 and pandas 3.1.1 with one thread per runtime. For each size,
start six fresh processes in old, new, new, old, old, new order. Import
MolSysMT and extract the input before starting the clock. Time two calls
to `msm.convert(str(path), to_form="molsysmt.MolSys")` with
`time.perf_counter()`, keeping the first object alive through the second
call. Sample `resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024`
in MiB after the second conversion. Peak RSS includes imports, extraction
and both conversions. The OS file cache was left intact.

| Atoms | Reader | First median (s) | Second median (s) | Peak RSS median (MiB) | Highest peak (MiB) |
| ---: | --- | ---: | ---: | ---: | ---: |
| 104,856 | Previous | 2.4263 | 0.9016 | 293.54 | 293.62 |
| 104,856 | Bulk | 2.3682 | 0.8224 | 293.26 | 293.49 |
| 314,568 | Previous | 4.0960 | 2.5584 | 535.12 | 535.30 |
| 314,568 | Bulk | 3.8226 | 2.3740 | 535.76 | 536.04 |

Each median uses three observations. These results describe this host
and these inputs. A small difference on the first read of the smaller
system falls within the observed timing spread.

Outside the timed processes, compare both readers on the same bytes.
All five native topology tables agreed with
`pandas.testing.assert_frame_equal(check_exact=True)`, including order,
null masks and dtypes. The ChemicalStatesDict payload, structure-to-state
indices, structure IDs, coordinates, boxes and times agreed exactly on
both ten-structure inputs, including the units of quantities.

```bash
python -B -m pytest --receptor=llm -q tests/form/file_h5msm/test_selected_atom_columns.py
```

## Why

h5py 3.14 and NumPy with StringDType can decode a complete
variable-length UTF-8 dataset in bulk. Conversion to Python strings
preserves the input contract of the existing decoder. The same null
mask and declared dtype still apply. Invalid UTF-8 raises even in a
masked row. The tests compare the fallback on the same data, preserve
composed and decomposed Unicode, inspect independent reads after edits
and check repeated row selection. They simulate the older h5py branch
in the current environment.

Partial reads, fixed-width text, other encodings and older dependencies
retain their existing paths. There is no storage change, extra cache,
dependency floor change or new scientific decision to record.

## Independent development check on 29 December 2026

MolSysViewer reported twelve successful HP35 session recoveries with
its own code fixed at `8e67b59b`. It alternated three new processes
per size and MolSysMT revision (`d02ab6243` and `77bb6c10f`).
The original sources, ordered identities, selection `[5, 15]`, Movie,
coordinates and boxes agreed across all ten structures within the
consumer's tolerance. The largest reported difference was 1.53e-5 Å.
Each process verified 1,992 files.

| Atoms | Python opening (s) | Session read (s) | Peak RSS (MiB) |
| ---: | ---: | ---: | ---: |
| 104,856 | 5.639 → 5.288 | 2.771 → 2.554 | 472.3 → 472.2 |
| 314,568 | 9.298 → 9.039 | 5.473 → 5.142 | 712.8 → 713.9 |

These are medians. Observed times overlapped on the larger system.
Keep the consumer's measurement separate from the isolated reader test.

## Resolution on 29 December 2026

The [MolSysViewer report](https://git.uibcdf.org/MolI/molsysviewer/src/commit/2e86cfac727fff219c62816549c58ae7a18b2fd3/devguide/performance/hp35_sender_20261229.md#session-recovery-and-movie)
confirms all twelve recoveries. The shared receipt in
`molsysviewer/local_data/qualification/pre-1.0/2026-12-29-p2-sender/`
passed the file checks against `SHA256SUMS` with manifest SHA-256
`85de5c4c27890edb77a417c74df8119f0659df09c3d8795c56cb0a8c44983c7e`.
The comparison includes iterator changes. The isolated reader measurement
above changes only the text decoder. See [atom projections](atom_parent_projections.md)
for the subsequent in-memory work.
