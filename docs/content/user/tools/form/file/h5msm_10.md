(user-tools-form-h5msm-10)=
# H5MSM 1.0

*Saving native molecular domains with explicit axes, units and provenance.*

H5MSM 1.0 is the default output of `msm.convert`, `msm.h5msm.write` and
`msm.h5msm.write_layers` for new files in MolSysMT 0.24.0 development. It stores optional
Topology, ChemicalStates, Structures, named Interactions and MolecularMechanics
domains. A file can contain a complete system or independent layers with their
declared index associations. The first stable publication is coordinated with
MolSysMT 1.0.

For a collaborator using MolSysMT 0.23.0, use the
{ref}`0.5 exchange recipe <cookbook-h5msm-023-exchange>` to check that
their reader can recover the stored layers.

## Reading inventory rows

With a stored topology, `msm.Iterator(path, element="atom", atom_id=True)`
walks atom labels. The cursor snapshots the selected values when it opens.
`start`, `stop` and `step` apply to the ordered selection, including repetitions.
Use a separate cursor for structure chunks. A missing atom ID gives `None`.
The strings `"None"` and `"<NA>"` remain labels. See the
{ref}`migration check <cookbook-h5msm-inventory-check>` for an example.

## Writing a system

When selecting atoms from a MolSys with topology, `msm.convert` updates
the chain indices in biological assemblies. For example, keeping only
the second of two chains maps its index from 1 to 0. An operation that
requires both chains is omitted. An operation that needs only the
retained chain keeps its rotation and translation. Keeping some atoms
of a chain does not reconstruct the rest of that chain.

The writer needs a common chain axis before selection. It rejects an
atom subset with assembly data from Structures alone or from independent
providers that have not been combined into one MolSys. Complementary
H5MSM layers that compose into one MolSys before selection supply this
axis. Selecting only structures leaves the chain indices unchanged.

```python
from pathlib import Path
from tempfile import TemporaryDirectory
import h5py
import numpy as np
import molsysmt as msm
from molsysmt.native import MolSys, Structures

molsys = MolSys(n_atoms=2)
molsys.structures = Structures(
    coordinates=msm.pyunitwizard.quantity(np.zeros((1, 2, 3)), "nm")
)
molsys.molecular_mechanics.forcefield = "unresolved_model_request"
molsys.molecular_mechanics.partial_charge = [0.25, -0.25]

with TemporaryDirectory() as directory:
    path = Path(directory) / "system.h5msm"
    msm.convert(molsys, to_form=path)
    with h5py.File(path, "r") as stored:
        assert stored.attrs["version"] == "1.0"
    restored = msm.h5msm.read(path)
    np.testing.assert_array_equal(
        restored.molecular_mechanics.partial_charge, [0.25, -0.25]
    )
```

Choose a new destination. Publication of a new file is atomic and refuses an
existing destination. Mechanical model requests, parameter values and original
assignment reports are persisted as supplied. Reading them preserves their
assessment status.

## Streaming an OpenMM trajectory

The {ref}`OpenMM reporter <Tutorial_OpenMM_H5MSMReporter>` creates a new
H5MSM 1.0 file on the first simulation step. It extends the requested
structural series with each sample. With topology enabled, the file
includes a fixed inventory, its declared chemistry and explicit assignments
to state 0. With `topology=False`, read the structures layer alone.
The simulation retains the mechanical model. Save that model separately
when you need its parameters. Close the reporter before sharing the file.
A new trajectory needs its own path.

## Saving mechanics on its own

```python
from pathlib import Path
from tempfile import TemporaryDirectory
import molsysmt as msm

with TemporaryDirectory() as directory:
    path = Path(directory) / "parameters.h5msm"
    msm.convert({"partial_charge": [0.25, -0.25]}, to_form=path)
    parameters = msm.convert(path, to_form="molsysmt.MolecularMechanics")
    assert list(msm.get(parameters, partial_charge=True)) == [0.25, -0.25]
```

Here the vector defines the atom count. With only scalar settings use
`msm.h5msm.write_layers` and supply `mechanics_n_atoms` explicitly.
Read the independent domain with `msm.convert` or `msm.h5msm.read_layers`.
A mechanics-only file lacks the inventory for `msm.h5msm.read` to return
a `MolSys`. Save the parent system when you need its chemical assignments.

## Reopening state-bound parameters

```python
from pathlib import Path
from tempfile import TemporaryDirectory
import molsysmt as msm
from molsysmt.native import MolSys

source = MolSys(n_atoms=2)
msm.set(source, formal_charge=[0, 0], partial_charge=[0.1, -0.1])
index = source.save_mechanical_parameters(chemical_state=0)
with TemporaryDirectory() as directory:
    path = Path(directory) / "bound.h5msm"
    msm.convert(source, to_form=path)
    assert msm.get(path, n_parameter_sets=True) == 1
    restored = msm.h5msm.read(path)
    parameters, report = restored.get_mechanical_parameters(index, return_report=True)
    assert report["status"] == "matched"
    assert list(msm.get(parameters, partial_charge=True)) == [0.1, -0.1]

    payload = msm.convert(restored.molecular_mechanics,
                          to_form="molsysmt.MolecularMechanicsDict",
                          format_version="1.0", strict=True)
    layer = Path(directory) / "mechanics.h5msm"
    msm.convert(payload, to_form=layer)
    recovered = msm.convert(layer, to_form="molsysmt.MolecularMechanicsDict",
                            format_version="1.0")
    assert recovered.get(n_parameter_sets=True) == 1
    binding = recovered.data["parameter_sets"][index]["binding"]
    assert binding["binding_sha256"] == report["binding_sha256"]
```

