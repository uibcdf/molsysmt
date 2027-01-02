(Cookbook_Copying_Disk_Systems)=
# Copying a stored system

*Keeping file snapshots and editable native copies independent.*

Omit the destination for a session-owned temporary snapshot, or choose a filename
for persistent storage. Convert to a native object when you want to edit
coordinates in memory. These operations have different ownership and lifetimes.

:::{versionadded} 1.0.0
:::

## Copying the stored bytes

This example writes bundled particle coordinates as default H5MSM 1.0, then creates
both automatic and persistent copies. Raw copying does not deserialize the
molecular data. A caller-owned Python context manages the demonstration source
and persistent destination; MolSysMT manages the separate automatic snapshot.

```python
import filecmp
import h5py
import tempfile
from pathlib import Path
import numpy as np
import molsysmt as msm
from molsysmt.native import Structures
puw = msm.pyunitwizard

with tempfile.TemporaryDirectory() as directory:
    source = Path(directory) / 'source.h5msm'
    destination = Path(directory) / 'snapshot.h5msm'
    coordinate_file = msm.systems['particles 4']['traj_particles_4.xyznpy']
    structures = Structures(coordinates=msm.get(coordinate_file, coordinates=True))
    msm.h5msm.write_layers(str(source), structures=structures)
    with h5py.File(source, 'r') as stored:
        assert stored.attrs['version'] == '1.0'
    automatic = msm.copy(source)
    snapshot = msm.copy(source, output_filename=destination)
    assert filecmp.cmp(source, automatic, shallow=False)
    assert filecmp.cmp(source, snapshot, shallow=False)

    molsys = msm.convert(automatic, to_form='molsysmt.MolSys')
    molsys_working = msm.copy(molsys)
    original = msm.get(
        molsys, selection=[0], structure_indices=[0], coordinates=True)
    moved = original + puw.quantity(np.array([1., 0., 0.]), 'nm')
    msm.set(molsys_working, selection=[0], structure_indices=[0],
            coordinates=moved)
    np.testing.assert_array_equal(
        puw.get_value(msm.get(molsys, selection=[0], structure_indices=[0],
            coordinates=True), to_unit='nm'),
        puw.get_value(original, to_unit='nm'))
    np.testing.assert_allclose(
        puw.get_value(msm.get(molsys_working, selection=[0],
            structure_indices=[0], coordinates=True), to_unit='nm'),
        puw.get_value(moved, to_unit='nm'))
    assert filecmp.cmp(source, snapshot, shallow=False)
# The session-owned copy outlives the caller's context above.
assert Path(automatic).is_file()
```

## Sharing an open reader

For an open MDTraj DCD reader, calling
`msm.convert(reader, to_form="mdtraj.DCDTrajectoryFile", copy_if_all=False)`
returns the same object. Both references share a cursor and closing either
closes the reader. Open the path again for an independent cursor. MDTraj
XTC, PDB and AMBER restart readers follow the same ownership rule.

For an open MDTraj PDB or GRO reader, inspect the first two groups before
choosing atoms to copy. Each row gives the original position of every atom
in that group. Inventory inspection preserves the caller's cursor.

```python
rows = msm.Iterator(reader, element="group", group_name=True, atom_index=True,
                    chunk=2, output_type="dictionary")
first_groups = next(rows)
```

For an MDTraj GRO reader, copy its provider topology independently of
coordinates. A repeated atom selection produces one row per retained
atom in source order. The selected provider graph retains only bonds
with both endpoints in the selection.

```python
topology = msm.convert(reader, to_form="mdtraj.Topology", selection=[2, 0, 2])
assert topology.n_atoms == 2
assert msm.get(topology, element="atom", atom_name=True) == msm.get(
    reader, element="atom", selection=[0, 2], atom_name=True
)
```

If a companion MDTraj topology supplies segment IDs, use
`msm.convert([reader, topology], return_report=True)` to check for
loss before relying on the native inventory. The `segment_id` issue
identifies a selected group with a nonblank segment label. Keep the
provider topology to retain these labels.

To keep both domains from an MDTraj GRO reader, convert the same
selection to MolSys. The report covers the selected inventory and
geometry. The topology and coordinate columns share the atom order.

```python
system, report = msm.convert(reader, to_form="molsysmt.MolSys",
                             selection=[2, 0, 2], return_report=True, strict=True)
assert system.topology.n_atoms == system.structures.n_atoms == 2
assert not report.is_lossy
```

