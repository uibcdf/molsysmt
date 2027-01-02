(cookbook-delivering-coordinates)=
# Delivering declared coordinate values

*Assigning an existing coordinate quantity to selected structures.*

A pose can already be a length quantity with known atom correspondence. Pass it
directly to {func}`molsysmt.basic.set` on your mutable molecular system. Choose
the destination structure explicitly. MolSysMT checks axis compatibility; you
remain responsible for declaring that the atom positions refer to the same
atoms in the same order.

## Matching the destination inventory

If your coordinates come from {ref}`PDBFixer <Tutorial_Form_pdbfixer_PDBFixer>`,
`selection=[3, 1]` delivers rows for atoms 3 and 1 to `molsysmt.Structures`.
A `molsysmt.MolSys` built from that same selection stores atoms 1 and 3
in source order. The same source order applies to `mdtraj.Trajectory`. For
example, with `selection=[3, 1, 3]`, its `xyz[:, 0, :]` contains the
coordinates of source atom 1 in nanometers. Use the destination atom order
when assigning coordinates back to either system. Saving that subset as PDB
generates new atom serials. Reopen the file and match the retained atom labels
before using its coordinates with the original inventory.

For an independent array from native MolSys or Structures, use
`xyz, report = msm.convert(molsys, to_form="XYZ", selection=[3, 1, 3], structure_indices=[0], return_report=True)`.
The two copies of atom 3 are separately editable. Keep the source indices
beside the array. Inspect `report.issues` for alternate sites and metadata
that the array cannot encode. A source with only times cannot supply XYZ.

(cookbook-box-scale)=
## Checking the scale of a periodic box

Check one edge and the volume independently before combining data
from different sources. Keep the units attached until the conversion.

```python
import numpy as np
import molsysmt as msm

puw = msm.pyunitwizard
box = puw.quantity(np.diag([2.0, 3.0, 4.0]), "angstrom")
edges = msm.pbc.get_lengths_from_box(box)
volume = msm.pbc.get_volume_from_box(box)
np.testing.assert_allclose(puw.get_value(edges, to_unit="nm"), [[0.2, 0.3, 0.4]])
np.testing.assert_allclose(puw.get_value(volume, to_unit="nm**3"), [0.024])
```

Passing the same three numbers as bare lengths in nanometers gives
a volume a thousand times larger. If you used the optional `quantities`
backend, review the {ref}`version and scale checks <user-foundations-governance-quantities-and-units>`.

## Editing a small structures document

With PyYAML installed, assign one measured displacement factor, write three
observations in a different order and check both chunks after reopening.
The other atom has no observation. Its value should remain missing.

```python
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
import molsysmt as msm

puw = msm.pyunitwizard
molsys = {"coordinates": puw.quantity(np.zeros((3, 2, 3)), "nm")}
msm.set(molsys, selection=[1], structure_indices=[2],
        b_factor=puw.quantity([[25.0]], "angstrom**2"))

with TemporaryDirectory() as directory:
    path = Path(directory) / "observations.structures.yaml"
    msm.convert(molsys, to_form="file:structures_yaml", output_filename=path,
                structure_indices=[2, 0, 2], strict=True)
    blocks = list(msm.Iterator(path, chunk=2, b_factor=True))
    first, last = (puw.get_value(block, to_unit="nm**2") for block in blocks)
    np.testing.assert_allclose(first, [[np.nan, 0.25], [np.nan, np.nan]])
    np.testing.assert_allclose(last, [[np.nan, 0.25]])
```

The cursor reads the whole YAML file on opening. The chunk size limits
the number of observations in each result. For large trajectories use
a file format that supports streaming.

## Reading a few MDAnalysis structures

For an open {ref}`Universe <Tutorial_Form_MDAnalysis_Universe>`, request
`msm.Iterator(universe, structure_indices=[2, 0, 2], chunk=2, coordinates=True, structure_id=True)`.
The first result pairs the coordinates with IDs 2 and 0. The final result
contains ID 2 again. Keep the reader open until you finish and release
each block when you have processed it.

When converting the same selection, request `return_report=True` to see
incomplete series and fields the destination cannot store. Native
Structures can keep the original positions as structure IDs and retain an
irregular time array. An independent MDAnalysis inventory requires unique
parent atoms. Use `msm.get(..., coordinates=True)` to gather repeated atoms.

For an AtomGroup with explicit chain IDs, compare
`msm.get(group, element="atom", chain_id=True, chain_name=True)`
with the provider's `group.chainIDs` and `group.segids`. The native
chain name carries the segment label. Conversion to MDTraj retains
each parent atom once and stores the segment label on its group.
Check `return_report=True` for omitted insertion codes.

(cookbook-parsed-top)=
## Comparing two parsed GROMACS topologies

This example requires ParmEd and OpenMM. Two copies of the same
two-atom molecule have the same atom names. Use the molecule index
to select the second copy. Query positions can repeat.

```python
from pathlib import Path
from tempfile import TemporaryDirectory

from openmm.app import GromacsTopFile
from parmed.gromacs import GromacsTopologyFile

import molsysmt as msm

with TemporaryDirectory() as folder:
    path = Path(folder) / "copies.top"
    path.write_text("""[ defaults ]
1 2 yes 0.5 0.8333333333
[ atomtypes ]
C1 6 12.011 0.0 A 0.34 0.42
O1 8 15.999 0.0 A 0.30 0.88
[ moleculetype ]
LIG 3
[ atoms ]
1 C1 1 LIG C1 1  0.25 12.011
2 O1 1 LIG O1 1 -0.25 15.999
[ bonds ]
1 2 1 0.145 135000
[ system ]
Two copies
[ molecules ]
LIG 2
""")
    parsed = GromacsTopologyFile(str(path))
    reader = GromacsTopFile(str(path))

for source in (parsed, reader):
    assert msm.get(source, n_atoms=True, n_molecules=True) == [4, 2]
    names = msm.get(source, element="atom", selection=[3, 2, 3], atom_name=True)
    assert names == ["O1", "C1", "O1"]
    molsys, report = msm.convert(source, selection="molecule_index == 1", return_report=True)
    assert msm.get(molsys, n_atoms=True, n_bonds=True) == [2, 1]
    assert report.outcome == "lossy"

charges = msm.get(parsed, element="atom", selection=[3, 2], partial_charge=True)
assert list(charges) == [-0.25, 0.25]
assert "force_field_parameters" in {issue.attribute for issue in report.issues}
plain, loss = msm.convert(parsed, to_form="parmed.Structure", return_report=True)
assert "molecule_templates" in {issue.attribute for issue in loss.issues}
rebuilt = msm.convert(plain, to_form="parmed.GromacsTopologyFile")
assert rebuilt.atoms[0] is not plain.atoms[0]
```

These parsed forms are read-only through MolSysMT. Keep the original
TOP and includes for parameterization. A complete reader copy retains
its templates. A native projection can lose the force-field terms.
Inspect the {ref}`ParmEd <Tutorial_Form_parmed_GromacsTopologyFile>` and
{ref}`OpenMM <Tutorial_Form_openmm_GromacsTopFile>` fields before relying
on a charge, graph annotation or cell. To verify that cell edges are
equal, compare `box_lengths`. The `box_shape` label uses angles alone.

(cookbook-top-inventory)=
## Checking a GROMACS inventory

A molecule can occur many times in a TOP. Its local atom numbers repeat.
Compare the expanded counts to the independently compiled TPR, then use
positions to identify copies. This example uses the optional ParmEd
preprocessor with `FLEXIBLE` defined.

```python
import molsysmt as msm

demo = msm.systems["187L GROMACS"]
molsys, report = msm.convert(demo["187l.top"], return_report=True)
compiled = msm.convert(demo["187l.tpr"])
counts = dict(n_atoms=True, n_groups=True, n_molecules=True, n_bonds=True)
assert msm.get(molsys, **counts) == msm.get(compiled, **counts)
assert msm.get(molsys, **counts) == [38280, 12046, 11883, 26419]
assert "force_field_parameters" in {issue.attribute for issue in report.issues}
```

Keep the source files to reproduce the parameters. These counts check the
inventory and the explicit graph. They cannot establish agreement of energies
or completeness of chemical assignments.

For a matching {ref}`GRO entry <Tutorial_Form_file_gro>`, compare
`msm.get(molsys, element="group", group_name=True, molecule_index=True)`
on the two systems after checking atom order and group boundaries.
Adjacent POPC groups receive distinct molecule indices even with
`get_missing_bonds=False`. Use the TOP as the source of explicit assignments.
The same molecule count can hide different group assignments or bonds.

(cookbook-mdcrd-layout)=
## Reading an AMBER trajectory in blocks

When the deposited files include a PRMTOP, keep that file alongside the
trajectory. Check `msm.get([prmtop, dcd], n_molecules=True)` and inspect
`msm.Iterator(prmtop, element="atom", molecule_index=True, chunk=256)`
before selecting a receptor. A ligand can share a chain with a protein.
The PRMTOP molecule table can distinguish them even when the ligand
name is unfamiliar. Passing only the OpenMM topology drops that table.

Choose the atom count from the matching topology. In this small example,
one particle has two positions and the simulation has no box. Interpreting
the second line of numbers as three box lengths would give a different
answer with exactly the same bytes.

```python
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
import molsysmt as msm

with TemporaryDirectory() as directory:
    path = Path(directory) / "example.mdcrd"
    path.write_text("example\n   0.100   0.200   0.300\n   1.000   2.000   3.000\n")
    reader = msm.convert(
        path, to_form="molsysmt.MDCRDFileHandler", n_atoms=1, box_shape="none"
    )
    assert msm.get(reader, n_structures=True) == 2
    blocks = msm.Iterator(reader, structure_indices=[1, 0], chunk=1, coordinates=True)
    xyz = msm.pyunitwizard.get_value(next(blocks), to_unit="nm")
    np.testing.assert_allclose(xyz[0, 0], [0.1, 0.2, 0.3])
    molsys, report = msm.convert(reader, structure_indices=[1], return_report=True)
    assert {issue.attribute for issue in report.issues} == {"title"}
    assert reader.title == b"example"

assert msm.get(molsys, n_structures=True) == 1
```

Read the source while it exists. Use the resident result afterwards.
For periodic input choose `box_shape="orthorhombic"` only if every record
includes three lengths and the simulation used right angles. This reader
does not reconstruct triclinic cells or synthesize times.

(cookbook-charmm-psf-crd)=
## Combining a CHARMM PSF and CRD

Use the bundled POPC files with OpenMM installed. The PSF supplies
atom identity, bonds, partial charges, force-field types and any box
set on the reader. The CRD supplies coordinates. You can mix paths
and reader objects or reverse their order.

```python
import numpy as np
import molsysmt as msm

paths = msm.systems["POPC"]
pair = [paths["popc.psf"], paths["popc.crd"]]
molsys, report = msm.convert(pair, to_form="molsysmt.MolSys", return_report=True)
reversed_input = msm.convert(pair[::-1], to_form="molsysmt.MolSys")
assert msm.get(molsys, n_atoms=True, n_bonds=True) == [134, 133]
assert msm.get(molsys, bonded_atom_pairs=True) == msm.get(
    reversed_input, bonded_atom_pairs=True
)
np.testing.assert_array_equal(
    msm.get(molsys, coordinates=True).magnitude,
    msm.get(reversed_input, coordinates=True).magnitude,
)
assert "particle_mass" in {issue.attribute for issue in report.issues}

card = msm.convert(paths["popc.crd"], to_form="openmm.CharmmCrdFile")
members = msm.Iterator(card, element="group", selection=[0, 0], atom_index=True)
assert list(members) == [[list(range(134))], [list(range(134))]]
only_card, omissions = msm.convert(card, return_report=True)
assert msm.get(only_card, n_atoms=True, n_structures=True) == [134, 1]
np.testing.assert_array_equal(
    msm.get(only_card, coordinates=True).magnitude,
    msm.get(molsys, coordinates=True).magnitude,
)
blocks = msm.Iterator(card, structure_indices=[0, 0, 0], chunk=2)
assert [msm.get(block, n_structures=True) for block in blocks] == [2, 1]
```

With the CRD alone, the native model carries labels and coordinates.
Keep the parsed card for the title and atom weights listed in
`omissions.issues`. You can also use the file path directly for
inventory and coordinate iteration. Both sources are read-only.

Keep the PSF for custom masses. The reader checks atom counts, atom
and group names, group boundaries and increasing CRD serials before
applying selections. The two POPC sources use different segment labels.
Matching these checks cannot detect a swap of coordinate values alone
when all the labels and row positions stay unchanged.

(cookbook-graph-labels)=
## Editing labels on a NetworkX graph

Here the first two keys are 40 and 7. Select by their positions in
node order. The atom ID is an independent label.

