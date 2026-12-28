(Cookbook_Comparing_Coordinate_Endpoints)=
# Comparing coordinate endpoints

*Checking distances and neighbors across independent coordinate sets.*

Use independent source objects when the coordinates describe different systems.
Use structure indices to address observations within each system. Keep both
index spaces explicit when interpreting the results.

```python
import numpy as np
import molsysmt as msm
from molsysmt.native import Structures
puw = msm.pyunitwizard
xyz = np.array([[[0., 0., 0.], [1., 0., 0.], [4., 0., 0.]],
                [[1., 0., 0.], [2., 0., 0.], [5., 0., 0.]]])
molsys = Structures(coordinates=puw.quantity(xyz, 'nm'))
molsys_2 = Structures(coordinates=puw.quantity(xyz + [10., 0., 0.], 'nm'))
```

Pair the selected structures positionally. A repeated structure index reuses that
observation; it does not identify a different system.

```python
matrix = msm.structure.get_distances(molsys, selection=[0],
    molecular_system_2=molsys_2, selection_2=[1, 2],
    structure_indices=[1, 0, 1], structure_indices_2=[1, 0, 1], pbc=False)
np.testing.assert_allclose(puw.get_value(matrix, to_unit='nm')[:, 0],
                           [[11., 14.]] * 3)
neighbors, distances = msm.structure.get_neighbors(molsys, selection=[0],
    molecular_system_2=molsys_2, selection_2=[0, 1], n_neighbors=1, pbc=False)
np.testing.assert_array_equal(neighbors, np.zeros((2, 1, 1), dtype=int))
np.testing.assert_allclose(puw.get_value(distances, to_unit='nm'), 10.)
```

The first returned neighbor index is local target position zero, even though it
has the same number as a primary atom index. The target remains a separate source.
For contacts within one source, choose its second structure list explicitly:

```python
contacts = msm.structure.get_contacts(molsys, selection=[0], selection_2=[1, 2],
    threshold='1 nm', pbc=False, cell_list=False, use_gpu=False)
np.testing.assert_array_equal(contacts, [[[True, False]], [[True, False]]])
```

For a source with group membership, use `output_type="sorted pairs"` and
`output_indices="group"` to compare the same contacts at group granularity.
Each result is a list of unique source group-index pairs in the orientation
of the explicit endpoints. Choose atom endpoints for this projection.

For an MDAnalysis Universe with at least two structures, compare spatial
matches by passing one structure position at a time. This uses each selected
structure's cell where the provider applies periodic geometry and leaves the
Universe cursor at its original position.

```python
matches = [
    msm.select(universe, "around 4 index 0", syntax="MDAnalysis", structure_indices=[i])
    for i in [0, 1]
]
```

To inspect the atoms selected in the second structure with VMD, format those
resolved positions as a VMD expression. Use it on an inventory with the same
atom ordering. The expression identifies the atoms selected at that position.

```python
vmd_selection = msm.select(universe, matches[1], to_syntax="VMD")
```

To find the atoms named `CA` separately in another inventory, translate the
name rule itself. The receiving system evaluates its own names and positions.

```python
ca_query = msm.select(selection='atom_name == "CA"', syntax="MolSysMT", to_syntax="VMD")
```

## Keep the original group pairs across structures

In Trp-Cage, compare groups 4 and 15 in structures 1 and 2. Repeat
structure 1 to check that the output follows the requested order.

```python
import molsysmt as msm

molsys = msm.convert(msm.systems["Trp-Cage"]["1l2y.pdb"], get_missing_bonds=True)
a, b = msm.get(molsys, element="group", selection=[4, 15], atom_index=True,
               get_missing_bonds=False)
options = dict(selection=a, selection_2=b, structure_indices=[1, 2, 1],
               threshold="4 angstroms", pbc=False)
pairs, distances = msm.structure.get_neighbors(
    molsys, **options, output_type="pairs", output_indices="group"
)
assert pairs == [[[4, 15]], [], [[4, 15]]]
rows = msm.structure.get_group_contacts(molsys, **options)["structures"]
assert [row["group_pairs"].tolist() for row in rows] == pairs
assert rows[0]["counts"].tolist() == rows[2]["counts"].tolist()
```

In structure 1 the closest selected atoms lie about 0.37455 nm apart.
In structure 2 the closest approach exceeds the cutoff. Its empty
distance vector keeps the second position in the result.

With PBC, the primary source supplies the box. Compound centers use the supplied
positions; reconstruct participants before taking a center when they span periodic
images. For large distance outputs, consume disk-backed handles in blocks and
clean them up. Dense contacts require a resident map and coordinate workspace.
See {ref}`user-tools-distance-family` for output, empty-input and error contracts.