For an open MDTraj PDB, GRO or AMBER restart reader, gather two
occurrences of the first structure in separate blocks. The caller
retains ownership of the original reader.

```python
blocks = list(msm.Iterator(reader, structure_indices=[0, 0], chunk=1, coordinates=True))
assert len(blocks) == 2
```
To work on a subset, request `to_form="molsysmt.Structures"` with your
atom and structure selections.

To inspect the box and simulation time at selected XTC positions, you can
ask for both in one call. Each distinct position is read once for this
query. The two copies of position 2 keep the same stored step label.

```python
import mdtraj as md

with md.open(str(msm.systems["rhodopsin"]["md_1u19.xtc"])) as reader:
    reader.seek(1)
    samples = msm.get(
        reader, structure_indices=[2, 0, 2], time=True, box=True,
        structure_index=True, structure_id=True, output_type="dictionary",
    )
    assert reader.tell() == 1
    assert samples["structure_index"] == [2, 0, 2]
    assert samples["structure_id"] == ["20000", "0", "20000"]
    assert samples["box"].shape == (3, 3, 3)
    np.testing.assert_allclose(puw.get_value(samples["time"], to_unit="ps"), [40, 0, 40])
```

The decoder still needs a working buffer. MolSysMT requests zero output
atoms for this query. If a selected XTC or DCD structure has no cell,
the box series for that selection is `None`. Query the periodic structures
separately to recover their boxes. With Recorda enabled on a conversion
to `molsysmt.Structures`, inspect `trajectory_read` in the conversion leg
for the number of distinct structures without a cell.

## Copying a coordinate file and saving a selection

DCD, XTC and TRR byte copies have the same lifetime rules. DCD decoding
requires optional MDTraj. XTC and TRR use the native codecs. In this DCD
example, the source carries coordinates without a topology. The H5MSM
output keeps that structural scope.

```python
source = msm.systems['chicken villin HP35']['traj_chicken_villin_HP35_solvated.dcd']
with tempfile.TemporaryDirectory() as directory:
    snapshot = msm.convert(source, to_form='file:dcd',
        output_filename=Path(directory) / 'snapshot.dcd')
    assert filecmp.cmp(source, snapshot, shallow=False)
    selected = msm.convert(source, to_form='molsysmt.Structures',
        selection=[3, 1], structure_indices=[2, 0])
    assert selected.coordinates.shape == (2, 2, 3)
    destination = Path(directory) / 'selected.h5msm'
    msm.convert(source, to_form=destination,
        selection=[3, 1], structure_indices=[2, 0])
    restored = msm.convert(destination, to_form='molsysmt.Structures')
    np.testing.assert_allclose(puw.get_value(restored.coordinates, to_unit='nm'),
        puw.get_value(selected.coordinates, to_unit='nm'), atol=1e-6)
```

The input remains unchanged. Explicit source aliases are rejected even for a
whole-file output. `copy_if_all=False` returns the source only with all atoms,
all structures and no output filename. File-handler copying has separate
capabilities; it must not be inferred from a successful file-path copy.

To save selected XTC data, first convert the selection to
`molsysmt.Structures` and then give the writer a new path.

```python
source = msm.systems['rhodopsin']['md_1u19.xtc']
with tempfile.TemporaryDirectory() as directory:
    selected = msm.convert(source, to_form='molsysmt.Structures',
                           selection=[3, 1], structure_indices=[2, 0, 2])
    msm.convert(selected, to_form=Path(directory) / 'selected.xtc')
```

For TRR, extract the requested structures directly to a new trajectory.
This retains all stored fields in each selected record, including forces when
present, and preserves the requested order and repetitions.

```python
source = msm.systems['rhodopsin']['md_1u19.trr']
with tempfile.TemporaryDirectory() as directory:
    msm.extract(source, structure_indices=[2, 0, 2],
                output_filename=Path(directory) / 'selected.trr')
```

For atom subsets and the treatment of virial and pressure, see
{ref}`Tutorial_Form_file_trr`.

## Keeping a compiled GROMACS run input and its map

Start with a prepared H5MSM whose saved parameter set describes its populated
molecules. Supply the original `.mdp` settings and a fresh output filename.
Here the first saved parameter set and the first structure are selected.

