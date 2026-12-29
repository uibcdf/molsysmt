---
summary: Verify optional Recorda capture at the conversion, extraction and preparation boundaries.
issue: MolI/molsysmt#817
status: resolved
opened: 2026-12-29
closed: 2026-12-29
verification: measured
area: [basic, build, tests]
guard: tests/basic/test_recorda_call_provenance.py::test_nested_requests_keep_the_same_session_and_exclude_sibling_calls
normative: devguide/recorda_provenance.md
blocked_by: []
supersedes: []
---

# Checking MolSysMT's Recorda boundaries

## What

[MolSysSuite #139](https://git.uibcdf.org/MolI/MolSysSuite/issues/139)
requested an owner review. [#729](https://git.uibcdf.org/MolI/molsysmt/issues/729)
remains historical evidence. The applicable [owner instructions](../../recorda_provenance.md#owner-review)
separate family verification from the list of implemented capture sites.

## How

Use Linux x86-64 and Python 3.14.10 with the development dependencies.
From [MolSysMT 9a8072633](https://git.uibcdf.org/MolI/molsysmt/commit/9a8072633a9937da03869583b562ef38beb3f2ad),
point `RECORDA_ROOT` to a clean export of
[Recorda 90017534](https://git.uibcdf.org/MolI/recorda/src/commit/90017534c0d4019111f143f5b25c0301a901bb5a).
Use a private working directory for temporary journals.

```bash
export PYTHONPATH="$PWD:$RECORDA_ROOT/src"
python -B -m pytest --receptor=llm -q \
  tests/basic/test_recorda_call_provenance.py \
  tests/build/test_preparation_recorda.py \
  tests/build/make_bioassembly/test_structure_selection.py
```

The run checked both packages' imported module paths in the pytest
process. The local Rust extension SHA-256 was
`ccc6c90705b87ffd1a0d453fcbbbc0ad92e3221216a751e582ede35831b81fdf`.
The same controls ran with the package source of
[PR #820](https://git.uibcdf.org/MolI/molsysmt/pulls/820) at
`edfae1fca7fe4ca674eb04ef583cab0c427322ad` and the strengthened tests.
Both runs passed all 46 cases. The five preparation warnings identify
structural attributes dropped under the exercised policies.

## Why

A returned view by itself gives no assurance that the stored execution
reopens, respects filtering or retains the ordinary scientific result.
The [call controls](../../../tests/basic/test_recorda_call_provenance.py)
compare coordinates and exception types, inspect actual conversion legs
and source positions, and reopen parent, child and failed operation IDs.
The child's record excludes sibling calls. Filtering can omit inputs,
outputs or an entire profile. A provider without `call` still allows
ordinary use.

The [preparation controls](../../../tests/build/test_preparation_recorda.py)
exercise one execution, failed insertion and a bounded report containing
16 of 17 operations and 32 of 34 chain copies with the full counts.
[Assembly checks](../../../tests/build/make_bioassembly/test_structure_selection.py)
cover model order, original maps, alternates and invalid positions.

## Resolution on 29 December 2026

The synchronized guide landed in `25d5e7ca8`. Its SHA-256 is
`af0e1766239bb8bc41174e04e232df51064492ef72bf5b4e482d28af0bce39f4`.
The hosted policy and Conda publication checks failed on the PR revision.
The corresponding local checks passed. This receipt covers the named
source families only. Other engines, installed artifacts and release
qualification need their own evidence. The optional runtime contract
remains unchanged.