```python
import networkx as nx
import molsysmt as msm

molsys = nx.path_graph([40, 7, 12])
msm.set(molsys, atom_id=["040", "007", "012"], atom_name=["N", "CA", "C"])
msm.set(molsys, selection=[1], atom_id=["alpha"])
assert list(molsys.nodes) == [40, 7, 12]
assert msm.get(molsys, bonded_atom_pairs=True) == [[0, 1], [1, 2]]
labels = list(msm.Iterator(molsys, selection=[2, 1, 2], atom_id=True, chunk=2))
assert labels == [["012", "alpha"], ["012"]]
edges = msm.Iterator(
    molsys, element="bond", selection=[1, 0, 1], bonded_atom_pairs=True, chunk=2
)
assert list(edges) == [[[1, 2], [0, 1]], [[1, 2]]]
```

Bond positions follow edge order. Each pair gives the positions of its
two endpoints in node order. To export a molecular
subset, apply the selection to its native source first. A graph copy
preserves the original keys and shallow copies the attribute dictionaries.

(cookbook-rdkit-conformers)=
## Updating an RDKit conformer

Use a third conformer with the same ID as the first. Only structure
position 2 should change. The synthetic coordinates illustrate indexing
and units. They have no intended physical interpretation.

```python
import numpy as np
from rdkit import Chem
import molsysmt as msm

molsys = Chem.MolFromSmiles("CO")
for label in [31, 8, 31]:
    pose = Chem.Conformer(molsys.GetNumAtoms())
    pose.SetId(label)
    molsys.AddConformer(pose, assignId=False)

puw = msm.pyunitwizard
msm.set(molsys, selection=[1], structure_indices=[2],
        coordinates=puw.quantity([[[0.14, 0.0, 0.0]]], "nm"))
blocks = list(msm.Iterator(molsys, structure_indices=[2, 0, 1], chunk=2,
                           structure_id=True, coordinates=True,
                           output_type="dictionary"))
assert blocks[0]["structure_id"] == ["31", "31"]
xyz = puw.get_value(blocks[0]["coordinates"], to_unit="angstrom")
np.testing.assert_allclose(xyz[:, 1, 0], [1.4, 0.0])
assert blocks[1]["coordinates"].shape == (1, 2, 3)
```

Choose distinct destinations for writes. Read positions can repeat.
Use `output_form="rdkit.Mol"` without field flags for independent graph
copies carrying the selected conformers. A molecule without conformers
still supports inventory queries.

(cookbook-resident-mdtraj)=
## Editing and iterating a resident MDTraj trajectory

Use the first three structures of the bundled pentalanine trajectory.
Set a time on the third structure. Visit that structure twice, once
in a full block and once in the final partial block.

```python
import molsysmt as msm

path = msm.systems["pentalanine"]["traj_pentalanine.h5"]
traj = msm.convert(path, to_form="mdtraj.Trajectory", structure_indices=[0, 1, 2])
msm.set(traj, structure_indices=[2], time="1250 fs")
scope = dict(selection=[3, 1, 3], structure_indices=[2, 0, 2], chunk=2)
first, last = msm.Iterator(traj, **scope, coordinates=True, time=True,
                           structure_index=True, output_type="dictionary")
assert first["structure_index"] == [2, 0]
assert last["structure_index"] == [2]
assert first["coordinates"].shape == (2, 3, 3)
assert last["coordinates"].shape == (1, 3, 3)
assert msm.pyunitwizard.get_value(last["time"], to_unit="ps")[0] == 1.25

a, b = msm.Iterator(traj, **scope, output_form="mdtraj.Trajectory")
assert a.xyz.shape == (2, 2, 3) and b.xyz.shape == (1, 2, 3)
assert (a.xyz[0] == traj.xyz[2, [1, 3]]).all()
msm.set(b, time="0 ps")
assert a.time[0] == traj.time[2] == 1.25

pose, report = msm.convert(traj, to_form="openmm.Modeller",
                           selection=[3, 1, 3], structure_indices=[2, 0, 2],
                           return_report=True)
assert {"time", "coordinates"} <= {issue.attribute for issue in report.issues}
assert (msm.pyunitwizard.get_value(msm.get(pose, coordinates=True), to_unit="nm")[0]
        == traj.xyz[2, [1, 3]]).all()

pairs = list(msm.Iterator(traj.topology, element="bond", selection=[1, 0, 1],
                          bonded_atom_pairs=True, chunk=2))
expected = msm.get(traj, element="bond", selection=[1, 0], bonded_atom_pairs=True)
assert pairs == [expected, [expected[0]]]
```

The OpenMM example requires OpenMM in the same environment. The report
identifies the omitted times and the two additional coordinate occurrences.
The pose uses the first requested structure and its cell when present.
Coordinate blocks retain all three requested columns. Each trajectory
has two distinct atoms in source order. For writes, specify each
destination once. A coordinate assignment uses every combination of
selected structures and atoms. A cell assignment must survive conversion
to MDTraj lengths and angles with its orientation intact. Use lower-triangular
vectors with positive diagonal entries. Create or clear the box on the
complete structure axis. With several edits to one trajectory, an invalid
cell also prevents the time or serial edits in the same call.

The bond iterator returns one pair per selected occurrence, including the
repeated bond. To read the atoms of each connected component, use
`element="component", atom_index=True` on the trajectory or its topology.

## Reading two structures from MDTraj HDF5

A numeric query can combine atom labels with the position, time and
box of each requested structure. This example repeats the last structure
and the fourth atom in the bundled pentalanine trajectory.

```python
import molsysmt as msm

path = msm.systems["pentalanine"]["traj_pentalanine.h5"]
rows = msm.get(
    path, selection=[3, 0, 3], structure_indices=[4999, 0, 4999],
    atom_name=True, coordinates=True, time=True, box=True,
    output_type="dictionary",
)
assert rows["atom_name"] == ["H3", "H1", "H3"]
assert rows["coordinates"].shape == (3, 3, 3)
assert not msm.has_attribute(path, "velocities")
```

The path opens once for the joint query. A caller-owned
{ref}`MDTraj HDF5 reader <Tutorial_Form_mdtraj_HDF5TrajectoryFile>`
keeps its cursor. When the file has no topology, you can still query
the coordinates, atom indices, atom count and stored time series.

## Combining a reference with a trajectory

Given a one-pose native `reference` and a longer `series` on the same atom axis,
`msm.convert([reference, series], selection=[2, 0], structure_indices=[2, 0, 2])`
places atoms 0 and 2 in inventory order. The structure order stays 2, 0, 2.
Check both axes before using the coordinates with a second topology.

For a native system with multiple chemical states, use
`trajectory, report = msm.convert(system, to_form="mdtraj.Trajectory", chemical_state="structure", return_report=True)`
only when the selected structures share one known state. Inspect
`report.chemical_state_index`. If the trajectory has no state assignments,
choose an explicit index only with independent evidence. The default selects
the reference state. OpenMM Modeller uses the same chemistry rule and retains
only the first selected pose.

## Saving an OpenMM trajectory

Attach the {ref}`H5MSM reporter <Tutorial_OpenMM_H5MSMReporter>` to your
OpenMM Simulation. Starting from step zero, `reportInterval=10, steps=20`
includes steps 0, 10 and 20 by default. Use `temperature=True` for the
instantaneous temperature of the whole system, including when saving a
selection. Use a fresh path and remove and close the reporter in a
`finally` block. You can inspect the actual step IDs with
`msm.h5msm.read(path).structures.structure_id` and the saved temperatures
with `msm.get(path, temperature=True)`. For large trajectories choose
`structure_indices` in `msm.get` to read a subset. H5MSM 1.0 stores the
reported box at every sample. Keep the simulation model separately.

## Checking a MOL2 fragment in OpenMM

Use the bundled caffeine file to check atom correspondence before handing a
ligand pose to OpenMM. This example requires ParmEd and OpenMM. The selection
repeats atom index 6 and starts at 11. The resulting inventory contains each
selected atom once, in file order.

```python
import molsysmt as msm

source = msm.systems["caffeine"]["caffeine.mol2"]
modeller, report = msm.convert(
    source, to_form="openmm.Modeller", selection=[11, 6, 8, 9, 6], return_report=True
)
print([atom.id for atom in modeller.topology.atoms()])
omitted = {issue.attribute for issue in report.issues}
print(sorted(omitted))
```

The four positions correspond to source IDs `7`, `9`, `10` and `12`.
OpenMM retains three amide bonds between them. Keep the original
{ref}`MOL2 file <Tutorial_Form_file_mol2>` or a native `molsysmt.MolSys`
when you need the Tripos labels, partial charges or bond IDs. This small
fragment illustrates correspondence and would need chemical preparation
before parameterization.

If the source is a {ref}`GROMACS topology <Tutorial_Form_file_top>`, load
it as `parmed.GromacsTopologyFile` to preserve the complete parameter
inventory. Convert the parsed object directly to `parmed.Structure` for a
selected ParmEd structure. Before using MolSys as an intermediate, inspect
{func}`molsysmt.basic.get_conversion_report` on the parsed object. A native
structural projection can retain partial charges while omitting explicit
pair adjustments.

For a {ref}`ParmEd structure <Tutorial_Form_parmed_Structure>`, use
`return_report=True` with the same selection. The OpenMM topology carries
known formal charges. Look for `partial_charge` among the reported omissions
when the selected atoms have assigned mechanical charges. A `bond_type`
issue can also indicate an omitted dative bond. Check its endpoints in the
source before using the exported graph.

(Cookbook_Charge_Order)=
## Keeping chemical and mechanical charges together

These illustrative values show how to attach a charge model to a shared
atom inventory and recover both quantities from one file.

```python
from pathlib import Path
from tempfile import TemporaryDirectory

import molsysmt as msm
from molsysmt.native import MolSys

source = MolSys(n_atoms=3)
msm.set(source, formal_charge=[0, 1, -1])
parameters = {"partial_charge": [0.25, 0.5, -0.75]}
with TemporaryDirectory() as directory:
    path = Path(directory) / "prepared.h5msm"
    msm.convert([source, parameters], to_form=path)
    saved = msm.h5msm.read(path)
    assert list(msm.get(saved, formal_charge=True)) == [0, 1, -1]
    assert list(msm.get(saved, partial_charge=True)) == [0.25, 0.5, -0.75]
```

The two sums happen to agree for this whole example. That check alone
cannot establish which atom received which charge. Preserve the atom map
and the charge assignment report when available.

To put the third atom first, permute the combined system. Here each
formal charge and partial charge stays with its atom. A selection of
two atoms would still require a companion describing all three atoms.

```python
msm.set(source, atom_id=["A", "B", "C"])
combined = msm.convert([source, parameters], to_form="molsysmt.MolSys")
combined.save_mechanical_parameters()
moved = msm.permute_atoms(combined, atom_indices=[2, 0, 1])
assert list(msm.get(moved, element="atom", atom_id=True)) == ["C", "A", "B"]
assert list(msm.get(moved, formal_charge=True)) == [-1, 0, 1]
snapshot, check = moved.get_mechanical_parameters(0, return_report=True)
assert check["status"] == "matched"
assert list(snapshot.partial_charge) == [-0.75, 0.25, 0.5]
```

If you supply the original dictionary alongside the permuted inventory,
its values still follow their original positions. The dictionary has no
map that could identify the intended correspondence. A saved set with a
binding can detect a different inventory when you retrieve it.

When importing a charge vector, check the individual magnitudes in elementary
charge. These two opposite charges would still sum to zero if a reader lost
the conversion factor.
Check for missing or masked entries before import. If only some values
are known, use `msm.set` with the corresponding atom indices. Preserve the
unknowns until a complete model is available.

```python
import numpy as np
import molsysmt as msm
from molsysmt.native import MolecularMechanics

charges = msm.pyunitwizard.quantity([1.602176634e-19, -1.602176634e-19], "coulomb")
model = MolecularMechanics(partial_charge=charges)
values = np.asarray(msm.get(model, partial_charge=True), dtype=float)
np.testing.assert_allclose(values, [1., -1.], rtol=1e-14, atol=0.)
```

## Checking particle order after changing atom order

In this small example the extra particle carries a charge of −0.8 elementary
charge. Summing just the two atom-associated charges would miss it. We
check the map and the stored charge vector after a permutation and a file
round trip. The example supplies no site construction rule.

