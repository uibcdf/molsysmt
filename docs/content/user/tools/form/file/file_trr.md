(Tutorial_Form_file_trr)=
# file:trr

A GROMACS TRR file can store positions, box vectors, velocities and forces
in single or double precision. It also stores simulation time, step labels
and the alchemical lambda value. MolSysMT reads the trajectory with its Rust
codec. Pair the file with a topology in the same atom order when you need
atom names, groups or chemistry.

Use `atom_index` and `structure_index` to read positions in the trajectory.
`structure_id` reports the stored step labels.

```python
import molsysmt as msm

source = msm.systems["rhodopsin"]["md_1u19.trr"]
molsys = msm.convert(source, to_form="molsysmt.Structures",
                     structure_indices=[2, 0, 2])
```

The native projection preserves available coordinates and boxes in nm,
velocities in nm/ps, time in ps and the original step labels. The scalar
columns `trr_lambda` and `trr_precision_bytes` retain the stored values.
Select structures with consistent availability for each of the coordinate,
velocity and box series.

To write `Structures` or a `MolSys` to TRR, use `msm.convert(molsys,
to_form=destination)` with a new path ending in `.trr`. New structures use
double precision and lambda zero unless the corresponding columns are
provided. Omitted steps and times use the positions in the output.

Force vectors are available from the low-level TRR handler in
kJ/(mol·nm) with explicit coverage.

## Saving a selection as TRR

Use `msm.extract()` or `msm.convert()` to write selected records directly to a
new TRR file. Both selection axes must be nonempty.

```python
msm.extract(source, structure_indices=[2, 0, 2], output_filename="selected.trr")
path, report = msm.convert(source, to_form="atoms.trr", atom_indices=[3, 1],
                           structure_indices=[2, 0, 2], return_report=True)
```

A structure-only selection copies each record byte for byte in the requested
order, including repetitions. When you select atoms, coordinates, velocities
and forces follow the same atom indices. The original precision, step, time,
lambda, box and availability of each vector field are preserved.

The virial and pressure describe the full source atom set. They are retained
for permutations of that complete set. If a selection changes the set or
repeats atoms, these blocks are omitted and the conversion report identifies
the loss. Use `strict=True` with `msm.convert()` to reject such a loss before
writing. An atom selection fails if omitting the tensors would leave a record
without any real-valued blocks. When Recorda capture is enabled, it records the
selection order, output size and field coverage.

See {ref}`Cookbook_Copying_Disk_Systems` for ownership of whole-file copies
and selected outputs.
