(Tutorial_Crystal_neighbors)=
# Crystal symmetry and neighbors

*Reading crystal operations and mapping nearby occurrences of asymmetric-unit atoms.*

Start with the original PDB file or its parsed `PDBFileHandler`. The crystal
operators come from REMARK 290 SMTRY. The cell basis comes from SCALE when
present, or from CRYST1 in conventional PDB coordinates. Biological assembly
operators describe a different construction.

An identity SCALE alongside six blank CRYST1 cell fields leaves the box
unset. You can inspect explicit symmetry operations in that case.
Translating images across unit cells requires a box.

```python
import molsysmt as msm

molsys = msm.systems["T4 lysozyme L99A"]["181l.pdb"]
symmetry = msm.pbc.get_crystal_symmetry(molsys)
neighbors = msm.pbc.get_crystal_neighbors(
    molsys, "12 angstrom", selection='atom_name == "CA"', lattice_shell=1,
)
assert symmetry["space_group"] == "P 32 2 1"
assert len(neighbors) == 5
assert sum(len(image["atom_indices"]) for image in neighbors) == 138
```

The cutoff measures distance in Cartesian space from each candidate atom to
any selected target atom in the reference asymmetric unit. Omit `selection_2`
to reuse the source selection for the target. Each copy records its original
operation identifier, signed integer lattice shift, and structure index. The
original atom indices label the transformed coordinates in nm. Two copies can
contain occurrences of the same source atom.

A shell of one enumerates `-1`, `0`, and `1` along each lattice axis. This is
the shell used by the example. A shell of two finds six more Cα occurrences in
181L. Choose the shell for the desired cutoff, coordinate span and placement.
Set `include_identity=True` when the result should also include the
undisplaced asymmetric unit.

Explicit operations can be read without a cell. Finding neighboring copies
requires a valid cell. Files that declare only a space-group name need an
operation provider outside this PDB reader's scope.

## API reference

```{eval-rst}
.. autofunction:: molsysmt.pbc.get_crystal_symmetry
.. autofunction:: molsysmt.pbc.get_crystal_neighbors
```
