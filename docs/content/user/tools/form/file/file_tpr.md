(Tutorial_Form_file_tpr)=
# file:tpr

A GROMACS TPR file holds a compiled run input. MolSysMT's experimental form
supports byte-preserving copies, header queries and structural projection.
The native Rust reader projects the body of release-tagged TPX versions
133–138, generations 28 and 29.

```python
import molsysmt as msm

molsys = msm.convert("topol.tpr")
trajectory = msm.convert(["topol.tpr", "trajectory.xtc"],
                         structure_indices=[2, 0, 2])
```

Supply trajectory files in the original TPR particle order. A `MolSys`
contains the atom, group and molecule inventory, explicit compiled chemical
edges, and available initial coordinates, velocities and box. It preserves
the source order for inventory selections and the requested structure order
when paired with a trajectory. Use `molsysmt.Topology` for inventory or
`molsysmt.Structures` for geometry alone. Coordinates and boxes use nm,
and velocities use nm/ps. Group numbers retain their insertion code.

Header queries such as `msm.get(path, n_atoms=True)` also work on older
files within the header reader's supported version range.

Keep the original file for a runnable model, including alchemical
assignments, force-field parameters and integrator settings. Structural
conversion records the reader, version and output particle correspondence
when Recorda is active.

## Preparing a runnable TPR

Use `msm.third_party.gromacs.prepare_tpr()` with one prepared native molecule,
an explicit `.mdp` file, and either a complete native particle parameter table
or the index of a saved parameter set. Install the optional GROMACS executable
in your active environment. The default command is `gmx`. Use `executable=`
to select another build, such as `gmx_d`.

```python
result = msm.third_party.gromacs.prepare_tpr(
    molsys, "run.tpr", "run.mdp", parameter_set_index=0, structure_index=0,
)
print(result["report"]["effective_settings"]["integrator"])
```

The compiler uses the selected structure's coordinates, available velocities,
and periodic cell. Provide the box for periodic settings. The native topology
export profile requires one connected molecule with explicit particle terms,
Lorentz–Berthelot mixing, and empty site and constraint tables. Set `gen-vel = no`
to use this profile. GROMACS must produce a TPR version that the native reader
can verify. The destination must be a new file.

Keep `atom_map` to project data in either direction between the native atoms
and the compiled particles. `grompp_mdp` contains the preprocessor's MDP output.
`effective_mdp` and `report["effective_settings"]` describe the compiled TPR.
Keep the original MDP for recompilation. See {ref}`Cookbook_Copying_Disk_Systems`
for a recipe that saves the evidence alongside the TPR.
