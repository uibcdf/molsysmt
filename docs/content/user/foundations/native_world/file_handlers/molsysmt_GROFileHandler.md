(user-foundations-native-world-file-handlers-molsysmt-grofilehandler)=
# GROFileHandler

`molsysmt.native.GROFileHandler` is the native low-level reader for a GROMACS
GRO coordinate entry. Its current writer is not implemented.

## Overview and Handler Role

The handler loads the source text into a resident buffer and parses the **first
entry**. It is a single-entry reader, not a streaming trajectory reader. It
retains atom/group labels, fixed-width coordinates, optional velocities and
three- or nine-value periodic boxes. GRO positions are in nm and velocities
in nm/ps. The reader infers the field width from the coordinate columns
and represents a nine-value box by three row vectors. If only some atoms have
velocity vectors, missing rows use NaN. Explicit zero vectors remain zero.
The [GROMACS format reference](https://manual.gromacs.org/current/reference-manual/file-formats.html#gro)
describes the external record layout.

## Class Attributes and Parsed Records

Parsed fields live under `handler.entry`, not directly on the handler:

| Attribute / Property | Data Type | Description |
| :--- | :--- | :--- |
| **`file`** | `io.StringIO` | Resident source stream; its owner closes it. |
| **`entry.header`** | str | First entry's title line. |
| **`entry.time`** | quantity or None | Time in ps from an available `t=` title field. |
| **`entry.step`** | int or None | Step from an available `step=` title field. It supplies the native structure ID. |
| **`entry.n_atoms`** | int | Atom count declared by the entry. |
| **`entry.atom_names`, `entry.atom_ids`** | arrays | Deposited atom labels; native conversion normalizes IDs to strings. |
| **`entry.group_names`, `entry.group_ids`** | arrays | Group labels, distinct from zero-based indices. |
| **`entry.coordinates`** | quantity | Parsed atom positions in nm. |
| **`entry.velocities`** | quantity or None | Optional velocities in nm/ps. |
| **`entry.box`** | quantity | Three row vectors in nm. |

There is no public `handler.content`, `handler.title` or `handler.n_atoms`
attribute. Raw entry quantities retain their declared GRO units (nm and nm/ps),
independently of the active output-unit policy. Request higher-level quantities
and selections through
{func}`molsysmt.basic.get` or convert to a native molecular system.

## Practical Usage and Streaming Workflow

```python
from contextlib import closing
import molsysmt as msm
from molsysmt.native import GROFileHandler

path = msm.systems['rhodopsin']['md_1u19.gro']
with closing(GROFileHandler(path)) as handler:
    with closing(msm.copy(handler)) as copied:
        assert copied is not handler
        coordinates = msm.get(
            copied, selection=[0, 1], structure_indices=[0], coordinates=True
        )
        assert coordinates.shape == (1, 2, 3)
    assert not handler.file.closed
assert handler.file.closed and copied.file.closed
```

Default identity conversion, `copy` and whole-handler `extract` create an
independent resident buffer and parsed entry. `contextlib.closing` closes each
buffer deterministically, including when a nested operation raises; the handler
itself does not implement context-manager methods. A caller-supplied `StringIO`
is borrowed directly and is closed by `handler.close()`.

Closing or editing the copy does
not close or change the original. Explicit `copy_if_all=False` permits aliasing.
Handler subset extraction and handler writing remain unsupported; convert to
`MolSys` or `Structures` to work with native selections.

## Performance and I/O Invariants

The registered addition, merge, structure-append and structure/topology iterator
hooks are unavailable; the setter module has no editing routes. Their presence
in an adapter module does not mean those operations are supported. `dump()`
produces no records. Convert to an appropriate supported native form to edit.

For public iteration, {class}`molsysmt.basic.Iterator` takes a resident
snapshot of the first entry. Request `element="group", molecule_index=True`
for the molecule owning each group. With `coordinates=True`, repeating
structure zero repeats the same stored positions. The cursor leaves a
caller-owned handler open. A file path uses a temporary buffer.

The resident buffer and parsed entry are loaded eagerly; a selected public
coordinate query may construct resident structures before selecting its result.
A small result does not establish a bounded input working set. No large-file or
streaming performance claim follows from the class name. Native GRO conversion
reads one entry, including the optional velocities. For concatenated coordinate
structures, use the existing MDTraj/OpenMM provider routes and inspect their
supported attributes rather than assuming every GRO form retains every field.

### Connectivity and conversions

GRO declares labels and coordinates, but no covalent bonds. The native conversion
uses {func}`molsysmt.build.get_missing_bonds` unless `get_missing_bonds=False`.
Inference occurs on the complete first entry before atom extraction. Consecutive
groups with equal IDs remain distinct when their names differ. Candidate bonds
carry inferred evidence and the graph has partial coverage when they are added.

Molecule ownership is inferred independently of candidate bonds. Each
recognized POPC, DOPC, DSPC or DMPC group starts a separate molecule,
including with `get_missing_bonds=False`. A shared chain or entity can
contain many copies. Use a matching TOP for explicit molecule boundaries,
especially for lipids that span multiple groups. GRO has no molecule table.

Supply `from_naming_scheme='amber'` to {func}`molsysmt.basic.convert` only when
Amber is the source group-name convention. Native file/handler readers apply
this declaration before classifying groups or inferring candidate bonds.
The file-to-MDTraj routes use it for the same initial connectivity inference
while retaining their coordinate-series reading. Without a declaration,
ambiguous names such as ASH/GLH remain unknown and are excluded from inference;
the `.gro` extension does not imply a convention. A global declaration is not
appropriate for a file mixing naming schemes. See
{ref}`user-foundations-group-naming-schemes` for mixed-group metadata and limits.

The file-to-OpenMM Topology and Modeller bridges reuse native conversion and
extraction. Selected atom labels, inferred bonds and coordinates use the same
native source order, and the periodic box is retained. These native-backed file
bridges have the same first-entry scope; Modeller represents one structure.

The file-to-MDTraj Topology/Trajectory bridges use the existing native connectivity
policy. MDTraj reads the coordinate series, available times and boxes. Nonconsecutive
structure lists retain requested geometry; MDTraj's own lengths use nm and time
uses ps. Its output does not retain native chemical-state evidence.

Reading attributes or converting a caller-owned `mdtraj.GroTrajectoryFile` uses
independent read cursors and leaves the original iteration position unchanged.
Its public copy opens a new cursor at the **beginning of the same backing file**
with independent mutable topology; it does not duplicate file bytes or the
original cursor position. Closing a copied cursor leaves the original open.
This coordinate-oriented form does not declare the native handler's full set
of topological attributes or velocity data. When converting an
`openmm.GromacsGroFile` to MolSys, atom extraction is applied once to topology
and coordinates together, preserving their correspondence.