```python
import json
from pathlib import Path

import molsysmt as msm

molsys = msm.convert("prepared.h5msm")
result = msm.third_party.gromacs.prepare_tpr(
    molsys, "run.tpr", "original.mdp", parameter_set_index=0,
)
particle_to_atom = result["atom_map"]["output_to_source_atom_indices"]
Path("run.atom-map.json").write_text(json.dumps(particle_to_atom.tolist()))
Path("run.occurrence-map.json").write_text(json.dumps({
    name: indices.tolist() for name, indices in result["occurrence_map"].items()
}))
Path("run.compiled.mdp").write_text(result["effective_mdp"])
```

The compiled MDP is an inspection record. Retain `original.mdp` for a later
compilation. Open the TPR and any trajectory in its particle order with
`msm.convert(["run.tpr", "trajectory.xtc"])`. See {ref}`Tutorial_Form_file_tpr`
for the supported parameter and structure profile.

Keep a portable copy of the compiled terms and constraint distances. Reopen
it and query the stored particle table before using it in a
later model preparation.

```python
imported = msm.third_party.gromacs.import_tpr_parameters("run.tpr")
msm.convert(imported["molecular_system"], to_form="run.h5msm")
reopened = msm.convert("run.h5msm")
particle_parameters = msm.get(reopened, particle_parameters=True)
```

The compiled TPR remains the input to the GROMACS calculation. With an active
GROMACS installation, use `engine="GROMACS"` in the energy and force queries
to check its initial geometry.

If a trajectory uses the native system's original atom order, pass the
preparation map when evaluating the compiled run input.

```python
checks = msm.third_party.gromacs.evaluate_tpr(
    "run.tpr",
    trajectory="source_order.trr",
    structure_indices=[2, 0, 2],
    atom_map=result["atom_map"],
)
```

Compare energies and forces in that same structure order. The report retains
the source boxes and times separately from the temporary engine observation
indices and times. See {ref}`Tutorial_Form_file_tpr`.

## Extracting stored coordinates safely

Supported file extraction adapters also keep whole-file copies independent.
The coordinate-dump `file:xyz` format uses a `n_structures n_atoms` header,
followed by three numerical coordinate columns in nm; it has no element column.
This small example checks both a complete copy and a selected output without
changing the source:

```python
import tempfile
from pathlib import Path
import numpy as np
import molsysmt as msm

with tempfile.TemporaryDirectory() as directory:
    source = Path(directory) / 'source.xyz'
    source.write_text('2 2\n0 0 0\n1 0 0\n0 2 0\n1 2 0\n')
    original = source.read_bytes()
    whole = msm.extract(str(source))
    selected = msm.extract(str(source), selection=[1], structure_indices=[1])
    assert Path(whole).resolve() != source.resolve()
    assert Path(whole).read_bytes() == original
    xyz = msm.get(selected, element='atom', coordinates=True)
    np.testing.assert_array_equal(
        msm.pyunitwizard.get_value(xyz, to_unit='nm'), [[[1., 2., 0.]]])
    assert source.read_bytes() == original
    assert msm.extract(str(source), copy_if_all=False) == str(source)
assert Path(whole).is_file() and Path(selected).is_file()
```

The automatic outputs follow the process-owned lifetime below. An explicit
destination remains caller-owned. For a MolSysMT XYZ or XYZNPY file,
`msm.extract` keeps both axes in request order. Use
`msm.Iterator(source, coordinates=True, chunk=10)` for a block at a time.
The ASCII reader records structure offsets. The binary reader maps the
coordinate array. Keep each input unchanged until traversal finishes.

Use H5MSM to keep the times and periodic boxes along with the coordinates.
For example, this two-particle trajectory has only a structural domain.

```python
source = msm.systems['two LJ particles']['traj_two_lj_particles.h5msm']
molsys = msm.convert(source, to_form='molsysmt.StructuresDict',
                     selection=[1], structure_indices=[19999, 0, 19999])
assert molsys['coordinates'].shape == (3, 1, 3)
assert molsys['time'].shape == (3,)
assert molsys['box'].shape == (3, 3, 3)
```

A dictionary can store a constant box with shape `(1, 3, 3)`. A query
returns a matrix for each selected structure. Editing particular boxes
expands the shared cell so the remaining structures keep their original box.

H5MSM and MDTraj HDF5 subsets require a distinct explicit destination.
Use native conversion for an in-memory subset. A complete selection can
reuse the original path with explicit no-copy permission. A subset written
onto a source alias is rejected before modifying the source.

To inspect the embedded atom names before copying an MDTraj HDF5 file,
read inventory rows independently of the trajectory. This example uses
the original atom positions in the requested order.

```python
rows = msm.Iterator(source, selection=[3, 1, 3], atom_index=True,
                    atom_name=True, chunk=2, output_type="dictionary")
first = next(rows)
assert first["atom_index"] == [3, 1]
```

