---
summary: Separate SMILES source multiplicities from RDKit perception on native bonds.
issue: MolI/molsysmt#805
status: partial
opened: 2026-12-28
closed:
verification: measured
area: [form, convert, physchem, native, h5msm]
guard: tests/form/string_smiles/test_multiplicity_evidence.py::test_sorted_ring_closure_and_selected_incident_bonds_keep_source_axis
normative:
blocked_by: []
supersedes: []
---

# Tracing covalent multiplicities to SMILES notation

## What

[Sabueso #23](https://git.uibcdf.org/MolI/sabueso/issues/23) reported
[MolSysMT #805](https://git.uibcdf.org/MolI/molsysmt/issues/805).
On `4cf46dee6` the native graphs from ethanol, ethene, benzene and
ibuprofen had the expected multiplicities. All effective origins were
unassessed, including the written double bond of `C=C`. Relationship
evidence was present. The [SDF contract](https://git.uibcdf.org/MolI/molsysmt/issues/718)
covered a different input path.

## How

[The provider revision](https://git.uibcdf.org/MolI/molsysmt/commit/922550d1d65ce7dd6dae3275733a16afd32ec760)
retains evidence on the chemical-state bond axis before sorting and
selection. Use the [direct conversion](../forms_and_conversions.md#read-only-chemical-coverage-assessment)
with RDKit available. The following control ran on Linux, Python 3.14.10
and RDKit 2026.09.2.

```python
from collections import Counter
import molsysmt as msm

model = msm.convert("smiles:CC(C)Cc1ccc(C(C)C(=O)O)cc1", to_form="molsysmt.MolSys")
report = msm.physchem.get_chemical_readiness(model)
field = report["fields"]["covalent_multiplicity"]
assert Counter(zip(field["values"], field["origin"], field["basis"])) == {
    (1, "explicit", "smiles_default"): 8,
    (2, "explicit", "smiles_explicit"): 1,
    ("aromatic", "explicit", "smiles_aromatic"): 6,
}
assert report["fields"]["bond_order"]["missing_indices"].size == 6
```

```bash
python -m pytest --receptor=llm -q -m "not network" \
  tests/form/string_smiles/test_multiplicity_evidence.py \
  tests/physchem/test_get_chemical_readiness.py \
  tests/build/add_missing_hydrogens/test_preparation_history.py
```

The [independent controls](../../tests/form/string_smiles/test_multiplicity_evidence.py)
also distinguish `c1ccccc1` from `C1=CC=CC=C1`, exercise an integer changed
during perception and check that an arbitrary RDKit graph cannot establish
source notation. The field reports effective multiplicity. It does not
reconstruct a lost Kekulé representation. See the
[public contract](../../docs/content/user/tools/physchem/get_chemical_readiness.md)
for basis values and the [storage rules](../h5msm_format.md#covalent-multiplicity-basis)
for compatible readers.

## Why

Aromatic bonds can lack an integer order. Requiring all orders to be present
would discard known aromatic assignments. Conversely, a known relationship
does not prove that its multiplicity came from a source. For stored SDF
integers, only the independent order evidence can support the effective
value. Fixed-state hydrogen preparation keeps the input audit in the
[history](../../tests/build/add_missing_hydrogens/test_preparation_history.py).
On the conversion leg [Recorda](../recorda_provenance.md) carries counts,
without record names or sequences.

Sabueso owns the decision to use these distinctions for compound recognition.
Consumer confirmation on the published revision remains pending.
