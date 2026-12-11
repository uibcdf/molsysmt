"""Fixed-environment mechanics for the experimental peptide refinement profile."""

import json
import random
import sys
from hashlib import file_digest, sha256
from pathlib import Path
from time import monotonic

import numpy as np

from molsysmt import pyunitwizard as puw
from molsysmt.structure._tetrahedral_geometry import signed_tetrahedral_volume_times_six

CALLER = "molsysmt.build.model_missing_loop"
BACKBONE = frozenset(("N", "CA", "C", "O"))

STEREOCHEMISTRY_MODE = "stereochemistry_restraints"
PH = 7.0
HYDROGEN_SEED = 711
OBSTACLE_DISTANCE_NM = 0.20
OBSTACLE_STIFFNESS = 5000.0  # kJ/(mol nm^2)
OMEGA_STIFFNESS = 100.0  # kJ/mol for an OpenMM periodic torsion of order one
STEREOCHEMISTRY_OMEGA_STIFFNESS = 2000.0  # kJ/mol for a periodic torsion of order one
CA_VOLUME_STIFFNESS = (
    1000.0  # kJ/mol for the signed volume divided by its initial value
)


def _verify_coordinates(actual, expected):
    if not np.array_equal(actual, expected):
        raise ValueError(
            "Mechanical preparation or refinement changed fixed coordinates."
        )


