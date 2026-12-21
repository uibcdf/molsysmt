(Tutorial_Form_file_tpr)=
# file:tpr

A GROMACS TPR file holds a compiled run input. MolSysMT's experimental form
supports byte-preserving copies, header queries and structural projection.
The native Rust reader projects the body of release-tagged TPX versions
133–140, generations 28 and 29. TPX 140 was checked against GROMACS GitLab
`main` at revision `05a553da8`.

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

Use `msm.third_party.gromacs.prepare_tpr()` with a prepared native system,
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
export profile requires explicit particle terms, Lorentz–Berthelot mixing,
and one connected component per populated molecule. Single-particle ions are
supported. Intramolecular distance constraints are explicit. Rigid three-atom
waters with symmetric O–H targets, an H–H target and no harmonic terms use
SETTLE. Intermolecular overrides and virtual sites are outside this profile.
Use `constraints = none` in the MDP to retain the supplied constraint
inventory without adding automatic constraints, and `gen-vel = no` to
preserve the source velocities. The destination must be a new file.

Keep `atom_map` to project data in either direction between the native atoms
and the compiled particles. `grompp_mdp` contains the preprocessor's MDP output.
`occurrence_map` gives both directions for groups and molecule copies, with
`-1` for empty source occurrences. The TOP reuses definitions for identical
local atom and parameter tables. Each occurrence keeps its own particle rows.
`effective_mdp` and `report["effective_settings"]` describe the compiled TPR.
Keep the original MDP for recompilation. See {ref}`Cookbook_Copying_Disk_Systems`
for a recipe that saves the evidence alongside the TPR.

## Importing the compiled particle parameters

```python
result = msm.third_party.gromacs.import_tpr_parameters("run.tpr")
molsys = result["molecular_system"]
particles = msm.get(molsys, particle_parameters=True)
msm.convert(molsys, to_form="with_parameters.h5msm")
```

The native Rust reader imports molecule occurrences in file order with one
massive atom per particle, equal A/B assignments, harmonic terms, periodic
proper and improper torsions, exclusions, listed pairs and explicit distance
constraints. Each SETTLE term supplies three distance targets. The reader checks the
compiled 12-6 type matrix against Lorentz–Berthelot mixing. Zero Lennard–Jones
coefficients use zero sigma and epsilon. The result keeps the original TPR
order and includes an atom map and a report. Compiled virtual sites and
intermolecular terms are rejected on the portable import route.
Use the original TPR for the full simulation settings and the native table
for storage or inspection of the imported terms.

## Evaluating the compiled model on CPU

```python
energy = msm.molecular_mechanics.get_potential_energy("run.tpr", engine="GROMACS")
forces = msm.molecular_mechanics.get_forces(
    "run.tpr", engine="GROMACS", selection=[5, 0, 5],
)
```

The CPU runner evaluates the initial geometry at time zero for static,
nonalchemical TPRs. Energy is the total. Force selection gathers rows from the full
calculation in requested order and preserves repetitions. For force
readback, use a TPR compiled with positive `nstfout`. To request an explicit
CLI executable or retrieve energy and forces in one run, use
`msm.third_party.gromacs.evaluate_tpr("run.tpr", executable="gmx_d")`.

### Evaluating a trajectory with the compiled model

Pass a trajectory and zero-based structure indices to get one energy and one
force array for each requested structure. One GROMACS CPU process evaluates
the entire selection in the requested order. This example returns structure 2,
structure 0, and another observation of structure 2.

```python
import molsysmt as msm

demo = msm.systems["187L GROMACS"]
result = msm.third_party.gromacs.evaluate_tpr(
    demo["187l.tpr"],
    trajectory=demo["187l.trr"],
    structure_indices=[2, 0, 2],
    executable="gmx_d",
)
energies = result["potential_energy"]
forces = result["forces"]
```

To open the bundled compressed trajectory with the same topology, use
`msm.convert([demo["187l.tpr"], demo["187l.xtc"]], structure_indices=[2, 0, 2])`.
The bundled `187l.top` contains the standalone GROMACS topology. Both
trajectories contain the same three samples.

The trajectory must contain all TPR particles. Use the compiled particle order
or pass the `atom_map` from `prepare_tpr()` to use the original atom order.
Forces follow the trajectory atom order. Each structure of a periodic system
needs a valid box. The report includes source indices, times and boxes when
available. GROMACS uses temporary observation times to match energy and force
records. This is a single-point evaluation with the same Hamiltonian at every
structure. Use a batch that fits `msm.configure.max_ram_usage`.