For MDTraj HDF5, use
`msm.convert(source, to_form='file:h5', selection=[3, 1], structure_indices=[2, 0, 2], output_filename=destination)`.
The new file stores selected atoms in topology order and structures in the
requested order. An HDF5 reader opened on the original file retains its
position when you use `extract()` to write a subset.

For an MDTraj trajectory or topology with at least two entities,
compare the source entity labels and chain memberships before exporting
a subset. The first and last rows refer to the same entity.

```python
fields = dict(element="entity", selection=[1, 0, 1], entity_id=True, chain_id=True)
labels = msm.get(source, **fields, output_type="dictionary")
batches = list(msm.Iterator(source, **fields, chunk=2, output_type="dictionary"))
assert labels["chain_id"] == [row for batch in batches for row in batch["chain_id"]]
```

For an OpenMM Modeller called `pose` with at least three atoms, save the
current coordinates before editing two positions. The iterator captures
the pose when it opens.

```python
saved = msm.Iterator(pose, coordinates=True, structure_indices=[0, 0])
labels = msm.get(pose, element="atom", chain_id=True, entity_id=True)
xyz = msm.get(pose, element="atom", selection=[2, 0], coordinates=True)
shift = msm.pyunitwizard.quantity([[[0.01, 0.0, 0.0]]], "nm")
msm.set(pose, selection=[2, 0], coordinates=xyz + shift)
before = list(saved)
```

Both entries in `before` refer to the original positions. A new iterator
sees the displacement of 0.01 nm along x. To traverse labels separately,
use `msm.Iterator(pose, element="atom", atom_name=True, chunk=2)`.
To keep a bond-free source disconnected when materializing the pose,
use `msm.convert(pose, to_form="molsysmt.MolSys", get_missing_bonds=False)`.

For selected AMBER `.inpcrd` coordinates, use
`msm.convert(source, to_form='molsysmt.Structures', selection=[2, 0, 2])`.
The OpenMM `AmberInpcrdFile` route requires the complete source record.

To exchange a biological assembly without expanding the coordinates,
write a new CIF or BinaryCIF from a MolSys. Check
`msm.get(path, bioassembly=True)` after reopening. Match each operator
to its selected chain IDs, even when several chains share an author name.
Recorda reports the numbers of assemblies and operations written.

For the second data block of a local CIF or BinaryCIF file, with or without gzip, use
`msm.convert(source, to_form="molsysmt.Structures", cif_block_index=1,
selection='atom_name == "CA"', structure_indices=[0])`. The atom query and
the first structure position belong to that block. Capture Recorda to inspect
the effective block and reader used for the conversion.

For all blocks with atom-site observations, use `cif_block_index="all"`. The
result maps deposited block names to results in file order. Add
`cif_split_models=True` when models have different atom inventories or when
each model needs its own atom query. In this mode each block maps to a list
of objects of the requested form. With `return_report=True`, each result
has a report at the same block name and list position.

For example, to inspect deposited connectivity in the second block,
use `msm.convert(source, to_form="molsysmt.MolSys", cif_block_index=1,
cif_split_models=True, get_missing_bonds=False)`. The models keep their
own atom IDs. Query each model with `msm.get(model, element="bond",
bonded_atom_pairs=True, bond_evidence=True)`. Missing declarations do
not establish that two atoms are unbonded. Use `molsysmt.Topology` for
the stable inventory alone.

Use `output_filename` as the canonical destination in supported identity
converters. Converters retaining `output_name` accept it as a legacy alias;
providing both spellings raises `ArgumentConflictError` before writing. Alias
support does not add unavailable subset or format-writing capabilities.

(Cookbook_Recording_Molecular_Operations)=
## Recording a molecular operation

Use `return_recorda=True` on `msm.convert`, `msm.extract`,
`msm.topology.get_sequence_alignment`, `msm.build.make_bioassembly` or
`msm.build.add_missing_residues` to return the native result and a Recorda
operation record as a pair. With `return_report=True` as well, the ordinary
result retains its existing structure in the first element. The second
element describes the execution.

```{code-block} python
:caption: Requires the Recorda development source

import molsysmt as msm

report, operation = msm.topology.get_sequence_alignment(
    'ACDEFG', reference_molecular_system='ACDFG',
    return_report=True, return_recorda=True,
)
assert report['reference_indices'] == (0, 1, 2, None, 3, 4)
assert operation.status == 'succeeded'
```