def graft_sha256(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def prepare(assembled, generated, *, complete_fixed_termini=False):
    import molsysmt as msm

    atoms, groups = assembled.topology.atoms, assembled.topology.groups
    supported = groups.group_type.take(atoms.group_index).isin(["amino acid", "water"])
    supported = supported.to_numpy(dtype=bool)
    bonds = assembled.chemical_states.get_bonds()[["atom1_index", "atom2_index"]]
    endpoints = supported[bonds.to_numpy(dtype=int)]
    if not supported[generated].all() or np.any(endpoints[:, 0] != endpoints[:, 1]):
        raise ValueError(
            "The mechanical subset would omit generated atoms or cut bonds."
        )

    kept = np.flatnonzero(supported)
    physical = msm.extract(assembled, selection=kept)
    original = puw.get_value(assembled.structures.coordinates, to_unit="nm")[0]
    _verify_coordinates(
        puw.get_value(physical.structures.coordinates, to_unit="nm")[0], original[kept]
    )
    if physical.topology.atoms.atom_id.tolist() != atoms.atom_id.iloc[kept].tolist():
        raise ValueError("The mechanical subset changed its atom correspondence.")

    original_to_physical = np.arange(len(kept))
    completed_fixed_atoms = 0
    if complete_fixed_termini:
        repair = msm.build.add_missing_terminal_cappings(
            physical, pH=PH, keep_ids=True, return_report=True
        )
        physical = repair["molecular_system"]
        original_to_physical = repair["report"]["source_to_output_atom_indices"]
        if (original_to_physical < 0).any():
            raise ValueError("Mechanical preparation removed an observed atom.")
        completed_fixed_atoms = physical.topology.n_atoms - len(kept)

    random.seed(HYDROGEN_SEED)
    preparation = msm.build.add_missing_hydrogens(
        physical, pH=PH, engine="OpenMM", return_report=True
    )
    hydrated = preparation["molecular_system"]
    report = preparation["report"]
    correspondence = report["atom_map"]["source_to_output_atom_indices"]
    if (correspondence < 0).any():
        raise ValueError("Hydrogen addition changed the retained atom inventory.")
    hydrated_xyz = puw.get_value(hydrated.structures.coordinates, to_unit="nm")[0]
    _verify_coordinates(
        hydrated_xyz[correspondence[original_to_physical]], original[kept]
    )
    atom_to_particle = np.full(len(original), -1, dtype=np.int64)
    atom_to_particle[kept] = correspondence[original_to_physical]
    topology = msm.convert(hydrated, to_form="openmm.Topology")
    observed = [
        (a.name, a.id, a.residue.index, a.residue.chain.index) for a in topology.atoms()
    ]
    expected = list(
        hydrated.topology.atoms[
            ["atom_name", "atom_id", "group_index", "chain_index"]
        ].itertuples(index=False, name=None)
    )
    if observed != expected:
        raise ValueError(
            "The OpenMM topology changed the prepared particle correspondence."
        )

    obstacle_indices = np.flatnonzero(~supported & atoms.atom_type.ne("H").to_numpy())
    omitted = np.unique(atoms.group_index.iloc[np.flatnonzero(~supported)])
    return dict(
        topology=topology,
        carrier=hydrated,
        coordinates_nm=hydrated_xyz,
        atom_to_particle=atom_to_particle,
        added_hydrogens=report["generated_output_atom_indices"],
        hydrogen_parents=report["generated_parent_output_atom_indices"],
        hydrogen_variants=report["selected_group_variants"],
        obstacle_coordinates_nm=original[obstacle_indices],
        obstacle_groups=groups.group_name.iloc[omitted].tolist(),
        omitted_groups=groups.group_name.iloc[
            np.setdiff1d(omitted, atoms.group_index.iloc[obstacle_indices])
        ].tolist(),
        completed_fixed_atoms=completed_fixed_atoms,
    )


def add_fixed_obstacles(system, movable_heavy_particles, centers):
    from openmm import CustomExternalForce

    if not len(centers):
        return
    force = CustomExternalForce(
        "0.5*k*max(0,rmin-r)^2; r=sqrt((x-x0)^2+(y-y0)^2+(z-z0)^2+1e-12)"
    )
    force.addGlobalParameter("rmin", OBSTACLE_DISTANCE_NM)
    force.addGlobalParameter("k", OBSTACLE_STIFFNESS)
    for name in ("x0", "y0", "z0"):
        force.addPerParticleParameter(name)
    for index in movable_heavy_particles:
        for center in centers:
            force.addParticle(int(index), center)
    force.setForceGroup(31)
    system.addForce(force)


def add_omega_restraints(
    system, atom_to_particle, geometry, *, stiffness=OMEGA_STIFFNESS
):
    from openmm import PeriodicTorsionForce

    quartets = atom_to_particle[geometry["atom_quartets"]]
    if (quartets < 0).any():
        raise ValueError(
            "A peptide restraint references an atom outside the force field."
        )
    force = PeriodicTorsionForce()
    for quartet, omega in zip(quartets, geometry["omega"], strict=True):
        nearest_planar = 0.0 if abs(omega) < np.pi / 2 else np.pi
        # OpenMM's 1+cos(theta-phase) reaches its minimum at phase+pi.
        force.addTorsion(*map(int, quartet), 1, nearest_planar - np.pi, stiffness)
    force.setForceGroup(30)
    system.addForce(force)


def add_ca_volume_restraints(system, assembled, generated, atom_to_particle, xyz):
    """Restrain each generated non-glycine C-alpha to its initial signed volume."""
    from openmm import CustomCompoundBondForce

    from molsysmt.structure import get_alpha_carbon_chirality

    groups = np.unique(assembled.topology.atoms.group_index.iloc[generated])
    chirality = get_alpha_carbon_chirality(assembled, groups, structure_indices=0)
    selected = chirality["status"][0] != "achiral_glycine"
    if not selected.any():
        return
    if np.any(chirality["sign"][0, selected] != 1):
        raise ValueError("Chirality restraints require an initial L C-alpha geometry.")

    quartets = atom_to_particle[chirality["atom_indices"][selected]]
    if (quartets < 0).any():
        raise ValueError(
            "A chirality restraint references an atom outside the force field."
        )
    volumes = signed_tetrahedral_volume_times_six(xyz[quartets])
    force = CustomCompoundBondForce(
        4,
        "0.5*k_ca*(v/v0-1)^2;"
        "v=ax*(by*cz-bz*cy)+ay*(bz*cx-bx*cz)+az*(bx*cy-by*cx);"
        "ax=x2-x1; ay=y2-y1; az=z2-z1;"
        "bx=x3-x1; by=y3-y1; bz=z3-z1;"
        "cx=x4-x1; cy=y4-y1; cz=z4-z1",
    )
    force.addGlobalParameter("k_ca", CA_VOLUME_STIFFNESS)
    force.addPerBondParameter("v0")
    for quartet, volume in zip(quartets, volumes, strict=True):
        force.addBond(list(map(int, quartet)), [float(volume)])
    force.setForceGroup(29)
    system.addForce(force)


def relax(assembled, report, prepared, mode, iterations):
    from openmm import app

    import molsysmt as msm

    resources = msm.molecular_mechanics.get_engine_forcefield(
        "AMBER14", water_model="TIP3P"
    )
    forcefield = app.ForceField(*resources)
    system = forcefield.createSystem(
        prepared["topology"],
        nonbondedMethod=app.NoCutoff,
        constraints=None,
        rigidWater=False,
    )
    generated = report["generated_atom_indices"]
    positions_before = prepared["coordinates_nm"]
    atom_map = prepared["atom_to_particle"]
    heavy = atom_map[generated]
    if mode == "sidechains":
        names = assembled.topology.atoms.atom_name.iloc[generated]
        moving_heavy = heavy[~names.isin(BACKBONE).to_numpy()]
    else:
        moving_heavy = heavy
    attached_hydrogens = prepared["added_hydrogens"][
        np.isin(prepared["hydrogen_parents"], moving_heavy)
    ]
    mobile = np.concatenate([moving_heavy, attached_hydrogens])
    fixed = np.setdiff1d(np.arange(len(positions_before)), mobile)
    add_fixed_obstacles(system, moving_heavy, prepared["obstacle_coordinates_nm"])
    if mode == "omega_restraints":
        add_omega_restraints(system, atom_map, report["geometry"])
    elif mode == STEREOCHEMISTRY_MODE:
        add_omega_restraints(
            system,
            atom_map,
            report["geometry"],
            stiffness=STEREOCHEMISTRY_OMEGA_STIFFNESS,
        )
        add_ca_volume_restraints(
            system, assembled, generated, atom_map, positions_before
        )

    if not len(mobile):
        raise ValueError("The loop refinement profile has no mobile particles.")
    carrier = prepared["carrier"]
    axis = np.arange(len(positions_before), dtype=np.int64)
    atoms = carrier.topology.atoms
    particle_map = dict(
        schema="molsysmt.atom_map@1", n_source_atoms=len(axis), n_output_atoms=len(axis),
        source_to_output_atom_indices=axis, output_to_source_atom_indices=axis,
        source_atom_ids=atoms.atom_id.to_numpy(), source_atom_names=atoms.atom_name.to_numpy(),
    )
    model = {
        "system": system,
        "coordinates": puw.quantity(positions_before, "nm"),
        "report": {
            "atom_map": particle_map,
            "forcefield": "AMBER14", "water_model": "TIP3P", "recipe_files": resources,
            "physical_group_types": ["amino acid", "water"],
            "obstacle_only_group_names": prepared["obstacle_groups"],
            "omitted_group_names": prepared["omitted_groups"],
        },
    }
    result = msm.molecular_mechanics.potential_energy_minimization(
        carrier, mobile_selection=mobile, prepared_model=model, platform="CPU",
        platform_properties={"Threads": "1", "DeterministicForces": "true"},
        max_iterations=iterations, return_report=True,
    )
    changed = puw.get_value(result["molecular_system"].structures.get_coordinates(), to_unit="nm")[0]
    _verify_coordinates(changed[fixed], positions_before[fixed])
    coordinates = puw.get_value(assembled.structures.coordinates, to_unit="nm").copy()
    coordinates[0, generated] = changed[heavy]
    relaxed = assembled.copy()
    msm.set(relaxed, coordinates=puw.quantity(coordinates, "nm"))
    return relaxed, result["report"], resources, len(mobile), len(fixed)


def run_refinement(assembled, correspondence, geometry, directory, deadline):
    """Run one fixed-environment minimization within the remaining wall time."""
    if monotonic() >= deadline:
        return {"status": "time_budget"}
    if not np.isfinite(geometry["omega"]).all():
        return {"status": "not_prepared", "message": "Peptide torsions must be finite."}

    from molsysmt import h5msm

    from ._loop_provider import run

    directory.mkdir()
    generated = correspondence["generated_atom_indices"]
    graft_path = directory / "graft.h5msm"
    h5msm.write(assembled, graft_path, format_version="1.0")
    request = {
        "graft_sha256": graft_sha256(graft_path),
        "generated_atom_indices": generated.tolist(),
        "atom_quartets": geometry["atom_quartets"].tolist(),
        "omega": geometry["omega"].tolist(),
    }
    payload = json.dumps(request, allow_nan=False).encode("utf-8")
    (directory / "request.json").write_bytes(payload)
    remaining = deadline - monotonic()
    if remaining <= 0:
        return {"status": "time_budget"}
    worker = Path(__file__).with_name("_loop_refinement_worker.py")
    # Hydrogen placement also constructs a Context. Keep that step on the same
    # CPU platform as relaxation so fixed coordinates retain exact lineage.
    result = run(
        [sys.executable, str(worker), str(directory)],
        directory,
        remaining,
        environment={"OPENMM_DEFAULT_PLATFORM": "CPU"},
    )
    if monotonic() >= deadline:
        return {"status": "time_budget"}
    if result["status"] != "refined":
        return result
    try:
        coordinates = np.asarray(result["coordinates_nm"], dtype=float)
        if (
            result["request_sha256"] != sha256(payload).hexdigest()
            or coordinates.shape != (len(generated), 3)
            or not np.isfinite(coordinates).all()
        ):
            raise ValueError("Invalid result coordinates or request identity.")
    except (KeyError, ValueError, TypeError):
        return {
            "status": "provider_error",
            "message": "The refinement result does not match the requested graft.",
        }
    return {
        **result,
        "graft_sha256": request["graft_sha256"],
        "coordinates_nm": coordinates,
    }
