---
summary: Move CIF and BinaryCIF reading and writing into the bundled Rust extension.
issue: MolI/molsysmt#771
status: partial
opened: 2026-12-21
closed:
verification: measured
area: [form, convert, performance]
guard: tests/native/test_cif_file_handler.py::test_repacking_real_cif_preserves_document_and_molecular_data
normative: devguide/forms_and_conversions.md
blocked_by: []
supersedes: []
---

# Native CIF and BinaryCIF

## Decision on 31 December 2026

The maintainer brought the complete rewrite into active engineering work.
[#771](https://git.uibcdf.org/MolI/molsysmt/issues/771) owns the codecs,
projection checks and measurements. [#23](https://git.uibcdf.org/MolI/molsysmt/issues/23)
owns deterministic output from a native molecular system. Keep the current
provider available as an independent compatibility check. Promoting a reader
requires scientific parity, measured end-to-end benefit and a decision about
unsupported inputs. This plan does not change any public default.

## Boundary

The document layer owns blocks, ordered categories, names, source values,
missing-value kinds, encoding and file transport. A text value can be a raw
lexeme. A BinaryCIF value has a typed payload with a separate mask. Preserve
that difference through document edits. A quoted question mark and an
unknown value are distinguishable at this boundary. Preserve arbitrary
extension categories and the original file when byte identity matters.
A regenerated file can use different encodings.

The molecular projection owns atom identity, models, alternates, sequence,
entities, the unit policy, assembly operators and chemical interpretation.
A data block and a structure are different axes. Reuse the existing
[projection rules](../forms_and_conversions.md#cif-primary-observations).
Keep inference opt-in where specified and report source declarations,
omissions and the effective method through the existing conversion and
Recorda boundaries. Keep the quality data of a prediction with its source.
Do not infer a physical interpretation from B values.

## Delivery sequence

1. Keep the [CIF text parser and writer](../../rust/src/cif.rs) and
   [its Python transport](../../molsysmt/native/cif_file_handler.py) covered
   for gzip, tag filtering, block order and malformed loops. The installed
   [December receipts](../shared_development_data.md) cover text.
2. Build the BinaryCIF 0.3 reader and writer. Check all seven column
   encodings in the reader, typed output, mask codes, literal strings,
   checked expansion, requested columns and atomic file creation. Decode
   independent provider files and have the provider read the new output.
3. Give both handlers one tested projection to Structures and native
   inventory. Check requested blocks, reordered and repeated models,
   heterogeneous atom axes and selection local to each model. Remove the
   temporary DataContainer materialization only after checking the
   structured outputs directly. Preserve the external DataContainer form.
4. Exercise all four file forms through the public API. Compare getters,
   writable attributes or explicit refusals, and inventory and structure
   iterators. Bound decompression, output allocation and per-chunk work.
   Keep file ownership and cleanup correct after early stop and errors.
5. For #23, start from independent builder data. Export text and binary
   with and without gzip. Test atom and group IDs, auth and label names,
   chemistry, assemblies, masks, order and model labels. Report each
   unsupported field before opening an output path in strict mode.
6. Measure time and peak memory separately for transport, decoding,
   materialization, projection, first use, selected columns and repeated
   reads. Compare identical inputs with py-mmcif and, for text, Gemmi.
   Include 1VII, 1TCD, multi-model examples, 4V4Z, modified residues and
   ModelCIF with local quality scores. Verify installed extension identity
   and offline readback. Publish differences and the scope of any default
   switch before retiring a path.

## Acceptance evidence

### First native BinaryCIF checkpoint on 31 December 2026

Revisions `b2bae17c7` and `e8fd6f801` add the [column codecs](../../rust/src/bcif/mod.rs)
and share the [Structures projection](../../molsysmt/form/file_cif/_structures.py)
with text CIF. The MessagePack envelope uses `rmpv`. Rust decodes
ByteArray, FixedPoint, IntervalQuantization, RunLength, Delta,
IntegerPacking and StringArray. The writer emits signed or unsigned
32-bit integers, 64-bit floats, dictionary strings and optional masks.
The document API distinguishes literal strings from missing values.
Repacking preserves the logical data with fresh encodings. Both transports
support atomic creation, with or without gzip.

The materialized BinaryCIF path limits a category to 16,777,216 rows,
the document to 67,108,864 declared cells and expanded string data to
256 MiB. A tag selection skips payload decoding for omitted columns.
It still materializes the envelope, checks names and counts every
declared cell. The mutable table route builds PDBx tables. Explicit Structures
projections can use read-only columns directly. See the [conversion contract](../forms_and_conversions.md#cif-primary-observations)
for public routing, block and model axes and inspection behavior.

The Linux x86-64 release extension built from `e8fd6f801` had SHA-256
`2f910d7d5a0fd1db066c0485a58c9fb8e27285fbc730daed209597ebf2d1e86a`.
The test binary needs `molsysmt/data/xtc/md_1u19.xtc` from the same
revision alongside the Rust tree. All 104 library tests passed with
`cargo test --manifest-path rust/Cargo.toml --release --locked --offline --no-default-features --lib`.
The Python checks used `7e81962b1`, Python 3.14.10, mmcif 1.1.1 and
pytest-receptor. The two focused runs passed 119 codec, projection and
metadata checks and 37 access, chemical fidelity and doctest checks.
The sets overlap. The [benchmark checks](../../devtools/tests/test_benchmark_cif_documents.py)
also reject a missing category, altered alternate identity and changed
assembly translation.

The [comparison tool](../../devtools/scripts/benchmark_cif_documents.py)
at `27e4080d4` runs the reference and native readers in separate
processes. It verifies input and extension digests and checks results
after timing. For tables it includes every cell and the category and
column order. For Structures it checks structure IDs, positions, box,
occupancy, B, alternate sites and assembly operations. Both routes
call `msm.convert` for Structures, with `cif_block_index=0` on the native
side. The two timing stages are independent. Do not subtract one from
the other. To repeat from the checkout, run both stages for each input.

```bash
python -B -m devtools.scripts.benchmark_cif_documents molsysmt/data/bcif_gz/1tcd.bcif.gz --stage tables --repeats 3
python -B -m devtools.scripts.benchmark_cif_documents molsysmt/data/bcif_gz/1tcd.bcif.gz --stage structures --repeats 3
```

Each cell shows reference → native. Times in ms include transport.
Warm medians use three repeats after the first call, two for 4V4Z.
Peak resident memory in MiB includes the process up to the result
digest. The OS file cache was uncontrolled. For text, write the original
BCIF provider tables to a new plain file with
`mmcif.io.PdbxWriter.PdbxWriter(stream).write(handler.read_containers())`.

| Source | Stage | First ms | Warm ms | Peak MiB |
| --- | --- | ---: | ---: | ---: |
| 1VII BCIF gzip | Tables | 99.1 → 7.6 | 9.44 → 4.91 | 119 → 112 |
| 1VII BCIF gzip | Structures | 824.9 → 609.7 | 62.35 → 7.75 | 170 → 157 |
| 1TCD BCIF gzip | Tables | 147.2 → 22.1 | 32.38 → 15.63 | 122 → 117 |
| 1TCD BCIF gzip | Structures | 896.8 → 658.4 | 151.86 → 36.63 | 176 → 162 |
| 4V4Z BCIF gzip | Tables | 985.1 → 608.4 | 850.73 → 554.54 | 245 → 361 |
| 4V4Z BCIF gzip | Structures | 4725.7 → 1930.3 | 4022.93 → 1374.57 | 427 → 354 |
| 1VII CIF | Tables | 109.0 → 6.8 | 19.10 → 4.42 | 119 → 112 |
| 1VII CIF | Structures | 743.2 → 607.7 | 72.78 → 7.54 | 164 → 151 |
| 1TCD CIF | Tables | 196.1 → 28.4 | 101.51 → 20.56 | 122 → 117 |
| 1TCD CIF | Structures | 910.3 → 564.2 | 221.34 → 41.97 | 170 → 154 |

All ten bundled BinaryCIF documents also survived native writing and
readback through both readers with the same table and Structures digests.
Repeat this check separately from timing.

```python
from pathlib import Path
from devtools.scripts.benchmark_cif_documents import verify_round_trip

for path in sorted(Path("molsysmt/data/bcif_gz").glob("*.bcif.gz")):
    print(verify_round_trip(path))
```

The full 4V4Z table projection used about 116 MiB more peak memory.
Profile the envelope, column lists and row conversion before promotion.
The Structures gain includes selecting relevant fields. Repeat against
independent sources and Gemmi before changing defaults. A document
round trip does not cover de novo MolSys export (#23), complete native
inventory construction, or unrestricted chemistry and selection parity.

### Form access inventory

Use the [access inventory](../conversion_execution.md#comparing-conversion-and-access-coverage)
to locate the affected paths. The 31 December inventory assigns all 24
outgoing directions of the four input file forms to tests. Their preflight
is scoped. Four of eight external directions have a native alternative.
An assignment or registered adapter alone proves neither value fidelity
nor equivalent cost. Any new discrepancy needs an input, an independently
computed expectation and a guard on the owning boundary.

### Column projection and native export on 31 December 2026

At `9b19910c4` the explicit Structures path reads the selected categories
without creating provider tables. The four file routes passed 125 focused
checks. For 4V4Z BinaryCIF with gzip on Linux/Python 3.14.10, the same
extension and two timed repeats, table peak RSS decreased from 346.36
to 327.97 MiB against `18b124b4e`. Median elapsed time increased from
677.74 to 750.24 ms. The separate Structures run measured 320.32 MiB
and 1179.14 ms. The field digests remained `8b44071f5451cb0c` and
`4e58262b0d71ca67`. These local measurements leave the default unchanged.

For [#23](https://git.uibcdf.org/MolI/molsysmt/issues/23) see the
[coordinate profile](../forms_and_conversions.md#native-cif-coordinate-export).
Python still assembles the chemical projection. The Rust transport does
not guarantee full deposition fidelity or unbounded streaming.

### Inventory projection on 31 December 2026

An explicit block or model request to MolSys or Topology can now use
the same Rust document decoders as Structures. See the [form contract](../forms_and_conversions.md#cif-primary-observations)
and [independent provider tests](../../tests/form/file_cif/test_native_inventory.py).
The native route builds only the projected columns. Chemistry and
stable identity still use the common Python implementation. Ordinary
file conversion retains the independent reader. The audited conversion
and the fast path agree on a single selected model from a heterogeneous
block. All five topology adapters now pass the requested structure
positions to the shared inventory check. Existing positional arguments
and the all-model default are unchanged.

Run [the inventory benchmark](../../devtools/scripts/benchmark_cif_documents.py)
from the checkout with one thread per provider. Use a separate process
for each side, one first read and two warm reads with an uncontrolled
file cache. The following development observations used Linux, Python
3.14.10, mmcif 1.1.1 and release extension SHA-256
`2f910d7d5a0fd1db066c0485a58c9fb8e27285fbc730daed209597ebf2d1e86a`.

```bash
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 RAYON_NUM_THREADS=1
for entry in 1vii 1tcd 1l2y 4v4z
do
    python -B -m devtools.scripts.benchmark_cif_documents \
        "molsysmt/data/bcif_gz/$entry.bcif.gz" --stage inventory --repeats 2
done
```

Each pair gives the ordinary provider followed by the explicit block
reader. Peak RSS precedes hashing. The digest covers the ordered stable
tables, stored state atom data, component assignments, bond columns,
completeness, structure-to-state links and the Structures fields used
above. Both calls disable missing-bond inference.

| Input | First call (ms) | Warm median (ms) | Peak RSS (MiB) | Matching digest prefix |
| --- | ---: | ---: | ---: | --- |
| 1VII | 891.3 / 769.6 | 90.7 / 77.5 | 169.6 / 162.8 | `40cd91fd0ff6b6ed` |
| 1TCD | 1011.4 / 881.7 | 206.6 / 208.7 | 175.5 / 169.2 | `b45d11db4309da9f` |
| 1L2Y | 3724.1 / 3692.0 | 2753.8 / 2985.6 | 193.1 / 186.0 | `742a677bc1f88d30` |
| 4V4Z | 5883.0 / 5786.7 | 5047.6 / 4572.5 | 422.9 / 415.3 | `0ef3294f72ac2525` |

Repeated reads were slower in the 38-model 1L2Y case. These measurements
do not warrant changing the default. Profile the Python work per model,
compare independent sources and readers, and check the remaining
chemistry, memory and export cases before a change of provider.

### Regular ensembles and biological assemblies on 31 December 2026

The Python projection in `6c516efa0` checks the full repeated inventory,
including atom assignments and locally rebased bond endpoints, before
extracting one model. The [reader test](../../tests/form/mmcif_PdbxContainers_DataContainer/test_repeated_models.py)
also runs independent extraction of all 38 models of 1L2Y. Both paths
gave the same inventory SHA-256
`742a677bc1f88d30bab4cfd621a0f39ada7d5025ba6631a130eb6e425b51f70e`.
With the same extension and benchmark as above, the first reads took
2,006.4 and 1,816.4 ms and the two warm reads had medians of 472.1 and
771.5 ms for the provider and explicit Rust route respectively. Peaks
before digest were 186.5 and 181.5 MiB. These measurements cover this
regular layout. Keep the ordinary provider and the general model fallback.

The [writer](../forms_and_conversions.md#native-cif-coordinate-export)
exports effective assembly operations on all four file forms. Gemmi
0.7.5 parsed the two assemblies in the text control and transformed
(1, 2, 3) to (8, −19, 33) in angstroms for the second operation. The
shared reader rejects incomplete products and unknown references.
Independent readers and explicit source identities remain necessary.

For an additional offline check, use Sabueso's prediction-confidence
capture of AF-P52270-F1-model_v6.cif with SHA-256
`5f33a9bc769eed6f07d4e775431d714137fbc7f5a0d1bfcf1609c79683d66c41`.
With `get_missing_bonds=False`, ordinary and explicit block zero reads
gave the same inventory digest `c7c9e46d720633f8` for 1,925 atoms and
251 groups. After writing a CIF and a gzip BinaryCIF and reading each
both ways, atom names, IDs and group names matched. Coordinates and B
values agreed within 1e-12 in nm and square nm respectively. The input
warning about local pLDDT belongs to the ModelCIF. The coordinate export
retains the B values without the predictor's quality tables.


## Atom-site projection on 1 January 2027

The explicit readers now share [column projection](../../rust/src/cif_sites.rs)
for numeric model keys and original spellings, atom IDs, Cartesian
coordinates, occupancy and B. A private block reuses its model axis
within the same call. The [projection tests](../../tests/form/file_cif/test_native_inventory.py)
cover all four formats, selection, alternates, invalid model labels,
nonfinite B, iterator results and per-model evidence. The current
editable extension from December falls back to the Python projection.
Rebuild the extension to enable both new functions.

The initial warm inventory reads were 0.346 and 0.305 s for 1L2Y
and 4.169 and 3.738 s for 4V4Z, ordinary and explicit respectively.
On the latter explicit call cProfile attributed 1.419 s to model
numbers and 0.596 s to observation reading. Profiling adds overhead.

For the comparison below, run the inventory and structures workers
from the benchmark above with two warm repeats. For the Python control,
remove only the two new projection functions in a fresh worker. The
local test used the December release transport and an isolated PyO3
module compiling the current CIF sources with `-C opt-level=3`.
Only the two projection functions were loaded from that module.
The projection module SHA-256 was
`680590031e3a8f85c00d448bffb120065e5500c86059f64f4aff4dba0df5d151`.
This measures the projection on identical decoded columns. Repeat on
the installed extension before a provider decision.

| Source and target | First read in ms, Python / Rust | Warm median in ms, Python / Rust | Peak MiB, Python / Rust | Matching digest prefix |
| --- | ---: | ---: | ---: | --- |
| 1L2Y MolSys | 1053.4 / 1064.3 | 344.4 / 323.6 | 181.7 / 181.7 | `742a677bc1f88d30` |
| 1L2Y Structures | 744.0 / 710.7 | 128.3 / 104.5 | 166.4 / 167.3 | `15f796968003f4e0` |
| 4V4Z MolSys | 5003.5 / 4519.8 | 4129.7 / 3463.1 | 415.6 / 417.0 | `0ef3294f72ac2525` |
| 4V4Z Structures | 1568.3 / 1173.3 | 973.8 / 529.8 | 320.1 / 320.6 | `4e58262b0d71ca67` |

P52270 retained the inventory digest above on both paths. Reopening
the text and gzip binary exports preserved names, IDs, positions and B.
The remaining scientific projection includes hierarchy and chemistry.

### Recorda owner review

At `09729441a` with Recorda `90017534c0d4019111f143f5b25c0301a901bb5a`,
the [journal controls](../../tests/form/file_cif/test_native_inventory.py)
compare ordinary and captured MolSys inventories, structures and bonds.
Reopening the nested conversion by operation ID checks the parent,
block zero, model indices `[1, 0, 1]`, the effective transport and
projection engines, four source rows and disabled bond inference.
The caller can suppress outputs while retaining the same coordinates.
Conflicting source labels `1` and `01` leave a failed operation in the
journal. Split projections retain counts by model. Capture remains
bounded by the [conversion policy](../recorda_provenance.md).

Run the following on the installed extension and repeat with the two
projection symbols absent. The local checks passed 52 cases on each
path using the isolated module above and the earlier editable build.

```bash
python -B -m pytest -p pytest_receptor.plugin --receptor=llm -q \
  tests/form/file_cif/test_native_inventory.py \
  tests/form/file_cif/test_native_structures.py \
  tests/basic/test_recorda_call_provenance.py \
  -k 'recorda or owner_review or column_projection or public_fields or policy or validation_failure or nested_requests'
```

Repeat when the observation parser, provider, model axis, alternate-site
policy or capture bridge changes. The installed build and the remaining
hierarchy and chemistry projections still need their own checks.

### Installed projection comparison

Use the [benchmark](../../devtools/scripts/benchmark_cif_documents.py)
from a clean directory with the installed package first on the import
path. Verify the loaded extension and its digest before timing. The
option below requires both Rust projection functions. Each stage uses
three independent workers. `reference` reads through py-mmcif, `native`
uses explicit block zero and `native_python` removes only the two
projection functions in its own process. The three results must agree
on data, input, extension and build profile.

```bash
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 RAYON_NUM_THREADS=1
for entry in 1l2y 4v4z
do
    for stage in structures inventory
    do
        python -B -m devtools.scripts.benchmark_cif_documents \
          "molsysmt/data/bcif_gz/$entry.bcif.gz" --stage "$stage" \
          --repeats 2 --compare-projections
    done
done
```

For an installed wheel, keep only the benchmark tooling and fixture
paths in the working directory. The checkout package can otherwise
shadow the installation. Compare all three digests before considering
timing. The 1L2Y control on the December extension
`2f910d7d5a0fd1db066c0485a58c9fb8e27285fbc730daed209597ebf2d1e86a`
gave matching Structures digests with medians of 363.3 ms for
py-mmcif and 115.4 ms for explicit block zero using Python projection.
That extension lacks both new symbols. This is a two-worker baseline.

The same editable build passed four benchmark checks and 959 focused
tests with 25 warnings about heterogeneous models and one legacy H5MSM
warning. Repeat the selection with the installed extension.

```bash
python -B -m pytest -p pytest_receptor.plugin --receptor=llm -q -m 'not network' \
  tests/form/file_cif tests/form/file_cif_gz tests/form/file_bcif tests/form/file_bcif_gz \
  tests/native/test_cif_file_handler.py tests/native/test_bcif_file_handler.py \
  tests/conversion_truth/test_native_cif_assemblies.py tests/conversion_truth/test_native_cif_export.py \
  tests/basic/test_recorda_call_provenance.py devtools/tests/test_benchmark_cif_documents.py
```

The [shared receipt](../shared_development_data.md#available-inputs)
under `qualification/cif-projection-771-20270101-b40be6965` pins the
19 artifacts for the installed comparison. The exact producer was
`b40be6965005367c8b5bd60c59c18fafb6b45161`. The offline build used
Rust 1.100.0 and Python 3.14.10 on Linux x86-64. The ABI3 wheel SHA-256
was `49dc2b74d1b2de6ded8bfe124fa531c0426cf6988114dd902ab879c5224263ae`.
The installed extension SHA-256 was
`18e3967700b44ee31121231f6ea0bbc2644262f2fcadb5ba47df11ea168363b2`.
The import check found both projection functions and the 108 reviewed
public exports. The three launcher files record the actual run.

For a single replay, stage `tests`, `devtools`, `pyproject.toml` and
`docs/content/user/cookbook/copying_disk_systems.md` from this commit
in the clean working directory. Use `-c pyproject.toml --import-mode=importlib`
and the installed wheel's dataset paths. Initial collection failed on
a relative import. The importlib run passed 962 of 963 cases. The
Cookbook test passed separately when the page was staged. The two
JUnit files account for 963 distinct passing cases. The 27 warnings
include 25 heterogeneous models, one legacy H5MSM read and an
unregistered `tier1` marker.

Each cell below gives the median of two warm reads in ms. The last
column identifies the common output digest prefix. Each worker also
records a first read, peak memory and the full input and output digests.

| Source and target | py-mmcif | Native transport with Python projection | Native transport with Rust projection | Digest |
| --- | ---: | ---: | ---: | --- |
| 1L2Y Structures | 345.37 | 121.36 | 87.05 | `15f796968003f4e0` |
| 1L2Y MolSys | 359.35 | 333.67 | 270.37 | `742a677bc1f88d30` |
| 4V4Z Structures | 4487.52 | 811.26 | 498.48 | `4e58262b0d71ca67` |
| 4V4Z MolSys | 4355.40 | 3978.21 | 3481.05 | `0ef3294f72ac2525` |

On 4V4Z the native MolSys worker peaked at 423.95 MiB with Rust
projection and 415.21 MiB with Python projection. The Structures
peaks were 320.14 and 319.55 MiB. Keep the explicit route and the
independent reader. Profile the remaining inventory pass over atom
names, group boundaries, chain and entity labels, and formal charges.
Preserve the checks for author and label names, insertions, alternates
and heterogeneous models before changing that pass.

### Name resolution in the inventory

On 1 January, a profile of the installed `b40be6965` wheel on 4V4Z
showed 299,280 calls to the site name resolver. They took 0.401 s
cumulatively in one instrumented run. In `2839ec936` the inventory
chooses the preferred column once per field. A missing author name
still falls back to the corresponding row's label. A missing pair
still raises a format error. The revised profile spent 0.238 s in
the name generator. Bond accumulation and native table construction
remain candidates for separate measurements.

The paired experiment unpacked the [installed wheel](#installed-projection-comparison)
in private scratch. It ran two fresh Python processes, first with the
original files and then with only the two Python files modified under
`molsysmt/form/mmcif_PdbxContainers_DataContainer`. Both processes used
the same native decoder and Rust extension. For each bundled BCIF.GZ
source, run one warm-up and three timed calls to
`msm.convert(path, to_form="molsysmt.MolSys", cif_block_index=0, get_missing_bonds=False)`.
Compare each result with `_digest(result, "inventory")` from
`devtools/scripts/benchmark_cif_documents.py` outside the timed interval.

| Source | Original warm calls (ms) | Revised warm calls (ms) | Inventory SHA-256 |
| --- | --- | --- | --- |
| 1L2Y | 252.26, 242.33, 261.77 | 268.98, 255.02, 238.27 | `742a677bc1f88d30bab4cfd621a0f39ada7d5025ba6631a130eb6e425b51f70e` |
| 4V4Z | 3041.67, 3030.43, 3157.80 | 3107.20, 2871.55, 2739.58 | `0ef3294f72ac2525fa12b8531dab3662cbf532e6ef0002fa52f271b255d6dd31` |

All twelve digests matched their source. The distributions overlap.
These timings describe one development comparison. The 248 focused
CIF tests ran during development. The final [inventory tests](../../tests/form/file_cif/test_native_inventory.py)
include both transports, the independent container provider, author
fallback, missing labels, alternate sites, insertions and formal charges.
The conversion owner review checks nested Recorda calls, reopening,
output suppression and failed projections. No separate name lookup
operation is required. Repeat the comparison after changes to the
precedence rules or the native projection. The default reader remains
unchanged.

### Bond assembly and normalization

On 1 January, the 4V4Z profile on the installed extension showed
151,844 calls to the accumulator, with 0.717 s cumulative time in
`add`, 0.282 s constructing the table and 0.483 s across two calls
to native normalization. The component rebuild includes the second
normalization. These are instrumented timings.

In `c8d939acc`, mapped template edges enter the accumulator directly.
The ordered pair is stored once as the key and the pair owns its
metadata. Alternate-site remapping still merges colliding records.
The native validator checks strict lexicographic order and orientation
before omitting sorting and the Python set of unordered pairs. It still
validates endpoints, evidence, directional roles and stereo references.
Reversed inputs use the general route. The [storage test](../../tests/native/test_chemical_state_storage.py)
compares both routes and rejects duplicates before publishing a change.

The [same wheel experiment](#name-resolution-in-the-inventory) compared
the two name-resolution modules from `e05dac3b3` against those modules
plus the revised bond accumulator, MolSys converter and native chemical
state module. Both workers used the same installed extension. All twelve
inventory digests matched the preceding table.

| Source | Baseline warm calls (ms) | Revised warm calls (ms) |
| --- | --- | --- |
| 1L2Y | 274.71, 256.08, 244.11 | 233.27, 297.21, 267.35 |
| 4V4Z | 3001.42, 2806.95, 2850.29 | 2540.03, 2485.17, 2803.94 |

The 4V4Z median fell by 10.9 percent. The small source showed no
consistent improvement. This is a local comparison on unchanged Rust
code. The 356 focused tests cover [template reuse and conflicts](../../tests/form/mmcif_PdbxContainers_DataContainer/test_chemical_state_fidelity.py),
alternate sites, declared links, TPO, repeated models, inventory and
native storage. The existing conversion record retains connectivity
counts, inference policy and completeness. The inventory tests reopen
nested Recorda operations, verify suppressed outputs and check failed
model projection. Repeat after a change to merge rules, ordering or
native chemistry. Profile the component labels separately before
changing reconstruction.

## Component labels on 2 January 2027

The profile of 4V4Z found 10,794 groups and 10,794 components. Type and
name inference scanned the group axis for each component. In `35d99133d`,
the rebuild gathers group positions once in inventory order. Both
inferences use these rows. The existing first assigned component per
group rule still applies. A component with no represented group keeps
missing labels. The [native test](../../tests/native/test_chemical_state_edits.py)
checks interleaved groups, repeated and reversed peptide sequences,
water, ions, lipids and rebuilding names independently of types.

The [installed wheel comparison](#name-resolution-in-the-inventory)
used the CIF and chemistry modules from `40181ef12` on both sides,
replacing only `_chemical_components.py` and `_chemical_edits.py` in
the revised worker. The 4V4Z instrumented run went from 404 and 145 ms
for type and name inference to 129 and 25 ms, plus 8 ms for the shared
grouping. All twelve inventory digests matched the earlier table.

| Source | Baseline warm calls (ms) | Revised warm calls (ms) |
| --- | --- | --- |
| 1L2Y | 366.83, 289.63, 264.21 | 248.10, 244.04, 244.44 |
| 4V4Z | 2877.38, 2745.04, 2735.73 | 2725.99, 2409.18, 2321.96 |

The 4V4Z median decreased by 12.2 percent in this local comparison.
The 385 focused cases passed, including chemical editing, hierarchy,
CIF inventory, biological assemblies and repeated models. The existing
conversion record still reports the same connectivity scope. The tests
reopen nested operations, verify output suppression and check failures.
Recheck the result and evidence if group membership or the classifier
changes. This comparison leaves the default reader unchanged.

## Provider import precedence

On 2 January 2027 an isolated Python process reproduced a change to
`sys.path` while opening 181L with the ordinary reader. Importing
`mmcif.io.BinaryCifReader` alone reproduced it. In mmcif 1.1.1 the
compiled adapter fallback prepends the installation directory when its
core import fails. The explicit Rust projection did not change the path.

In `cae49d956`, the shared import boundary removes only that exact
single extra prefix, leaving other changes alone. This also covers the
text reader, CCD, PDBx container and prediction candidate paths. The
[isolated regression](../../tests/native/test_bcif_file_handler.py)
checks both readers on 1,441 atoms. The source run includes the
inventory, alternate-site, model and CCD controls. The conversion owner
retains the same provider, selected axes and Recorda evidence, including
the nested call, output filtering and failed projection. Repeat after
a provider update or change of import boundary. The guard covers the
first import by MolSysMT. Earlier imports by other clients can already
have changed the process search order.
