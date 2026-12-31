---
summary: Move CIF and BinaryCIF reading and writing into the bundled Rust extension.
issue: MolI/molsysmt#771
status: partial
opened: 2026-12-21
closed:
verification: inspected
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

Use the [access inventory](../conversion_execution.md#comparing-conversion-and-access-coverage)
to locate the affected paths. The 31 December inventory assigns all 24
outgoing directions of the four input file forms to tests. Their preflight
is scoped. Four of eight external directions have a native alternative.
An assignment or registered adapter alone proves neither value fidelity
nor equivalent cost. Any new discrepancy needs an input, an independently
computed expectation and a guard on the owning boundary.
