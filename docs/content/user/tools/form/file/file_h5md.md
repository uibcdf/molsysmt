(Tutorial_Form_file_h5md)=

# file:h5md

Use the experimental H5MD reader to open trajectories with one fixed
particle population and explicit step arrays. It reads H5MD 1.0 and
the H5MD 1.1 profile used by GROMACS test files.

```python
import molsysmt as msm

structures = msm.convert(
    "trajectory.h5md",
    to_form="molsysmt.Structures",
    structure_indices=[2, 0, 2],
)
```

The reader preserves the requested structure and atom order, including
repeated indices. Use `atom_index` and `structure_index` for source
positions and `structure_id` for the stored steps. The reader projects
positions and boxes in nm, sample times in ps
and velocities in nm/ps if they align with the selected position samples.
It can read fixed or structure-dependent boxes. It uses explicit units
when supplied. For files declaring GROMACS as creator, the default units
are nm, ps and nm/ps.

When the trajectory and TPR share the same particle order, combine them to
retain the compiled inventory and chemical connectivity when saving H5MSM.

```python
molsys = msm.convert(["run.tpr", "trajectory.h5md"], structure_indices=[2, 0, 2])
msm.convert(molsys, to_form="selected.h5msm")
```

This projection covers structural series. The file's force samples and
H5MD-specific connectivity stay in the source. Recorda reports velocity
coverage and the number of force samples outside the projection.
Use `msm.Iterator` with `chunk=` for bounded reads.