```python
from pathlib import Path
from tempfile import TemporaryDirectory
import numpy as np
import molsysmt as msm
from molsysmt.native import MolSys

source = MolSys(n_atoms=2)
q = msm.pyunitwizard.quantity
msm.set(source, particle_parameters={
    "atom_to_particle": [2, 0],
    "mass": q([1., 0., 16.], "Da"),
    "charge": q([0.4, -0.8, 0.4], "elementary_charge"),
    "sigma": q([0., 0., 0.3], "nm"),
    "epsilon": q([0., 0., 0.5], "kJ/mol"),
    "combining_rule": "geometric",
    "exceptions": {
        "particle_pairs": [[2, 0]],
        "charge_product": q([0.08], "elementary_charge**2"),
        "sigma": q([0.2], "nm"),
        "epsilon": q([0.], "kJ/mol"),
    },
})
index = source.save_mechanical_parameters()
report = msm.get_conversion_report(source, selection=[0])
assert report.is_lossy
assert {issue.attribute for issue in report.issues} == {"particle_parameters", "parameter_sets"}
permuted = msm.permute_atoms(source, [1, 0])
with TemporaryDirectory() as directory:
    path = Path(directory) / "permuted.h5msm"
    msm.convert(permuted, to_form=path)
    saved = msm.h5msm.read(path).get_mechanical_parameters(index)
table = msm.get(saved, particle_parameters=True)
assert table["atom_to_particle"].tolist() == [0, 2]
assert table["particle_to_atom"].tolist() == [0, -1, 1]
charges = msm.pyunitwizard.get_value(table["charge"], to_unit="elementary_charge")
np.testing.assert_array_equal(charges, [0.4, -0.8, 0.4])
assert charges.sum() == 0.0
check = msm.molecular_mechanics.check_particle_charge
assert check(saved, charge_convention="formal")["reason"] == "missing_reference"
audit = check(saved, charge_convention="formal", expected_total_charge=0)
assert audit["status"] == "consistent" and audit["n_extra_particles"] == 1
inspect_pairs = msm.molecular_mechanics.get_non_bonded_pair_parameters
pair = inspect_pairs(saved, atom_pairs=[[1, 0]])["pairs"][0]
assert pair["particle_indices"] == [2, 0]
assert pair["classification"] == "modified"
assert pair["charge_product_e2"] == 0.08
```

Here we declared a neutral reference for the standalone snapshot. For
a saved set on a parent with assigned formal charges, follow
{ref}`Tutorial_Check_particle_charge` to check its binding and its total.
Selecting just atom 0 would discard both the working particle table and
the saved set. Use `strict=True` on conversion to refuse that loss. The
complete permutation moves original atom 0 to position 1. The exception still refers to
particles 2 and 0. Using the ordinary charge product here would give 0.16
instead of the stored 0.08 in squared elementary charges.

## Keeping an ordered torsion

This example preserves two Fourier terms on one quartet and a differently
ordered improper on the same particles. The sequence of rows matters when
comparing two parameterizations. Keep the particle order when changing
the atom order.

```python
from pathlib import Path
from tempfile import TemporaryDirectory
import molsysmt as msm
from molsysmt.native import MolSys

q = msm.pyunitwizard.quantity
source = MolSys(n_atoms=4)
msm.set(source, particle_parameters={
    "atom_to_particle": [2, 0, 3, 1],
    "mass": q([12.] * 4, "Da"),
    "charge": q([0.] * 4, "elementary_charge"),
    "sigma": q([0.3] * 4, "nm"),
    "epsilon": q([0.4] * 4, "kJ/mol"),
    "periodic_torsions": {
        "particle_indices": [[2, 0, 3, 1], [2, 0, 3, 1], [3, 2, 0, 1]],
        "kind": ["proper", "proper", "improper"],
        "periodicity": [1, 3, 2],
        "phase": q([20., -50., 30.], "degree"),
        "amplitude": q([2.3, -0.8, 7.], "kJ/mol"),
        "pbc": False,
    },
})
index = source.save_mechanical_parameters()
permuted = msm.permute_atoms(source, [3, 2, 1, 0])
with TemporaryDirectory() as directory:
    path = Path(directory) / "torsions.h5msm"
    msm.convert(permuted, to_form=path)
    saved = msm.h5msm.read(path).get_mechanical_parameters(index)
typed = msm.convert(saved, to_form="molsysmt.MolecularMechanicsDict",
                    format_version="1.0", strict=True)
table = msm.get(typed, particle_parameters=True)
assert table["atom_to_particle"].tolist() == [1, 3, 0, 2]
terms = table["periodic_torsions"]
assert terms["particle_indices"].tolist() == [[2, 0, 3, 1], [2, 0, 3, 1], [3, 2, 0, 1]]
assert terms["kind"].tolist() == ["proper", "proper", "improper"]
assert terms["periodicity"].tolist() == [1, 3, 2]
```