Install the Recorda development source providing `recorda.call` in the same
Python environment. The checked revision is `90017534c0d4019111f143f5b25c0301a901bb5a`.
Ordinary calls join an active Recorda session when that API is available.
An explicit request outside a session writes a private journal at
`operation.journal_path`. Set `RECORDA_JOURNAL_DIR` to choose its location.
You own the lifetime of the journal.

Conversion records the adapter path and the index selections delivered to it.
On CIF and BinaryCIF imports, the `cif_connectivity` entry on the adapter leg
records whether inference ran and how many declared and inferred bonds were
present before output selection. When the reader uses the TPO template, the
entry also records its reference, the source IDs of added pairs, and any
discrepancies. The counts cover the source even when the lists are shortened.
For aligned models, `cif_model_chemistry` gives the state indices in original
numeric model order. For a native PDB read, `pdb_connectivity_read` gives the
effective inference engine and the declared and inferred counts before
selection. Inspect the native preparation history for individual PDB records.
Extraction records the resolved indices in the source space. The adapter
defines the order of the returned inventory. Alignment records the executed
engine and, in scientific report mode, the source indices for each column.
For an MDTraj HDF5 projection to `mdtraj.Trajectory`, `hdf5_trajectory`
records the retained atom axis, omitted fields and the origin of time.
The native `gro_read` entry records metadata and velocity coverage for the
first GRO entry before selection.
Long index lists may be recorded as a count and an omission. Capture policy
can exclude an operation or its inputs and outputs. The profiles are
`molecular_conversion`, `molecular_extraction`, `sequence_alignment` and
`molecular_preparation`.

Under `molecular_preparation`, the assembly operation records the selected
assembly and a bounded list of transforms and chain copies. Residue insertion
records the original chain positions, atom counts and coverage of measured
attributes. Conversions and extractions executed by either operation appear as
child entries. Use the native report for complete atom correspondence.
The journal keeps local file references when input capture is enabled.
Retain the source files and native results separately.

## Respecting each boundary

Without `output_filename`, MolSysMT securely reserves a unique same-suffix path
in a private directory under the platform temporary directory. These ordinary
path strings remain valid for the current Python process, independently of string
copies or garbage collection. Normal interpreter exit attempts to remove only
registered automatic copies. Abrupt termination or locked files can leave
leftovers; no unconditional cleanup guarantee is made. Choose a persistent
destination for a saved session or another process that must outlive the creator.

An explicit destination is caller-owned and never automatically deleted, even
if it is placed in the temporary workspace. Existing distinct destinations may
be overwritten. Directories and source aliases, including symlinks and hard
links, raise `ArgumentError`. A composite source without a destination receives
individual member copies; one explicit filename cannot address multiple inputs.
Failed automatic copies are retired; an explicit destination remains caller-owned
if a filesystem write fails. Automatic copies are private and writable even when
the source is read-only. Native conversion materializes data in RAM; a byte copy
instead consumes additional temporary disk space.
The selected temporary filesystem can itself be RAM-backed; choose its location
to suit the size of your data.

A byte copy keeps the H5MSM version, compression and stored domains. It does not
migrate legacy data. Use {func}`molsysmt.basic.convert` with a distinct H5MSM
destination for the current default schema; the explicitly versioned
{func}`molsysmt.h5msm.migrate_to_05` helper writes 0.5.
SDF and PDBQT copies retain their adapter-specific validation. File copying does
not certify chemical validity, and live file handlers have separate resource
contracts. Native conversion materializes the selected molecular data in RAM;
choose selections and a suitable memory budget before loading a large ensemble.

:::{seealso}
:class: dropdown

- {ref}`Copy <Tutorial_Copy>`
- {ref}`Native copying <user-foundations-resident-copying>`
- {ref}`Migrating H5MSM <cookbook-migrating-h5msm>`
:::

## Writing a coordinate exchange file

Choose a new path ending in `.cif`, `.bcif`, `.cif.gz` or `.bcif.gz`.
Start with a native system with unique atom IDs, assigned groups and chains,
a shared conventional cell or no box, and known covalent bond types.

```python
path, report = msm.convert(molsys, to_form="copy.bcif.gz", return_report=True)
print([issue.attribute for issue in report.issues])
copy = msm.convert(path, get_missing_bonds=False)
```

The reader uses the declared connections. Coordinates are stored in
angstroms and converted back to the configured length unit. Use
`strict=True` to reject reported losses before writing. Keep the original
for alternate conformers, state history and force-field parameters.