Files with [particle parameters](../../../foundations/native_world/classes/molsysmt_MolecularMechanics.md#particle-parameters)
use mechanical layer schema 3 in H5MSM 1.0, including when only a saved set
contains particles. The nested table preserves the combining rule,
ordered exceptions, supplied [bonded terms](../../../foundations/native_world/classes/molsysmt_MolecularMechanics.md#bonded-terms)
and [particle geometry](../../../foundations/native_world/classes/molsysmt_MolecularMechanics.md#particle-geometry).
Distance targets and virtual site definitions keep their particle indices
and units in both working and saved parameter sets.
Use `msm.get(saved, particle_parameters=True)` to recover the original
particle tuples and term values from a retrieved set. After reopening, use
{func}`molsysmt.molecular_mechanics.get_non_bonded_pair_parameters` to
check the working table or a retrieved set. A table without pair data
gives an unevaluated report. Without particles, saved sets use schema 2 and working
values alone use schema 1. Older readers reject unsupported schemas.
Explicit 0.6 output refuses both saved sets and particles. A file can retain the evidence
of an earlier chemical state. Retrieve each set on its parent to check
that it still applies.

## Reading layers and index associations

`msm.h5msm.read_layers(path, layers=["structures", "interactions"])` reads
the requested domains. An absent layer returns `None`; a present-empty
interaction collection returns `{}`. Independent layers can have different
atom axes. Equal counts establish correspondence only when declared in the
file's associations. `read` assembles a MolSys when those declarations support
one native system.

Counts and layer-version headers must be scalar integers. Readers reject
booleans, floats, numeric strings and arrays instead of rounding or parsing
them. Numbered collections must agree with their stored members. These checks
also apply to the metadata used by iteration and append. They leave valid
files unchanged. A selected-layer read does not certify omitted payloads,
and a byte-preserving file copy does not validate contents.

The root stores the file writer's version and creation time. Named analyses
retain their original scientific method, parameters, units, software versions,
coverage, occurrence indices and periodic images. Query and geometry
invalidation behavior is the native Interactions contract.

The domain codecs extend {ref}`H5MSM 0.5 <user-tools-form-h5msm-05>` with
the mechanics layer described under {ref}`user-tools-form-h5msm-06`.
Structural coordinates and boxes are stored in nm, time in ps, velocities in
nm/ps, temperature in K and energies in kJ/mol. Typed chemistry and mechanics
columns retain their declared encodings. Scalar mechanical quantities retain
their recorded units. Public queries follow your PyUnitWizard policy.

The ChemicalStates layer uses schema 3 for integer order evidence and
schema 4 when a state also records the basis of a covalent multiplicity.
An aromatic bond can carry this basis without an integer order.
See the {ref}`shared chemical-state schema <user-tools-form-h5msm-05>`.
When reopening a modular file, MolSysMT restores the original bond column order
if the file recorded it. Older files without that information use the schema's
field order.

## Named structure columns

Save a `Structures` or `MolSys` containing
{ref}`named scalar columns <user-foundations-structures-columns>`
using the default writer. The file preserves values, stored units, coverage,
historical status and provenance. A file with named columns uses Structures
layer schema 2 within H5MSM 1.0. A file without them uses layer schema 1.

```python
result = msm.h5msm.read_structure_column(
    path, "dock_score", structure_indices=[1, 0, 1]
)
```

The reader keeps the order and repetitions in the request. It reads the
requested values and status rows without loading coordinates or other column
payloads. Use `result["covered"]` for missing rows and `result["current"]`
for covered values that remain current under the column's declared
dependency on geometry.

To extend a file that contains named columns, load the system, append to it
in memory and write a new file. In-file append rejects this layer schema
before resizing the file. The 0.5 and 0.6 writers also reject named columns.

## Migrating and choosing older schemas

For a complete modular source, `msm.convert(source, to_form=destination)`
re-encodes its independent layers and axis maps into 1.0. Source 0.5 and 0.6 root
metadata are retained under `migration_source`. Conversion loads the stored
layers into memory. See {ref}`cookbook-migrating-h5msm-10`.

Explicit `format_version="0.5"` writes the mechanics-free schema.
`format_version="0.6"` writes the experimental intermediate schema. The named
helpers `migrate_to_05` and `migrate_04_to_05` still produce 0.5.
Legacy 0.3 and 0.4 files remain readable with a deprecation warning.
The legacy H5MSMFileHandler retains its 0.3/0.4 contract.

`msm.copy(path)` preserves the existing file bytes. File extraction preserves
the source's modular version while remapping the selected indices. Use
`convert` when the output should use the current default schema.