Use `unknown` when the source does not identify a torsion's role. A
compiled OpenMM `PeriodicTorsionForce` alone lacks that distinction.
When a parameter source uses $k(x-x_0)^2$ for a harmonic term, double its
coefficient before using the [native convention](../foundations/native_world/classes/molsysmt_MolecularMechanics.md#bonded-terms).

## Checking a saved model after a chemical edit

Two formal-charge assignments can have the same total charge and
different positions. This example exchanges the positions and checks
why the stored values are withheld. It requires Recorda.

```python
import molsysmt as msm
from molsysmt.native import MolSys

source = MolSys(n_atoms=3)
msm.set(source, formal_charge=[0, 1, -1], partial_charge=[0.0, 0.25, -0.25])
index = source.save_mechanical_parameters()
payload = msm.convert(source.molecular_mechanics,
                      to_form="molsysmt.MolecularMechanicsDict",
                      format_version="1.0", strict=True)
source.molecular_mechanics = msm.convert(payload, to_form="molsysmt.MolecularMechanics")
msm.set(source, formal_charge=[0, -1, 1])
(parameters, report), operation = source.get_mechanical_parameters(
    index, return_report=True, return_recorda=True
)
assert parameters is None
assert report["reason"] == "changed_formal_charge"
assert report["source_formal_charge"] == (0, 1, -1)
evidence = operation.operations[0]["outputs"]["mechanical_parameter_set"]
assert evidence["status"] == "stale"
assert evidence["binding_sha256"] == report["binding_sha256"]
```

Working values remain available for inspection. Recalculate or replace
the affected assignments before saving a new set.

## Preparing OpenMM templates

Before sending coordinates to a new OpenMM model, check which templates
the stored settings select. This example requires OpenMM and Recorda.

```python
import molsysmt as msm
from molsysmt.native import MolecularMechanics

settings = MolecularMechanics()
settings.set_parameters(forcefield="AMBER14", water_model="TIP3P")
parameters = msm.convert(settings, to_form="molsysmt.MolecularMechanicsDict")
assert parameters["water_model"] == "TIP3P"
files = settings.get_openmm_forcefield_names()
field, operation = settings.to_openmm_ForceField(return_recorda=True)
evidence = operation.operations[0]["outputs"]["forcefield_resources"]
assert evidence["resources"] == files
```

The record confirms template loading. For a
{ref}`mapped parameterization <Tutorial_Verify_parameterized_system>`
keep the exact System, atom correspondence and report with the coordinates.

(Cookbook_OpenFF_particle_transfer)=
## Mapping an OpenFF potential

Two methyl hydrogens can exchange places without changing the bond graph.
Give them different test charges to make that swap measurable. These
synthetic values illustrate indexing only. Use OpenFF Toolkit, Interchange,
the unconstrained 2.3.0 force field and Recorda for this example.

```python
import numpy as np
import molsysmt as msm
from openff.toolkit import ForceField, Molecule
from openff.units import unit

molecule = Molecule.from_mapped_smiles("[H:2][O:5][C:3]([H:6])([H:1])[H:4]")
charges = np.array([0.06, 0.40, 0.05, 0.05, -0.63, 0.07])
molecule.partial_charges = charges * unit.elementary_charge
ff = ForceField("openff_unconstrained-2.3.0.offxml")
model = ff.create_interchange(molecule.to_topology(), charge_from_molecules=[molecule])
order = [4, 3, 0, 1, 5, 2]
molsys = msm.permute_atoms(msm.convert(molecule), order)

(table, report), view = msm.third_party.openff.get_particle_parameters(
    molsys, model, atom_to_particle=order, return_report=True, return_recorda=True
)
assert table["particle_to_atom"].tolist() == [2, 3, 5, 1, 0, 4]
assert report["working_partial_charges"]["n_compared"] == 6
assert report["working_partial_charges"]["n_different"] == 0
assert molsys.molecular_mechanics.n_particles is None
operation = next(op for op in view.operations if op["id"] == view.operation_id)
assert operation["outputs"]["particle_transfer"] == report
```

Now swap just the entries for two methyl hydrogens in the map. Both
permutations preserve the chemistry. Inspect the discrepancy before
deciding which table to keep.

```python
swapped = order.copy()
swapped[1], swapped[2] = swapped[2], swapped[1]
_, alternative = msm.third_party.openff.get_particle_parameters(
    molsys, model, atom_to_particle=swapped, return_report=True
)
assert alternative["working_partial_charges"]["n_different"] == 2
assert alternative["atom_map_sha256"] != report["atom_map_sha256"]
```

Here you know the original permutation. To keep that first result
on the same inventory and reference state, explicitly run

```python
msm.set(molsys, particle_parameters=table)
index = molsys.save_mechanical_parameters()
```

See the {ref}`Interchange profile <Tutorial_OpenFF_particle_transfer>`
for the supported potential and the limits of chemical verification.

(Cookbook_OpenFF_constraints)=
## Checking the energy of rigid water

Why can two exports of the same rigid water give different energies?
Use OpenFF Toolkit and Interchange with `openff-2.3.0.offxml` to inspect
the assigned terms. Keep the molecule in its original atom order.

```python
import numpy as np
import molsysmt as msm
from openff.toolkit import ForceField, Molecule
from openff.units import unit

water = Molecule.from_smiles("O")
assert [atom.symbol for atom in water.atoms] == ["O", "H", "H"]
water.partial_charges = np.array([-0.834, 0.417, 0.417]) * unit.elementary_charge
ff = ForceField("openff-2.3.0.offxml")
model = ff.create_interchange(water.to_topology(), charge_from_molecules=[water])
molsys = msm.convert(water)
table, report = msm.third_party.openff.get_particle_parameters(
    molsys, model, atom_to_particle=[0, 1, 2], return_report=True
)
assert report["n_bonds_checked"] == 2
assert report["n_distance_constraints"] == 3
assert report["n_constrained_harmonic_bonds"] == 2
assert report["n_constrained_harmonic_angles"] == 1
```

The H–H constraint fixes the H–O–H angle. Calculate it from the target
distances in nm, then compare it with the equilibrium angle in radians.
Both O–H targets are equal in this model.

```python
value = msm.pyunitwizard.get_value
constraints = table["distance_constraints"]
targets = dict(zip(
    map(tuple, constraints["particle_indices"]),
    value(constraints["distance"], to_unit="nm"), strict=True,
))
oh = targets[0, 1]
assert oh == targets[0, 2]
theta = 2 * np.arcsin(targets[1, 2] / (2 * oh))
bonds = table["harmonic_bonds"]
angles = table["harmonic_angles"]
r0 = value(bonds["length"], to_unit="nm")
theta0 = value(angles["angle"], to_unit="radian")
assert np.isclose(np.rad2deg(theta), 104.52)
assert np.isclose(np.rad2deg(theta0[0]), 108.6776125931)
```

Use the harmonic convention $U = k(x-x_0)^2/2$ for each of the three
terms. The result is in kJ/mol.

```python
kr = value(bonds["force_constant"], to_unit="kJ/mol/nm**2")
kt = value(angles["force_constant"], to_unit="kJ/mol/radian**2")
stretch = 0.5 * np.sum(kr * (oh - r0)**2)
bend = 0.5 * np.sum(kt * (theta - theta0)**2)
assert np.isclose(stretch + bend, 3.2258269938)
```

The two stretches contribute about 0.931 kJ/mol and the bend contributes
2.295 kJ/mol. Omitting these terms subtracts a constant for this molecule
while all three distances stay fixed. Away from the targets the difference
can vary with the coordinates. See the
{ref}`Interchange reader <Tutorial_OpenFF_particle_transfer>` for the export
option that retains all assigned terms.

(Cookbook_OpenFF_water_sites)=
## Finding the missing charge in a water dimer

If you sum the charges on the six atoms of two TIP4P-Ew waters, you
get +2.09688 elementary charges. Where is the negative charge? Use
OpenFF Toolkit, Interchange, the TIP4P-Ew force field and Recorda.
Keep both waters in the same order for assignment and conversion.

```python
import numpy as np
import molsysmt as msm
from openff.toolkit import ForceField, Molecule, Topology

water = Molecule.from_smiles("O")
topology = Topology.from_molecules([water, water])
model = ForceField("tip4p_ew-1.0.0.offxml").create_interchange(topology)
molsys = msm.convert(topology)
(table, report), view = msm.third_party.openff.get_particle_parameters(
    molsys, model, atom_to_particle=np.arange(topology.n_atoms),
    return_report=True, return_recorda=True,
)
assert msm.get(molsys, n_bonds=True) == 4
assert report["n_distance_constraints"] == 6
assert report["n_particles"] == 8
assert report["n_virtual_sites"] == 2
assert msm.select(molsys, "molecule_index==0") == [0, 1, 2]
assert msm.select(molsys, "molecule_index==1") == [3, 4, 5]
```

Use the inverse map to **identify** extra particles. Each `-1` means
the particle has no atom. Indexing a NumPy array with `-1` would take
the last atom. The first water has particles 0, 1, 2 and 6. The second
has particles 3, 4, 5 and 7.

```python
value = msm.pyunitwizard.get_value
charge = value(table["charge"], to_unit="elementary_charge")
extra = table["particle_to_atom"] == -1
np.testing.assert_array_equal(np.flatnonzero(extra), [6, 7])
np.testing.assert_allclose(charge[~extra].sum(), 2.09688)
np.testing.assert_allclose(charge[extra], [-1.04844, -1.04844])
np.testing.assert_array_equal(value(table["mass"], to_unit="Da")[extra], 0)
for indices in ([0, 1, 2, 6], [3, 4, 5, 7]):
    assert abs(charge[indices].sum()) < 1e-12
```

Each water excludes all six of its internal pairs. The two sites still
interact with particles in the other molecule. Check the transfer in
Recorda and verify that the working table remains empty.

```python
assert report["n_exceptions"] == 12
assert report["virtual_site_exclusion_policy"] == "parents"
assert report["charge_source"] == "library_charges_and_site_increments"
operation = next(op for op in view.operations if op["id"] == view.operation_id)
assert operation["outputs"]["particle_transfer"] == report
assert molsys.molecular_mechanics.n_particles is None
```

When supplying one structure to OpenMM, allocate one position per
particle. Write the native atom positions in nm to
`positions_nm[table["atom_to_particle"]]`. Call `context.setPositions`
and then `context.computeVirtualSites()` before inspecting positions
or measuring energy. The {ref}`Interchange reader <Tutorial_OpenFF_particle_transfer>`
also accepts `tip5p-1.0.0.offxml`. Its two sites per molecule give
ten particles and twenty excluded pairs in this dimer.

For a live OpenMM Context built in table order, use
`msm.molecular_mechanics.get_forces(context, selection=table["atom_to_particle"])`
to recover one force per native atom in native order. The full query
also returns rows for the sites. Parent forces already include their
contributions. Adding site forces again would count them twice.

(Cookbook_OpenFF_solute_water)=
## Checking charge sources in a solute and water mixture

A solute can have preset charges while the water model assigns charges
to atoms and virtual sites together. Use OpenFF Toolkit, Interchange
and Recorda to check the transfer. The synthetic charges below help
you tell the methyl hydrogens apart. Choose a validated charge model
for a physical calculation.

```python
import numpy as np
import molsysmt as msm
from openff.toolkit import ForceField, Molecule, Topology
from openff.units import unit

solute = Molecule.from_mapped_smiles("[H:2][O:5][C:3]([H:6])([H:1])[H:4]")
charges = np.array([0.06, 0.40, 0.05, 0.05, -0.63, 0.07])
solute.partial_charges = charges * unit.elementary_charge
water = Molecule.from_smiles("O")
topology = Topology.from_molecules([water, solute, water])
ff = ForceField("openff-2.3.0.offxml", "opc-1.0.2.offxml")
model = ff.create_interchange(topology, charge_from_molecules=[solute])
```

Interchange 0.5.5 warns that virtual sites can change the charges of
their parents. Here only the solute has preset charges. Both waters use
library charges and site increments. The atom order stays unchanged.

```python
molsys = msm.convert(topology)
(table, report), view = msm.third_party.openff.get_particle_parameters(
    molsys, model, atom_to_particle=np.arange(12),
    return_report=True, return_recorda=True,
)
q = msm.pyunitwizard.get_value(table["charge"], to_unit="elementary_charge")
np.testing.assert_array_equal(q[3:9], charges)
np.testing.assert_allclose(q[12:], [-1.358284, -1.358284])
assert report["n_preset_charge_atoms"] == report["n_library_charge_atoms"] == 6
assert report["working_partial_charges"]["n_compared"] == 6
assert report["n_virtual_sites"] == 2
assert report["n_exceptions"] == 27
operation = next(op for op in view.operations if op["id"] == view.operation_id)
assert operation["outputs"]["particle_transfer"] == report
assert molsys.molecular_mechanics.n_particles is None
```

Of the 27 exceptions, 12 exclude pairs within the two waters. Methanol
has 12 excluded pairs and three scaled 1–4 pairs. All pairs between
molecules interact with the ordinary mixing rules.

The combined field assigns two O–H stretches and a bend to each rigid
water. At the OPC target distances these terms contribute about
49.97 kJ/mol per water. The dedicated OPC file alone assigns none of
these terms. To compare absolute energies, follow the
{ref}`Interchange export settings <Tutorial_OpenFF_particle_transfer>`
and keep the same geometry and assigned terms in both calculations.

(Cookbook_ParmEd_particle_transfer)=
## Checking AMBER assignments before saving

A peptide can have the right atoms in a different order, with a different
naming convention on its caps. Start with the bundled pentalanine model.
For this example, use ParmEd to remove the water and cell from a working
copy. This changes the physical model. Keep the original solvated file
for periodic calculations.

```python
import molsysmt as msm
import parmed

parm = parmed.load_file(str(msm.systems["pentalanine"]["pentalanine.prmtop"]))
parm.strip([a.residue.name == "WAT" for a in parm.atoms])
parm.box = None
parm.remake_parm()

molsys = msm.build.build_peptide("AceAlaAlaAlaAlaAlaNme")
molsys = msm.permute_atoms(molsys, list(reversed(range(62))))
# The only double bonds in this particular peptide are its six carbonyls.
names = molsys.topology.atoms.atom_name
bonds = molsys.chemical_states.get_bonds()
orders = [
    2 if {names[i], names[j]} == {"C", "O"} else 1
    for i, j in zip(bonds.atom1_index, bonds.atom2_index)
]
assert orders.count(2) == 6
msm.set(molsys, element="bond", bond_type=["covalent"] * len(orders), bond_order=orders)
(table, report), view = msm.third_party.parmed.get_particle_parameters(
    molsys, parm, chemical_state=0, match_terminal_caps=True,
    return_report=True, return_recorda=True,
)
assert report["n_mapped_atoms"] == 62
assert report["n_label_translations"] == 7
lj = report["lennard_jones"]
assert (lj["n_types"], lj["n_populated_types"]) == (9, 7)
assert (lj["n_type_pairs"], lj["n_zero_pairs"]) == (45, 9)
assert lj["n_atoms_differing_from_types"] == 0
for key in ("a", "b"):
    print(key, lj[key]["max_relative_error"], lj[key]["amber_type_ids"])
assert molsys.molecular_mechanics.n_particles is None
for row in report["label_translations"]:
    print(row["group_index"], row["amber_name"], row["native_name"])

facts = view.operations[0]["outputs"]["particle_transfer"]
assert facts["source"] == "live_amberparm"
assert facts["particle_parameters_sha256"] == report["particle_parameters_sha256"]
xyz = molsys.structures.coordinates[:, table["particle_to_atom"], :]
assert xyz.shape == (1, 62, 3)
```

You should see three methyl hydrogen translations on each cap and one
methyl carbon translation on NME. The coordinate quantity now follows
particle order in nm. Recorda supplies a summary. The report lists all
seven translations.

Removing the water left two unused Lennard-Jones types. All 45 type
pairs were checked, including the nine zero pairs. The maximum relative
errors are about 4.74 × 10⁻⁹ for A and 5.66 × 10⁻⁹ for B. The displayed
AMBER type numbers identify the pairs closest to their individual
rounding limits. See the {ref}`ParmEd profile <Tutorial_ParmEd_particle_transfer>`
for the checks to make before reuse.

You can stop here. To save the working parameters on the same chemical
state, continue with the unchanged atom inventory. Inspect any existing
working settings or atom columns first. Saving includes those fields,
even though the ParmEd reader leaves them untouched.

```python
msm.set(molsys, particle_parameters=table)
index = molsys.save_mechanical_parameters(chemical_state=report["chemical_state_index"])
saved, binding = molsys.get_mechanical_parameters(index, return_report=True)
assert binding["chemical_graph_sha256"] == report["chemical_graph_sha256"]
assert len(saved.particle_parameters["charge"]) == 62
```

(Cookbook_ParmEd_build_structure)=
## Inspecting the exported potential

Continue with the {ref}`pentalanine example <Cookbook_ParmEd_particle_transfer>`.
The peptide builder supplies connectivity. For this specific capped
peptide the six carbonyls have double bonds and the remaining bonds
are single. Make these assignments **before** reading or saving the
table. For a different molecule use its own bond evidence.

To inspect the potential without storing it, use the table directly.
The returned `parmed.Structure` follows the native atoms. Use the map
to reorder the input charges for comparison. Applying the map again
to the result would move charges to different atoms.

```python
import numpy as np

direct, transfer = msm.third_party.parmed.build_structure_from_particle_parameters(
    molsys, table, chemical_state=0, return_report=True,
)
assert transfer["binding_status"] == "unbound"
assert transfer["chemical_graph_sha256"] == report["chemical_graph_sha256"]
assert transfer["particle_parameters_sha256"] == report["particle_parameters_sha256"]
assert msm.get_form(direct) == "parmed.Structure"
assert direct.coordinates is None and direct.box is None
charges = msm.pyunitwizard.get_value(table["charge"], to_unit="elementary_charge")
np.testing.assert_array_equal(
    [a.charge for a in direct.atoms], charges[table["atom_to_particle"]]
)
```

If you also saved the set above, export it by index. This time MolSysMT
uses the state stored with the set. The working table can change
independently.

```python
(stored, receipt), operation = msm.third_party.parmed.build_structure_from_particle_parameters(
    molsys, parameter_set_index=index, return_report=True, return_recorda=True,
)
assert msm.get_form(stored) == "parmed.Structure"
assert receipt["binding_status"] == "matched"
assert receipt["binding_sha256"] == binding["binding_sha256"]
assert receipt["particle_parameters_sha256"] == transfer["particle_parameters_sha256"]
assert len(stored.adjusts) == receipt["n_adjustments"] == 310
assert receipt["n_14_carriers"] == 141
assert operation.operations[0]["outputs"]["particle_transfer"] == receipt
```

Here 141 proper torsion rows identify distinct active 1–4 pairs. A row
can have zero torsional amplitude. Inspect the actual effective pairs in
`stored.adjusts`. Keep the original prmtop for AMBER type definitions.
See the {ref}`ParmEd export profile <Tutorial_ParmEd_build_structure>`
for the supported terms and omissions.

(Cookbook_ParmEd_projection)=
### Checking what comes back

Take the parameterized `direct` object from the previous step. A
structural conversion to MolSys can carry the charges even when the
potential is lost. Predict the omissions before making a working copy.

```python
before = msm.get_conversion_report(direct)
fields = {
    issue.attribute for issue in before.issues
    if issue.scope == "molecular_mechanics"
}
assert {"bond_mechanical_parameters", "exceptions"} <= fields
(projected, after), journal = msm.convert(
    direct, return_report=True, return_recorda=True
)
assert after == before and after.is_lossy
assert projected.molecular_mechanics.n_particles is None
np.testing.assert_allclose(
    np.asarray(projected.molecular_mechanics.partial_charge, dtype=float),
    [atom.charge for atom in direct.atoms],
)
(leg,) = journal.operations[0]["outputs"]["conversion_path"]
evidence = leg["parmed_projection"]
assert evidence["omitted_parameters"]["exceptions"] == len(direct.adjusts) == 310
again = msm.convert(projected, to_form="parmed.Structure")
assert len(again.bonds) == 61
assert all(bond.type is None for bond in again.bonds)
assert not (again.angles or again.dihedrals or again.adjusts)
```

All 61 bonds still describe connectivity. None has a spring constant.
If you need the same potential, keep the original table and its mapping
or the verified saved set. Use `strict=True` on the first structural
conversion to stop when the {ref}`report <Tutorial_Get_Conversion_Report>`
detects losses.

A fresh force field could change the energy even with identical atoms
and coordinates. Automatic construction from a ParmEd Structure rejects
detected force-field assignments, including an explicitly stored zero
well depth. For an intentional replacement, inspect the structural
projection, then request a fresh model on the prepared MolSys. Keep
the original Structure for comparison.

(Cookbook_OpenMM_particle_transfer)=
## Reusing a potential after saving the peptide

Suppose you need to evaluate the same model at another conformation.
Choose the {ref}`supported OpenMM potential <Tutorial_OpenMM_particle_transfer>`
and check it on the original structure. Here we put all heavy atoms first.
OpenMM groups the peptide atoms differently. Keep the particle map.

```python
import molsysmt as msm

peptide, construction = msm.build.build_peptide("AceAlaNme", return_recorda=True)
initial = construction.operations[0]["outputs"]["peptide_construction"]
assert initial["junction_counts"] == {"planar_amide": 2}
assert initial["minimized"] is False
order = [*msm.select(peptide, 'atom_type != "H"'), *msm.select(peptide, 'atom_type == "H"')]
source = msm.permute_atoms(peptide, order)
model = msm.third_party.openmm.build_parameterized_system(
    source, {1: "ALA"}, constraints="hbonds", remove_cm_motion=False,
)
table, reading = msm.third_party.openmm.get_particle_parameters(
    source, model, return_recorda=True,
)
assert source.molecular_mechanics.n_particles is None
```

The {ref}`native builder <Tutorial_Build_peptide>` places the N–H bonds
in their respective peptide planes. The coordinate digest in `initial`
describes that starting model in its original order. A matching potential
at fixed positions does not validate those positions. Inspect older
starting models for compressed C–N–H angles before reusing them.

The next step is optional. Store the table on a copy, save a state-bound
set and clear the working table. Recover the saved set from a new H5MSM
file. The file contains the native data. Keep the OpenMM construction
report and Recorda journal separately.

```python
from pathlib import Path
from tempfile import TemporaryDirectory

stored = source.copy()
msm.set(stored, particle_parameters=table)
index = stored.save_mechanical_parameters()
msm.set(stored, particle_parameters=None)
with TemporaryDirectory() as directory:
    path = Path(directory) / "peptide.h5msm"
    msm.convert(stored, to_form=path)
    reopened = msm.h5msm.read(path)
saved = reopened.get_mechanical_parameters(index)
restored = msm.get(saved, particle_parameters=True)
system, building = msm.third_party.openmm.build_system_from_particle_parameters(
    restored, non_bonded_method="no cutoff", return_recorda=True,
)
assert msm.get_form(system) == "openmm.System"
```

With Recorda output capture enabled, compare the two parameter digests.
System XML can differ when the engine lists the force families in a
different order. The parameter digest covers the map and the ordered
values within each family.

```python
first = reading.operations[0]["outputs"]["particle_transfer"]
last = building.operations[0]["outputs"]["particle_transfer"]
assert first["verification"]["status"] == "verified"
assert first["particle_parameters_sha256"] == last["particle_parameters_sha256"]
assert first["n_distance_constraints"] == last["n_distance_constraints"] == 12
positions = msm.get(reopened, coordinates=True)
particle_positions = positions[:, restored["particle_to_atom"], :]
context = msm.convert(
    system, to_form="openmm.Context", coordinates=particle_positions, platform="Reference",
)
particle_forces = msm.molecular_mechanics.get_forces(context)
atom_forces = particle_forces[restored["atom_to_particle"], :]
assert atom_forces.shape == (22, 3)
```

Repeat the position gathering for each new pose. The map applies to this
exact atom order. Recheck the binding after changing the chemistry.

The forces above describe the potential at the supplied positions. A
changed distance target alone can leave those forces unchanged. To check
the targets separately, apply them to the Context and measure the resulting
distances in particle order. This step can move the Context positions.
The saved coordinates stay unchanged.

```python
import numpy as np
from openmm import unit

targets = restored["distance_constraints"]
left, right = targets["particle_indices"].T
context.applyConstraints(1e-10)
state = context.getState(positions=True)
xyz = state.getPositions(asNumpy=True).value_in_unit(unit.nanometer)
actual = np.linalg.norm(xyz[left] - xyz[right], axis=1)
expected = msm.pyunitwizard.get_value(targets["distance"], to_unit="nm")
np.testing.assert_allclose(actual, expected, atol=1e-10, rtol=0)
```

(Cookbook_Check_Local_Parameterization)=
## Checking a local minimization against its model

To relax a selected region while keeping its surroundings fixed, save
the prepared source with the model. Here the same prepared MolSys goes
to the builder and the minimizer. One iteration exercises the check.
This peptide already carries force-field atom types. Expect a warning
from each operation because the mapped model supplies its own types.

```python
import molsysmt as msm

source = msm.build.build_peptide("AceAlaNme")
model = msm.third_party.openmm.build_parameterized_system(
    source, {}, constraints=None, rigid_water=False,
)
assert model["report"]["unused_stored_parameters"] == ["atom_ff_type"]
trial, operation = msm.molecular_mechanics.potential_energy_minimization(
    source, mobile_selection=[0, 1], prepared_model=model, platform="Reference",
    max_iterations=1, return_report=True, return_recorda=True,
)
check = trial["report"]["parameterization_check"]
assert check["status"] == "verified" and not check["unchecked_fields"]
assert check["observed"]["system_sha256"] == model["report"]["identity"]["system_sha256"]
assert operation.operations[0]["outputs"]["parameterization_check"] == check
print(trial["report"]["stop_reason"], trial["report"]["converged"])
```

The check describes the inputs at the start of minimization. Assess the
returned geometry and convergence separately. If you only have the
precursor, inspect the {ref}`limits of the comparison <Tutorial_Local_Parameterization_Check>`.

(Cookbook_Stored_Charges)=
### Editing charges after construction

Use the same prepared peptide and model as above. Add an artificial
zero-charge column to a copy to test which data enter the calculation.
These zeros are for this diagnostic only.

```python
changed = source.copy()
msm.set(changed, partial_charge=[0.0] * changed.get_n_atoms())
check = msm.third_party.openmm.verify_parameterized_system(changed, model)
assert check["status"] == "verified"
assert check["stored_parameters"]["changed"]

fresh = msm.molecular_mechanics.potential_energy_minimization(
    changed, mobile_selection=[0, 1], platform="Reference",
    recipe={"forcefield": "AMBER14", "constraints": None, "rigid_water": False},
    max_iterations=1, return_report=True,
)
choice = fresh["report"]["model_selection"]
assert choice["unused_stored_parameters"] == ["partial_charge", "atom_ff_type"]
assert fresh["report"]["initial_energy"] == trial["report"]["initial_energy"]
assert all(q == 0.0 for q in msm.get(fresh["molecular_system"], partial_charge=True))
```

The new warning names both unused columns. The recipe assigns AMBER14
parameters at the same
starting positions and with the same constraints. The working column
survives the coordinate update. A later ordinary minimization would still
reject the ambiguous charge request. Choose the model explicitly for that
calculation too.

## Capturing an OpenMM state

Convert a live {ref}`Context <Tutorial_Form_openmm_Context>` or
{ref}`Simulation <Tutorial_Form_openmm_Simulation>` to `molsysmt.Structures`
to capture positions, velocities, time and box together. To choose which
vectors to store, capture a {ref}`State <Tutorial_Form_openmm_State>`
explicitly. This example requests only positions and repeats the same
structure twice. The simulation clock stays at the same time.

```python
import molsysmt as msm
import openmm as mm
from openmm import unit

system = mm.System()
_ = system.addParticle(12.0)
integrator = mm.VerletIntegrator(0.001)
platform = mm.Platform.getPlatformByName("Reference")
context = mm.Context(system, integrator, platform)
context.setPositions([[0.1, 0.2, 0.3]] * unit.nanometer)
state = context.getState(getPositions=True)
assert "velocities" in msm.form.get_attributes("openmm.State", output_type="list")
assert "velocities" not in msm.get_attributes(state)
assert msm.get(state, structure_index=True) == [0]
xyz, time, cell, count = msm.get(
    context, selection=[0, 0], coordinates=True, time=True, box=True, n_atoms=True
)
assert count == 2 and xyz.shape == (1, 2, 3)
assert time.shape == (1,) and cell.shape == (1, 3, 3)
series = msm.convert(state, to_form="molsysmt.Structures", structure_indices=[0, 0])
assert series.coordinates.shape == (2, 1, 3)
assert series.velocities is None
del context
```

The two rows refer to the same particle. A joint query reads the vectors,
time and cell from one State. You can include atom labels on a Simulation.
For instance, `msm.get(simulation, selection="all within 0.5 nm of atom_index==0", atom_id=True, coordinates=True, time=True)`
uses the captured positions to select the atoms. A periodic selection also
uses the current cell. Each new call observes the current simulation.

Use `context.getState(getPositions=True, getVelocities=True)` for both
vectors. A conversion to `XYZ` requires positions. A `State` with only
forces can supply the particle count, but native `Structures` carries only
the time and box in that case.

Use `return_report=True` to see which captured fields the projection omits.
For example, an `XYZ` result contains coordinates and omits the time, box,
step and any captured velocities. `Structures` retains the time, box and
velocities. Keep the original `State` for captured forces or energies. Use
Recorda to retain the step with the conversion record.

For a Simulation, `selection=[3, 1, 3]` delivers exactly those rows to
`Structures`. Choosing `molsysmt.MolSys` instead yields atoms 1 and 3
in topology order, with the corresponding positions and velocities.
The direct `openmm.Topology` result keeps the declared cell and insertion
codes. An import to MolSys uses the current cell from the Context and
reports omitted insertion codes.

## Selecting a deposited PDB model before repair

For a PDB path, load one model directly into PDBFixer to keep the
deposited sequences with the complete inventory. The following call
selects the third model by position, independent of its MODEL number.

```python
import molsysmt as msm

source = msm.systems["Trp-Cage"]["1l2y.pdb"]
fixer = msm.convert(source, to_form="pdbfixer.PDBFixer", structure_indices=[2])
assert fixer.topology.getNumAtoms() == 304
assert len(fixer.sequences[0].residues) == 20
```

PDBFixer defaults to model zero and requires one position when specified.
If the six CRYST1 cell fields are blank, the model reaches PDBFixer
without periodic vectors. You can check for a cell before repair with
`msm.has_attribute(source, "box")`. A partial cell requires inspection.
The direct import checks the requested model against the first. If atom
records have been reordered, read the native MolSys and verify how the
sites correspond before export. An atom subset or a new PDB generated
from native coordinates can lose deposited sequence records.

When your source is already a native `MolSys`, the first selected structure
supplies the positions and periodic cell. Use a reduced cell compatible
with OpenMM. For atoms without alternate locations, MolSysMT checks the
parsed atom order and restores the original positions, IDs, known formal
charges and supported bond annotations. PDBFixer can add inferred bonds.
Use `return_recorda=True` to inspect the counts in `pdbfixer_pose` on the
last conversion step. A PDB file still rounds coordinates and cell fields.

## Selecting atoms from an OpenMM PDB file

For an {ref}`OpenMM PDBFile <Tutorial_Form_openmm_PDBFile>`, choose
`mdtraj.Topology` for the selected hierarchy and bonds. Use native
`Structures` to gather coordinates in request order. An empty model list
keeps the atom dimension, which lets you check the shape before assigning
any coordinates.

```python
import molsysmt as msm
from openmm.app import PDBFile

reader = PDBFile(str(msm.systems["Trp-Cage"]["1l2y.pdb"]))
atoms = [2, 0, 2]
inventory = msm.convert(reader, to_form="mdtraj.Topology", selection=atoms)
empty = msm.convert(
    reader, to_form="molsysmt.Structures", selection=atoms, structure_indices=[],
)
assert inventory.n_atoms == 2
source_atoms = list(reader.topology.atoms())
assert [str(a.serial) for a in inventory.atoms] == [source_atoms[i].id for i in (0, 2)]
assert empty.coordinates.shape == (0, 3, 3)
```

The inventory contains atoms 0 and 2. To deliver coordinates for that
inventory, request `selection=[0, 2]` in that order. You can also request
`mdtraj.Trajectory` directly with the original selection. MolSysMT aligns
the positions with the retained atoms and includes the periodic cell when
available. The time axis counts output models from zero. Keep the selected
source model indices separately if you need to identify each model later.

## Supplying a pose to PDBFixer

To start a PDBFixer repair from an OpenMM topology, pass the source positions
with their units. Use the reader above to supply the first model. This call
takes rows 1 and 3 from the full pose. If you already gathered just those
two rows, supply them in that order.

```python
topology = reader.topology
positions = reader.getPositions(frame=0)
fixer = msm.convert(
    topology, to_form="pdbfixer.PDBFixer", selection=[3, 1, 3], coordinates=positions
)
```

With a separate coordinate system, choose the structure on that system.
Here PDBFixer receives the coordinates and periodic cell of model index 2.
If you request multiple structures, PDBFixer uses the first selected pose.

```python
structures = msm.convert(
    reader, to_form="molsysmt.Structures", structure_indices=[0, 1, 2],
)
fixer = msm.convert(
    [topology, structures], to_form="pdbfixer.PDBFixer",
    selection=[3, 1, 3], structure_indices=[2],
)
```

## Keeping one PDB pose in MOL2

Select a single structure and write a new file. For a source inventory
selection such as `[5, 3, 4, 5]`, emitted atoms 1, 2 and 3 refer to source
positions 3, 4 and 5. Use `return_recorda=True` to inspect the retained
positions. An MDAnalysis PDB parser itself always opens the whole file.

MOL2 export through ParmEd can include inferred connectivity. Inspect the
resulting labels, bond orders and charges before using it as chemical input.
To retain the original MOL2 bytes use a whole-file copy.

(Cookbook_ParmEd_files)=
## Reopening three ParmEd exports

This experiment uses the first three caffeine atoms to check numbering,
charges and coordinates. It requires ParmEd, OpenMM for PSF reading and
Recorda for the journal. The example explicitly assigns elemental masses
in daltons because this MOL2 input supplies none. Treat the Tripos type
labels as text in this comparison. They do not select a CHARMM force field.

```python
from pathlib import Path
from tempfile import TemporaryDirectory

import molsysmt as msm
import numpy as np
from parmed.periodic_table import Element, Mass

source = msm.convert(msm.systems["caffeine"]["caffeine.mol2"],
                     to_form="parmed.Structure")
for atom in source.atoms:
    atom.mass = Mass[Element[atom.atomic_number]]

with TemporaryDirectory() as directory:
    for ext in ("pdb", "mol2", "psf"):
        path = Path(directory) / f"selected.{ext}"
        (out, report), view = msm.convert(
            source, to_form=path, selection=[2, 0, 1, 2],
            return_report=True, return_recorda=True,
        )
        leg = view.operations[0]["outputs"]["conversion_path"][-1]
        assert leg["parmed_inventory"]["source_atom_indices"] == [0, 1, 2]
        options = {"get_missing_bonds": False} if ext == "pdb" else {}
        read = msm.convert(out, **options)
        assert read.topology.atoms.atom_name.tolist() == ["C1", "N1", "C2"]
        charges = read.molecular_mechanics.partial_charge
        if ext == "pdb":
            assert charges is None
        else:
            np.testing.assert_allclose(
                np.asarray(charges, dtype=float), [0.0684, -0.4126, 0.2683]
            )
        assert (read.structures.coordinates is None) == (ext == "psf")
        print(ext, [issue.attribute for issue in report.issues])
        if ext == "psf":
            parsed = msm.convert(out, to_form="openmm.CharmmPsfFile")
            types, values = msm.get(
                parsed, element="atom", selection=[1, 0, 1],
                atom_ff_type=True, partial_charge=True,
            )
            np.testing.assert_allclose(values, [-0.4126, 0.0684, -0.4126])
            assert source.atoms[1].type == "N.pl3"
            assert path.read_text().split("!NATOM")[1].splitlines()[2].split()[5] == "N.pl3"
            assert types.tolist() == ["N.PL3", "C.3", "N.PL3"]
            native, journal = msm.convert(parsed, return_recorda=True)
            facts = journal.operations[0]["outputs"]["conversion_path"][0]["psf_read"]
            assert facts["assignments_retained"]
            assert not facts["particle_masses_retained"]
            before = msm.get_conversion_report(native.topology, to_form="file:psf")
            assert before.outcome == "rejected"
```

PDB stores formal charge separately from any working partial charge.
Here the PDB has no partial charges. The MOL2 and PSF files store the
selected charges in units of the elementary charge, to six decimal
places. Read the type labels from `topology.atoms.atom_type` for MOL2
and `molecular_mechanics.atom_ff_type` for PSF. PSF has no coordinates.

Compare the repeated nitrogen in the query with the single nitrogen
in the file. ParmEd writes `N.pl3`. OpenMM uppercases PSF atom
records when reading them, so both the path and the parsed object
return `N.PL3`. Check the file itself for the original spelling.
Neither topology alone can write the charges and types back. If you need
the original masses, keep the source PSF or make a whole-file copy.
Rewriting a PSF from MolSys uses element reference masses.

Try selecting only atoms with explicitly assigned zero charge. ParmEd
writes a MOL2 header with `NO_CHARGES`, so a subsequent read has no
charge column. Check `leg["parmed_projection"]["writes_charge_column"]`
and use `strict=True` to stop before writing when a detected loss matters.
MOL2 and PSF reject partial coverage. For a multi-structure input, select
one MOL2 structure explicitly to avoid dropping the rest by default.

For a whole model, keep the {ref}`mapped table <Cookbook_ParmEd_projection>`
and its source. The files cannot replace the original potential.

## Checking mechanical data after a rebuild

Start with a peptide without hydrogens. Save the force-field request
against its original chemical state. Use OpenMM to place hydrogens.
The request remains available on the result. The saved set is bound
to the original peptide, so expect a warning about `parameter_sets`.

```python
import molsysmt as msm

source = msm.extract(
    msm.build.build_peptide("AlaValPro"), selection='atom_type != "H"'
)
source.molecular_mechanics = msm.native.MolecularMechanics(forcefield="AMBER14")
source.save_mechanical_parameters()
addition, receipt = msm.build.add_missing_hydrogens(
    source, pH=7.4, random_seed=17, return_report=True, return_recorda=True,
)
rebuilt = addition["molecular_system"]
assert rebuilt.molecular_mechanics.forcefield == "AMBER14"
assert rebuilt.molecular_mechanics.n_parameter_sets == 0
assert source.get_mechanical_parameters().forcefield == "AMBER14"
dropped = addition["report"]["dropped_mechanical_attributes"]
assert dropped == ["parameter_sets"]
loss = receipt.operations[0]["outputs"]["mechanical_inventory_drop"]
assert loss["fields"] == dropped
assert loss["n_output_atoms"] == rebuilt.get_n_atoms()
```

The last two checks use Recorda with output capture enabled. The
{ref}`same model checks <External_Rebuild_Mechanics>` apply when a
PDBFixer operation rebuilds a native MolSys. Use the Recorda output
to inspect the losses in that case.

Now keep the water request separate from the peptide. The OpenMM pH
report requires a single native MolSys, so use the operation receipt
to inspect the two inputs. The saved set remains on the original peptide.

```python
settings = {"water_model": "TIP3P", "rigid_water": False}
parts, receipt = msm.build.add_missing_hydrogens(
    [source, settings], engine="OpenMM", random_seed=17, return_recorda=True,
)
peptide, companion = parts
assert peptide.molecular_mechanics.forcefield == "AMBER14"
assert companion["rigid_water"] is False
assert msm.get(parts, water_model=True) == "TIP3P"
operation = next(op for op in receipt.operations if op["id"] == receipt.operation_id)
facts = operation["outputs"]
assert facts["mechanical_sources"]["forcefield"] == [0]
assert facts["mechanical_sources"]["water_model"] == [1]
assert facts["mechanical_inventory_drop"]["fields"] == ["parameter_sets"]
```

Keep the returned pair together when passing these settings to another
operation. Check the complete chemical state before parameterizing it.

## Transferring relaxed hydrogen coordinates

After a reported OpenMM pH placement, retain the original system and
the entire addition result. Restore the relaxed coordinates to the
addition's atom order using the model's particle map. Pass that full
length quantity to {func}`molsysmt.build.apply_hydrogen_addition` with
`coordinates=`. Select the parents on the original system. Compare
`attached_addition_atom_indices` with `attached_output_atom_indices`
before measuring bond lengths to the original fixed parents.
The {ref}`worked example <Tutorial_Apply_Hydrogen_Addition>` checks the
original coordinates and shows how to preserve partial measurements.

## Mapping AMBER particles

For an already parameterized AMBER model, use the returned
`output_to_source_atom_indices` to gather coordinates in particle order.
Read the structures in the same order supplied during import so each row
retains its original structure index.
For a partner supplied as another AMBER file, check parameter inheritance
against the imported reference model before computing energy differences.
When starting from one complex, derive the two files before gathering
coordinates. In the {ref}`mapped AMBER example <Tutorial_Import_Amber_Model>`,
`derived["models"]` follows the two selections in call order.

```python
xyz = msm.pyunitwizard.get_value(
    msm.get(carrier, structure_indices=order, coordinates=True), to_unit="nm"
)
for partner in derived["models"]:
    particles = partner["atom_map"]["output_to_source_atom_indices"]
    positions_nm = xyz[:, particles, :]
    companion = msm.third_party.openmm.amber.get_amber_polar_model(partner)
    assert positions_nm.shape[1] == companion["system"].getNumParticles()
    assert (particles == companion["atom_map"]["output_to_source_atom_indices"]).all()
```

When another engine reads an ASCII AMBER file, use the decoded coordinates
for both evaluations. This example continues the mapped AMBER example and
requires a fresh output directory. Keep the carrier intact for all roles.

```python
import numpy as np

native = msm.h5msm.read(str(carrier))
directory = Path("amber-poses")
directory.mkdir()
exports = {
    role: msm.third_party.openmm.amber.export_amber_coordinates(
        native, model, directory / f"{role}.inpcrd", structure_index=order[0],
    )
    for role, model in models.items()
}
parent = exports["complex"]
forward = parent["atom_map"]["source_to_output_atom_indices"]
for role in ("receptor", "ligand"):
    child = exports[role]
    particles = forward[child["atom_map"]["output_to_source_atom_indices"]]
    assert np.all(particles >= 0)
    np.testing.assert_array_equal(
        msm.pyunitwizard.get_value(child["coordinates"], to_unit="nm"),
        msm.pyunitwizard.get_value(parent["coordinates"], to_unit="nm")[:, particles, :],
    )
```

Give the combined and polar contexts the same positions for each structure.
Their GB force group energies differ by the ACE surface contribution.

(Cookbook_Recover_Amber_Solute)=
## Recovering the dry solute

Start with the {ref}`periodic model <Tutorial_Build_Solvated_Amber_Model>`,
the original `molsys` and its complete dry AMBER import `dry`. The periodic
MolSys and its System share particle order. The dry carrier may use a
different atom order. Keep the exact dry prmtop available. If verification
fails, inspect the reason before using the atom map. In particular, a
`changed_topology` result refers to the source file during recompilation.
Translating coordinates cannot resolve it.

```python
import numpy as np

check = msm.third_party.openmm.amber.verify_solvated_amber_model(molsys, dry, periodic)
if check["status"] != "verified":
    raise ValueError(check["reason"])

mapping = periodic["atom_map"]
forward = mapping["source_to_output_atom_indices"]
reverse = mapping["output_to_source_atom_indices"]
np.testing.assert_array_equal(reverse[forward], np.arange(len(forward)))
added = np.flatnonzero(reverse == -1)
np.testing.assert_array_equal(added, mapping["generated_output_atom_indices"])
xyz = msm.pyunitwizard.get_value(periodic["coordinates"], to_unit="nm")
recovered = xyz[0, forward] - check["translation_nm"]
initial = msm.get(
    molsys, element="atom", structure_indices=[check["structure_index"]], coordinates=True,
)
np.testing.assert_allclose(
    recovered, msm.pyunitwizard.get_value(initial, to_unit="nm")[0],
    rtol=0, atol=check["solute_tolerance_nm"],
)
```

The forward map returns solute positions in carrier order. Every added
water or ion particle has reverse index `-1`. The two ranges in
`check["additions"]` have inclusive starts and exclusive stops. Use the
recorded translation only for this initial box. A later periodic trajectory
requires its own imaging and reconstruction decisions.

(Cookbook_Check_Fixed_Solute)=
## Checking the fixed solute

After the {ref}`one-iteration solvent control <Tutorial_Relax_Amber_Solvent>`,
compare the two wet poses directly. Both solutes already share the same
translation. The dry forward map gathers all original atoms in carrier order.

```python
import numpy as np

report = trial["report"]
forward = report["dry_atom_map"]["source_to_output_atom_indices"]
np.testing.assert_array_equal(forward, periodic["atom_map"]["source_to_output_atom_indices"])
before = msm.pyunitwizard.get_value(periodic["coordinates"], to_unit="nm")
result = trial["molecular_system"]
after = msm.pyunitwizard.get_value(result.structures.coordinates, to_unit="nm")
np.testing.assert_array_equal(after[:, forward], before[:, forward])
np.testing.assert_array_equal(
    msm.pyunitwizard.get_value(result.structures.box, to_unit="nm")[0],
    periodic["report"]["box_nm"],
)
assert report["final_constraint_error"] <= report["solvent_relaxation"]["relative_constraint_tolerance"]
```

Keep the stop reason alongside the pose. These checks establish fixed
coordinates, box preservation and the accuracy of water constraints.
Assess solvent contacts and convergence separately.

## Checking rigid water

Use `rigid_water=True` with OpenMM to require both O–H distances and the
H–H distance for each water group. This example turns off the general bond
constraint policy so that only the explicit water request contributes.

```python
import numpy as np
import molsysmt as msm

box = msm.build.make_water_box(msm.pyunitwizard.quantity(np.eye(3), "nm"))
water = msm.extract(box, selection=[0, 1, 2])
model = msm.third_party.openmm.build_parameterized_system(
    water, {}, water_model="TIP3P", constraints="none", rigid_water=True
)
scope = model["report"]["rigid_water_scope"]
assert scope["n_groups"] == 1 and scope["n_verified_distances"] == 3
assert model["system"].getNumConstraints() == 3
```

The builder recognizes groups typed as water and OpenMM `HOH` residues.
It uses `HOH` on a private topology when needed and preserves the original
labels in the result. `rigid_water=None` delegates to the engine defaults
with the original labels. `False` disables the water override. Other
constraint policies can still apply. This check verifies the target
distances in the model. It leaves the supplied geometry untouched.

(cookbook-water-constraints)=
### Comparing two effective water models

Keep the topology used for parameterization. This single TIP3P group
shows the difference between constraining two distances and constraining
all three. Inspect the actual terms again for each AMBER input.

```python
import molsysmt as msm
from openmm import app

topology = app.Topology()
group = topology.addResidue("HOH", topology.addChain())
oxygen = topology.addAtom("O", app.element.oxygen, group)
for name in ("H1", "H2"):
    hydrogen = topology.addAtom(name, app.element.hydrogen, group)
    topology.addBond(oxygen, hydrogen)

ff = app.ForceField("amber14/tip3p.xml")
for rigid in (False, True):
    system = ff.createSystem(topology, constraints=app.HBonds, rigidWater=rigid)
    report = msm.third_party.openmm.get_water_constraints(
        system, topology, constraints="hbonds", rigid_water=rigid,
    )
    row, = report["groups"]
    assert row["distance_class"] == ("three_distances" if rigid else "two_oh")
    assert row["angle_class"] == ("absent" if rigid else "harmonic")
```

The AMBER topology reader and the XML force field can give different
effective constraints for the same request. For a pre-solvated file use
the reader's own topology and System. Inspect the
{ref}`per-group results and Recorda evidence <Tutorial_Get_water_constraints>`
before interpreting any count.

(Cookbook_OpenMM_virtual_sites)=
## Evaluating a water pair with virtual sites

Take two water molecules from a small box and evaluate their interaction
without periodic images. In CHARMM36/TIP5P each oxygen has two associated
charge sites. The four site positions depend on the six O and H positions.
Keep all ten particles in the potential and six atoms in the original
`MolSys`. Use a temporary {ref}`prepared copy <Tutorial_Add_missing_virtual_sites>`
to construct the OpenMM model. Pass its map to the builder.

```python
import numpy as np
import molsysmt as msm

box = msm.build.make_water_box(msm.pyunitwizard.quantity(np.eye(3), "nm"))
molsys = msm.extract(box, selection=list(range(6)))
expansion = msm.build.add_missing_virtual_sites(
    molsys, "TIP5P", forcefield="CHARMM36", return_report=True,
)
prepared = expansion["molecular_system"]
model = msm.third_party.openmm.build_parameterized_system(
    prepared, {0: "TIP5", 1: "TIP5"}, forcefield="CHARMM36", water_model="TIP5P",
    constraints="none", rigid_water=True, remove_cm_motion=False,
    atom_maps=[expansion["report"]["atom_map"]],
)
table, reading = msm.third_party.openmm.get_particle_parameters(
    prepared, model, reference_molecular_system=molsys, return_recorda=True,
)
assert molsys.get_n_atoms() == 6 and prepared.get_n_atoms() == 10
assert table["particle_to_atom"].tolist() == [0, 1, 2, -1, -1, 3, 4, 5, -1, -1]
sites, = table["virtual_sites"]
assert sites["kind"] == "local_coordinates"
assert sites["site_indices"].tolist() == [3, 4, 8, 9]
assert msm.get(molsys, n_bonds=True) == 4
assert len(table["distance_constraints"]["distance"]) == 6
```

Inspect the {ref}`Recorda <Cookbook_Recording_Molecular_Operations>`
output. The template supplies a separate Lennard-Jones table. The
{ref}`OpenMM transfer <Tutorial_OpenMM_particle_transfer>` checks whether
all type pairs can use the ordinary mixing rule. In this example only
oxygen has a nonzero well depth.

```python
facts = reading.operations[0]["outputs"]["particle_transfer"]
assert facts["n_reference_atoms"] == 6 and facts["n_extra_particles"] == 4
assert facts["source_atom_map_sha256"] == model["report"]["source_atom_map_sha256"]
assert facts["virtual_site_kind_counts"] == {"local_coordinates": 4}
assert facts["tabulated_lj"]["n_inactive_types"] == 1
system = msm.third_party.openmm.build_system_from_particle_parameters(
    table, non_bonded_method="no cutoff",
)
assert msm.molecular_mechanics.get_degrees_of_freedom(system) == 12
```

The table is detached. To save it, call `msm.set(molsys, particle_parameters=table)`
and `molsys.save_mechanical_parameters()` before writing H5MSM 1.0.
Omit `reference_molecular_system` when the intended owner is the ten-entry
prepared copy instead.

Use the forward map to send the six positions to a live Context and to
read the forces back in atom order. The inverse map uses `-1` for each
generated site. Using it as a NumPy index would copy the last atom.
Compare the energy against a private evaluation of the original model
on its full prepared axis. Both evaluations recompute the dependent
positions and leave the parent distances unchanged.

```python
parents = table["atom_to_particle"]
np.testing.assert_array_equal(parents, [0, 1, 2, 5, 6, 7])
mechanics = msm.molecular_mechanics
context = msm.convert(system, to_form="openmm.Context", platform="Reference")
msm.set(context, selection=parents, coordinates=molsys.structures.coordinates)
context.computeVirtualSites()
energies = [
    mechanics.get_potential_energy([prepared, model["system"]], platform="Reference"),
    mechanics.get_potential_energy(context),
]
values = [msm.pyunitwizard.get_value(e, to_unit="kJ/mol") for e in energies]
np.testing.assert_allclose(values[0], values[1], atol=1e-10, rtol=0)
forces = mechanics.get_forces(context, selection=parents)
assert forces.shape == (6, 3)
```

Check the total charge over **all** particles. The six atoms alone
carry +0.964 e in this model. The four sites together carry −0.964 e.

```python
charges = msm.pyunitwizard.get_value(table["charge"], to_unit="elementary_charge")
np.testing.assert_allclose(charges[parents].sum(), 0.964, atol=1e-12, rtol=0)
np.testing.assert_allclose(charges.sum(), 0, atol=1e-12, rtol=0)
```

The parent rows already include the redistributed site forces. Adding
the forces on the four sites again would count them twice. For a live
OpenMM Context, call `context.computeVirtualSites()` after editing positions
directly. Energy and force queries read the state you supply. Use
`context.applyConstraints(tolerance)` only when you also want to move
parents to satisfy their distance targets.

For AMBER14/TIP4P-Ew start again from the six atoms. Prepare and build
with `forcefield="AMBER14"`, model `"TIP4P-EW"` and templates
`{0: "HOH", 1: "HOH"}`. Expect eight particles and two
`weighted_average` sites. This model already uses a standard nonbonded
force and has no `tabulated_lj` entry.

(Cookbook_Explicit_particle_evaluation)=
### Measuring energy and forces on the six original atoms

Use the six-atom `molsys` and the ten-particle `table` from the
{ref}`water pair <Cookbook_OpenMM_virtual_sites>`. A private calculation
places the six atoms in particle order and recomputes the four sites.
Supply `non_bonded_method="no cutoff"` explicitly. The table specifies
the interactions. The calculation method specifies how to evaluate them.

```python
options = dict(platform="Reference", non_bonded_method="no cutoff")
energy, view = mechanics.get_potential_energy(
    molsys, particle_parameters=table, return_recorda=True, **options
)
atomic = mechanics.get_forces(molsys, particle_parameters=table, **options)
value = msm.pyunitwizard.get_value
np.testing.assert_allclose(value(energy, to_unit="kJ/mol"), values[1], atol=1e-10, rtol=0)
np.testing.assert_allclose(
    value(atomic, to_unit="kJ/mol/nm"),
    value(forces, to_unit="kJ/mol/nm"), atol=1e-9, rtol=0,
)
assert atomic.shape == (6, 3)
assert molsys.molecular_mechanics.n_particles is None
measured = view.operations[0]["outputs"]
assert measured["particle_model"]["binding_status"] == "unbound"
assert measured["particle_model"]["n_extra_particles"] == 4
```

For a detached table you are responsible for matching the atoms and
reference chemical state. If you need a reusable model, save it on a
copy. Clear the working table to check which set the calculation uses.

```python
stored = molsys.copy()
msm.set(stored, particle_parameters=table)
index = stored.save_mechanical_parameters()
msm.set(stored, particle_parameters=None)
selected, view = mechanics.get_forces(
    stored, parameter_set_index=index, selection=[5, 0, 5],
    return_recorda=True, **options,
)
np.testing.assert_allclose(
    value(selected, to_unit="kJ/mol/nm"),
    value(atomic, to_unit="kJ/mol/nm")[[5, 0, 5]], atol=1e-9, rtol=0,
)
recorded = view.operations[0]["outputs"]
assert recorded["particle_model"]["binding_status"] == "matched"
assert recorded["particle_model"]["particle_parameters_sha256"] == (
    measured["particle_model"]["particle_parameters_sha256"]
)
assert recorded["force_model"]["evaluated_coordinates_nm_sha256"] == (
    measured["potential_energy"]["coordinates_nm_sha256"]
)
```

The repeated atom is returned twice. All ten particles contribute to
each measurement. You can change coordinates and repeat the calculation.
If you edit the chemistry, check the binding again. A stale set stops
the calculation. To use a saved set from H5MSM, reopen the parent
with `msm.h5msm.read` and pass its index.

(Cookbook_Nonbonded_water_pair)=
### Measuring the interaction between waters

Continue with the {ref}`six atoms and their potential <Cookbook_Explicit_particle_evaluation>`.
The two waters each carry three atoms and five particles. First check
which atoms belong to each molecule. This also works when a converter
declares molecules directly on atoms without creating groups.

```python
left = msm.select(molsys, "molecule_index==0")
right = msm.select(molsys, "molecule_index==1")
assert left == [0, 1, 2] and right == [3, 4, 5]

interaction = mechanics.get_non_bonded_potential_energy
cross, receipt = interaction(
    molsys, left, right, particle_parameters=table, return_recorda=True, **options
)
matrix = interaction(stored, [left], [right], parameter_set_index=index, **options)
assert matrix.shape == (1, 1)
facts = receipt.operations[0]["outputs"]
assert facts["particle_partitions"]["rows"]["atom_indices"] == [left]
assert facts["non_bonded_energy"]["rows"]["particle_indices"] == [[0, 1, 2, 3, 4]]
assert facts["non_bonded_energy"]["columns"]["particle_indices"] == [[5, 6, 7, 8, 9]]
```

Each set contains all three parents of the two sites on its water.
Selecting only the oxygen would leave the site charges unassigned.
MolSysMT raises `ArgumentConflictError` for such a split, even when
the missing parents are in another row. The geometry weights locate
the sites. They do not define how to divide their charges.

For the live Context from the earlier calculation, supply particle
indices directly. Compare the complete interaction to the one obtained
by deliberately omitting the four negative sites.

```python
full = interaction(context, list(range(5)), list(range(5, 10)))
atoms_only = interaction(context, [0, 1, 2], [5, 6, 7])
reference = value(full, to_unit="kJ/mol")
np.testing.assert_allclose(value(cross, to_unit="kJ/mol"), reference, atol=1e-10, rtol=0)
np.testing.assert_allclose(value(matrix, to_unit="kJ/mol"), [[reference]], atol=1e-10, rtol=0)
print(reference, value(atoms_only, to_unit="kJ/mol"))
```

The second number compares two positively charged subsets. Use the
first for the interaction of the two neutral waters at this geometry.
See the {ref}`nonbonded energy tutorial <Tutorial_Get_non_bonded_potential_energy>`
for the scope of the standard force and the treatment of exceptions.

To evaluate the explicit table directly, choose the experimental
`engine="MolSysMT"` with the same saved set. Empty sets contribute zero
and repeated rows retain their positions.

```python
native_matrix, native_receipt = interaction(
    stored, [left, [], left], right, engine="MolSysMT",
    parameter_set_index=index, non_bonded_method="no cutoff",
    return_recorda=True,
)
np.testing.assert_allclose(
    value(native_matrix, to_unit="kJ/mol"), [[reference], [0.0], [reference]],
    atol=1e-10, rtol=0,
)
assert native_receipt.operations[0]["outputs"]["non_bonded_energy"]["evaluator"] == "MolSysMT"
```

(Cookbook_Native_partition_energies)=
### Counting particle pairs between waters

Use the saved potential and the same two waters from the
{ref}`interaction calculation <Cookbook_Nonbonded_water_pair>`.
The native {ref}`partition calculation <Tutorial_Get_non_bonded_partition_energies>`
sums pairs directly. Check the result against the live Context and
inspect how the two virtual sites on each water enter the count.

```python
report, receipt = mechanics.get_non_bonded_partition_energies(
    stored, left, right, parameter_set_index=index, non_bonded_method="no cutoff",
    return_cell_coverage=True, return_recorda=True,
)
assert report["status"] == "evaluated"
assert report["n_atom_pairs"] == 3 * 3
assert report["particle_selection"] == [[0, 1, 2, 3, 4]]
assert report["particle_selection_2"] == [[5, 6, 7, 8, 9]]
assert report["coverage"]["n_pairs"] == 5 * 5
assert report["cell_coverage"]["n_evaluated"] == [[25]]
np.testing.assert_allclose(
    report["totals"]["total_kj_mol"], reference, atol=1e-10, rtol=0
)
facts = receipt.operations[0]["outputs"]
assert facts["particle_model"]["binding_status"] == "matched"
assert facts["partition_energies"]["totals"] == report["totals"]
```

The 25 pairs include ordinary pairs for which both terms vanish.
Only an explicit exception with zero charge product and zero well depth
counts as an exclusion. When comparing different water models, check
`particle_selection` on each side before comparing the totals.

## Testing a mapped torsion

In this small example an atom permutation puts hydrogens last. The peptide
junction supplies the atom quartet and the parameterized model supplies the
forward map. The example chooses a target of 180°. Its suitability for any
particular peptide requires an independent assessment.

```python
import openmm
import molsysmt as msm

molsys = msm.build.build_peptide("AceAlaGlyNme")
heavy = msm.select(molsys, 'atom_type != "H"')
hydrogens = msm.select(molsys, 'atom_type == "H"')
molsys = msm.permute_atoms(molsys, [*heavy, *hydrogens])
junction = msm.build.assess_peptide_junctions(molsys, [(1, 2)])
model = msm.third_party.openmm.build_parameterized_system(
    molsys, {1: "ALA", 2: "GLY"}, constraints=None
)
system = model["system"]
result = msm.third_party.openmm.forces.build_dihedral_restraint(
    molsys, system.getNumParticles(), junction["atom_quartets"],
    "180 degrees", "5 kJ/mol", force_group=30, return_report=True,
    atom_to_particle=model["report"]["atom_map"]["source_to_output_atom_indices"],
)
trial = openmm.XmlSerializer.deserialize(openmm.XmlSerializer.serialize(system))
assert all(force.getForceGroup() != 30 for force in trial.getForces())
trial.addForce(result["force"])
assert trial.getNumForces() == system.getNumForces() + 1
```

Use the model coordinates in particle order for both systems. Query
`groups={30}` in the trial Context to isolate the added energy. A separate
Context built from `system` measures the physical energy at the same
coordinates. Save `result["report"]` alongside the chosen targets.

To allow a band around the target, construct a detached harmonic
restraint on the same particle map. The 2.5° half-width below leaves
both 179° and −179° inside the allowed interval.

```python
band = msm.third_party.openmm.forces.build_dihedral_restraint(
    molsys, system.getNumParticles(), junction["atom_quartets"],
    "180 degrees", potential="wrapped_harmonic", stiffness="2000 kJ/mol/rad**2",
    half_widths="2.5 degrees", force_group=30, return_report=True,
    atom_to_particle=model["report"]["atom_map"]["source_to_output_atom_indices"],
)
assert band["report"]["stiffness_kj_mol_rad2"] == 2000
assert band["report"]["particle_quartets"] == result["report"]["particle_quartets"]
```

### Releasing a mapped restraint

To release several wrapped terms together, give the wrapped harmonic builder
a unique `scale_parameter="torsions"` and keep `return_report=True`. Add its
force to the target System before creating the Context. Keep the complete
builder result in `band`. On that Context, call
`change = msm.third_party.openmm.forces.set_restraint_scale(context, band, 0.25)`.
The multiplier applies to every original stiffness. Targets, widths and
the complete mapped particle inventory stay fixed. Restore the preceding
value with the same call and `change["previous_scale"]`. See the
{ref}`two-force example <Tutorial_OpenMM_Restraint_scales>` for independent
point and plane controls.

## Assigning a coordinate quantity

```python
import numpy as np
import molsysmt as msm

puw = msm.pyunitwizard
pose = puw.quantity([[1., 2., 3.], [4., 5., 6.]], 'angstrom')
molsys = msm.convert(
    puw.quantity(np.zeros((2, 2, 3)), 'nm'), to_form='molsysmt.MolSys')
msm.set(molsys, structure_indices=1, coordinates=pose)
actual = msm.get(molsys, element='atom', coordinates=True)
np.testing.assert_allclose(puw.get_value(actual, to_unit='angstrom')[0], 0.)
np.testing.assert_allclose(
    puw.get_value(actual, to_unit='angstrom')[1], [[1., 2., 3.], [4., 5., 6.]])
```

This synthetic coordinate-only example supplies no chemical identity. In an
application, use your independently copied, prepared system with its declared
atom map. A coordinate value does not create that correspondence or assign a
chemical model. Changing coordinates follows the system's ordinary interaction
invalidation contract.

## Querying a coordinate quantity

If you need a query first, XYZ provides coordinates at the **atom** level:

```python
selected = msm.get(pose, element='atom', selection=[1, 0], coordinates=True)
assert selected.shape == (1, 2, 3)
np.testing.assert_allclose(
    puw.get_value(selected, to_unit='angstrom')[0], [[4., 5., 6.], [1., 2., 3.]])
```

`msm.get(pose, coordinates=True)` defaults to `element='system'`. XYZ does not
implement that coordinate getter and raises `NotWithThisFormError`; use the
explicit atom-level query above. A numeric selection retains its requested
order and repetitions on both axes. Reordering coordinates alone does not
reorder a target molecular inventory.

XYZ accepts length quantities with shapes `(3,)`, `(n_atoms, 3)` and
`(n_structures, n_atoms, 3)`. Queries return rank-three quantities; they preserve
physical values under another application unit policy. Bare arrays without
length units and arrays with other ranks or a final dimension other than three
are not XYZ. A query result is not an independent mutable copy of its input;
use supported copy operations when you need independent editing.

:::{seealso}
:class: dropdown

{ref}`Tutorial_Form_XYZ` describes the coordinate-only form.
{func}`molsysmt.basic.get` queries attributes and
{func}`molsysmt.basic.set` assigns them to mutable systems.
:::

## Receiving one pose from OpenFF

Use this route for an {ref}`OpenFF Topology <Tutorial_Form_openff_Topology>`
whose molecules were positioned together. For example, the coordinates may
come from a call to `topology.set_positions(...)`. OpenFF stores the resulting
positions as the first conformer of each molecule. Independent conformer
generation uses the same storage, so confirm their origin before combining them.

```python
native, report = msm.convert(
    topology, to_form="molsysmt.MolSys",
    use_first_conformers=True, return_report=True,
)
if native.structures.coordinates is None:
    raise ValueError("A complete OpenFF position set is required.")
for issue in report.issues:
    print(issue.attribute, issue.reason)
```

For one molecule the first pose is available by default. To recover its full
embedded ensemble, convert the single-molecule Topology to `openff.Molecule`
with the default structure selection and `return_report=True`. The report
identifies the omitted box. An explicit `structure_indices=[0]` keeps only the
Topology's exposed pose. A periodic box can be present even if positions are
absent. Use `strict=True` to reject known losses.

(Cookbook_OpenFF_charges)=
## Checking partial charge coverage in OpenFF

An ammonium ion has a formal charge of +1 e. That tells us the net charge
of the ion, but leaves the individual partial charges undetermined.
Combine it with a second molecule whose four values in e serve as test
markers. These values illustrate transport only. This exercise uses the
OpenFF Toolkit and Recorda.

```python
import numpy as np
import molsysmt as msm
from openff.toolkit import Molecule, Topology
from openff.units import unit

ion = Molecule.from_smiles("[NH4+]")
carbonyl = Molecule.from_smiles("C=O")
carbonyl.partial_charges = np.array([0.0, -0.4, 0.15, 0.25]) * unit.elementary_charge
topology = Topology.from_molecules([ion, carbonyl])
(molsys, report), view = msm.convert(
    topology, to_form="molsysmt.MolSys", return_report=True, return_recorda=True
)
formal, partial = msm.get(molsys, element="atom", formal_charge=True, partial_charge=True)
assert sum(formal[:5]) == 1
assert np.isnan(partial[:5]).all()
np.testing.assert_allclose(partial[5:], [0.0, -0.4, 0.15, 0.25])
leg = view.operations[0]["outputs"]["conversion_path"][-1]
print(report.outcome, leg["openff_partial_charges"])
```

Recorda counts four assigned atoms and five missing values. The zero at
position 5 is an assignment. Summing only the finite values would give the
charge of the second molecule and omit the ion. Check `partial is not None`
and `np.isfinite(partial).all()` before summing the whole system.
For a selection, query positions on the global atom axis. The local atom
IDs of the two molecules both start at `"0"`.

(Cookbook_SMILES_H)=
## Comparing graphs with written and implicit hydrogen atoms

Consider methanol written two ways. The first graph has three indexed
atoms, including the H on oxygen. The second has two indexed atoms.
Use the default read when atom correspondence matters. For a comparison
of these two representations, ask the RDKit reader to turn ordinary H
atoms into counts after selecting atoms on the original axis.

```python
import molsysmt as msm

source = "smiles:[H]OC"
assert msm.get(source, n_atoms=True) == 3
graph, report = msm.convert(
    source, to_form="rdkit.Mol", remove_hs=True, return_report=True
)
assert msm.convert(graph, to_form="string:smiles") == "smiles:CO"
assert [issue.attribute for issue in report.issues] == ["n_atoms"]
assert msm.get(source, n_atoms=True) == 3

labelled = msm.convert("smiles:[2H]OC", to_form="rdkit.Mol", remove_hs=True)
assert msm.get(labelled, isotope=True)[0] == 2
```

The same option applies to a `.smi` input. The reader protects mapped H,
isotopic H, hydrides, molecular hydrogen and H needed to specify
double-bond stereo. A normalized graph can have a different atom axis.
With `strict=True`, a requested removal that changes the inventory fails.
Keep the original for comparisons tied to per-atom observations.

For an identity check that also depends on bond multiplicities, keep a
native copy made directly from the SMILES. For `smiles:CC=O`, the
{ref}`chemical audit <Tutorial_Chemical_Readiness>` reports
`["smiles_default", "smiles_explicit"]` in
`fields["covalent_multiplicity"]["basis"]`. Use that field's indices to
find the corresponding bonds. Converting through an independent RDKit
molecule loses the distinction between a written order and a syntax default.

(Cookbook_OpenFF_routes)=
## Comparing OpenFF and native exports to RDKit

Which annotations survive when you reorder a graph? This example requires
OpenFF Toolkit and RDKit. Use the dimensionless value 1.82 as a transport
marker on a formal double bond. The two atom map labels identify the
carbon and oxygen independently of their positions in the output.

```python
import molsysmt as msm
from openff.toolkit import Molecule

source = Molecule.from_smiles("[CH2:7]=[O:12]")
source.bonds[0].fractional_bond_order = 1.82
molsys, report = msm.convert(source, to_form="molsysmt.MolSys", return_report=True)
assert "atom_map" in {issue.attribute for issue in report.issues}
for item in (source, molsys):
    rd = msm.convert(item, to_form="rdkit.Mol", selection=[3, 1, 0, 2])
    bond = rd.GetBondBetweenAtoms(1, 2)
    assert bond.GetBondTypeAsDouble() == 2
    assert bond.GetDoubleProp("fractional_bond_order") == 1.82
    print([atom.GetAtomMapNum() for atom in rd.GetAtoms()])
```

The direct route gives `[0, 12, 7, 0]`. RDKit uses zero for an unlabelled
atom. The route through MolSys gives four zeros because the native
inventory omits those labels. Use the direct route if you need the
map. To guard against its loss, request `strict=True` on the first
conversion. Preserve all hydrogen atoms and stereo references when
checking the return to OpenFF.

Now use the same molecule inside an OpenFF Topology. Compare the
{ref}`preflight <Tutorial_Get_Conversion_Report>` with the executed steps.
This check also requires Recorda.

```python
topology = source.to_topology()
before = msm.get_conversion_report(topology, to_form="rdkit.Mol")
assert "atom_map" in {issue.attribute for issue in before.issues}
(rd, after), view = msm.convert(
    topology, to_form="rdkit.Mol", return_report=True, return_recorda=True
)
assert after == before
steps = view.operations[0]["outputs"]["conversion_path"]
assert [step["target_form"] for step in steps] == ["molsysmt.MolSys", "rdkit.Mol"]
assert all(atom.GetAtomMapNum() == 0 for atom in rd.GetAtoms())
```

The first step already omits the labels. If your analysis needs them,
retain the original molecule and use its direct export.

Use `structure_indices=[2, 0, 2]` when choosing those positions from an
OpenFF Molecule with at least three conformers. Conversion back to
`openff.Molecule` with the full inventory retains the original properties
and atom metadata. The result contains independent conformer arrays.

Use `selection` when you want SMILES for a fragment. The report identifies
omitted conformers and charges. RDKit writes the selected atom map numbers;
the OpenFF SMILES route emits unmapped text. Keep the RDKit molecule or the
native system for isotope-labelled atoms, since OpenFF cannot represent
their explicit isotope labels.

## Matching atoms to their groups

Use an explicit atom selection to keep the correspondence between positions,
atom IDs and parents in a modular {ref}`H5MSM file <Tutorial_Form_file_h5msm>`.

```python
rows = msm.get(
    path, element="atom", selection=[2, 0, 2],
    atom_id=True, group_index=True, chain_id=True, output_type="dictionary",
)
assert rows["group_index"][0] == rows["group_index"][2]
```

An atom can have a chain and no group. Keep the `None` entry in the
group index list when matching the rows. For the distinct groups alone,
use `msm.select(path, "atom_index in [0, 2]", element="group")`.

## Reading a pose with its chemical assignments

For an {ref}`H5MSM path <Tutorial_Form_file_h5msm>` with assigned structures,
ask for the pose, charges and labels in one call. This example selects the
second structure and repeats the third atom.

```python
data = msm.get(
    path, element="atom", selection=[2, 0, 2], structure_indices=[1],
    chemical_state="structure", atom_id=True, coordinates=True,
    formal_charge=True, output_type="dictionary",
)
```

The coordinate shape is `(1, 3, 3)` for a complete pose. The first and
last labels and charges refer to the same source atom. A selection spanning
different assigned states raises an error. To specify the chemistry
independently of the selected pose, pass its integer state index.
