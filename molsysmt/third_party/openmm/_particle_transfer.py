"""Bridge one nonperiodic additive potential without reassigning its parameters."""

import numpy as np

from molsysmt import pyunitwizard as puw
from molsysmt._private.smonitor import ArgumentError, StructuralInconsistencyError
from molsysmt._recorda import captures_outputs, record_execution
from molsysmt.native import _particle_parameters
from molsysmt.native._bonded_terms import FAMILIES

from ._non_bonded import exception_parameters, particle_parameters
from ._system_identity import system_sha256
from ._virtual_sites import install_sites, read_sites

READ = "molsysmt.third_party.openmm.get_particle_parameters"
BUILD = "molsysmt.third_party.openmm.build_system_from_particle_parameters"


def decline(caller, reason, message):
    error = StructuralInconsistencyError(reason=message, caller=caller)
    error.extra["transfer_reason"] = reason
    raise error


def rejection(error):
    if isinstance(error, StructuralInconsistencyError):
        return dict(reason=error.extra.get("transfer_reason", "inconsistent_inventory"))
    if isinstance(error, ArgumentError):
        return dict(reason="invalid_input")


def completed(caller, block, system, *, check=None, source=None):
    from openmm import version

    from molsysmt._private.scientific_attribution import credit_executed_software

    method = "read" if caller == READ else "build"
    credit_executed_software("openmm", version.version, caller, method=method)
    if captures_outputs():
        record_execution(
            "particle_transfer",
            method=method,
            openmm_version=version.version,
            non_bonded_method="no_cutoff",
            system_sha256=system_sha256(system)
            if check is None
            else check["observed"]["system_sha256"],
            verification=check,
            **(source or {}),
            **_particle_parameters.evidence(block, None),
        )


def _forces(system):
    """Inspect every Force before declaring any missing family explicitly empty."""
    import openmm as mm

    size = system.getNumParticles()
    forces = {}
    source = {}
    for force in system.getForces():
        cls = type(force)
        if force.getForceGroup() != 0 or force.usesPeriodicBoundaryConditions():
            decline(
                READ, "force_scope", "Use nonperiodic interactions in force group zero."
            )
        # XML generators can install empty torsion forces, including unused CMAP maps.
        if (
            cls in (mm.CustomTorsionForce, mm.CMAPTorsionForce)
            and not force.getNumTorsions()
        ):
            if cls is mm.CustomTorsionForce and force.getNumGlobalParameters():
                decline(
                    READ, "unsupported_force", "Custom torsion globals are unsupported."
                )
            counts = source.setdefault("empty_torsion_forces", {})
            counts[cls.__name__] = counts.get(cls.__name__, 0) + 1
            continue
        if cls not in (
            mm.CustomNonbondedForce,
            mm.HarmonicBondForce,
            mm.HarmonicAngleForce,
            mm.PeriodicTorsionForce,
            mm.NonbondedForce,
        ):
            decline(
                READ,
                "unsupported_force",
                f"Cannot transfer {cls.__name__}. Supply only standard potential terms.",
            )
        if cls in forces:
            decline(
                READ,
                "multiple_forces",
                f"Multiple {cls.__name__} objects require separate force inventories.",
            )
        forces[cls] = force
    nb = forces.get(mm.NonbondedForce)
    if nb is None or nb.getNumParticles() != size:
        decline(
            READ,
            "incomplete_nonbonded",
            "Require one NonbondedForce covering every particle.",
        )
    if (
        nb.getNonbondedMethod() != mm.NonbondedForce.NoCutoff
        or not nb.getIncludeDirectSpace()
        or nb.getUseSwitchingFunction()
        or nb.getExceptionsUsePeriodicBoundaryConditions()
        or nb.getNumGlobalParameters()
        or nb.getNumParticleParameterOffsets()
        or nb.getNumExceptionParameterOffsets()
    ):
        decline(
            READ,
            "nonbonded_settings",
            "Use direct NoCutoff interactions without switching, periodic exceptions, globals or offsets.",
        )
    return forces, source


def _bonded(rows, arity, first, second):
    """Copy the two physical columns following the particle tuple and any period."""
    if not rows:
        return {}
    from openmm import unit

    def column(index, target):
        return unit.Quantity([row[index].value_in_unit(target) for row in rows], target)

    table = dict(particle_indices=np.array([row[:arity] for row in rows]), pbc=False)
    if arity == 4:
        table.update(periodicity=[row[4] for row in rows], kind=["unknown"] * len(rows))
    for index, (name, target) in ((-2, first), (-1, second)):
        table[name] = column(index, target)
    return table


def _distance_constraints(system):
    """Read targets in engine order independently of any harmonic stretches."""
    from openmm import unit

    count = system.getNumConstraints()
    pairs = np.empty((count, 2), dtype=np.int64)
    distances = np.empty(count)
    for i in range(count):
        a, b, distance = system.getConstraintParameters(i)
        pairs[i] = a, b
        distances[i] = distance.value_in_unit(unit.nanometer)
    return dict(particle_indices=pairs, distance=puw.quantity(distances, "nm"))


def read_table(system, mapping):
    import openmm as mm

    forces, source = _forces(system)
    if len(mapping) != system.getNumParticles():
        decline(READ, "extra_particles", "Map exactly one atom to every particle.")
    try:
        sites = read_sites(system)
    except ValueError as error:
        decline(READ, "particle_geometry", str(error))
    nb = forces[mm.NonbondedForce]
    bonds = forces.get(mm.HarmonicBondForce)
    angles = forces.get(mm.HarmonicAngleForce)
    torsions = forces.get(mm.PeriodicTorsionForce)
    nm, rad, energy = mm.unit.nanometer, mm.unit.radian, mm.unit.kilojoule_per_mole
    indices = range(system.getNumParticles())
    particles = np.array([particle_parameters(nb, i) for i in indices])
    exceptions = list(exception_parameters(nb, READ))
    if mm.CustomNonbondedForce in forces:
        from ._lj_tables import apply_lj_table

        try:
            source["tabulated_lj"] = apply_lj_table(
                forces[mm.CustomNonbondedForce], particles, exceptions
            )
        except ValueError as error:
            decline(READ, "unsupported_lj_table", str(error))
    q = puw.quantity
    table = dict(
        atom_to_particle=mapping,
        mass=q(
            [system.getParticleMass(i).value_in_unit(mm.unit.dalton) for i in indices],
            "Da",
        ),
        charge=q(particles[:, 0], "elementary_charge"),
        sigma=q(particles[:, 1], "nm"),
        epsilon=q(particles[:, 2], "kJ/mol"),
        combining_rule="lorentz-berthelot",
        exceptions=dict(
            particle_pairs=[row[:2] for row in exceptions],
            charge_product=q([row[2] for row in exceptions], "elementary_charge**2"),
            sigma=q([row[3] for row in exceptions], "nm"),
            epsilon=q([row[4] for row in exceptions], "kJ/mol"),
        )
        if exceptions
        else {},
        harmonic_bonds=_bonded(
            [bonds.getBondParameters(i) for i in range(bonds.getNumBonds())],
            2,
            ("length", nm),
            ("force_constant", energy / nm**2),
        )
        if bonds is not None
        else {},
        harmonic_angles=_bonded(
            [angles.getAngleParameters(i) for i in range(angles.getNumAngles())],
            3,
            ("angle", rad),
            ("force_constant", energy / rad**2),
        )
        if angles is not None
        else {},
        periodic_torsions=_bonded(
            [
                torsions.getTorsionParameters(i)
                for i in range(torsions.getNumTorsions())
            ],
            4,
            ("phase", rad),
            ("amplitude", energy),
        )
        if torsions is not None
        else {},
        distance_constraints=_distance_constraints(system),
        virtual_sites=sites,
    )
    return table, source


def reference_axis(prepared, report, reference):
    """Match the original chemistry in reference order, independently of its pose."""
    from molsysmt._private.atom_maps import compose, map_sha256
    from molsysmt._private.mechanical_identity import chemistry_sha256
    from molsysmt.native import MolSys

    if not isinstance(reference, MolSys):
        raise ArgumentError("reference_molecular_system", caller=READ)
    raw = report.get("source_atom_map")
    if not isinstance(raw, dict):
        decline(READ, "source_atom_map", "Supply the preparation maps at construction.")
    try:
        mapping = compose([raw])
    except (ArgumentError, StructuralInconsistencyError) as error:
        decline(READ, "source_atom_map", f"Invalid preparation map. {error}")
    digest = map_sha256(mapping)
    forward = mapping["source_to_output_atom_indices"]
    if (
        not isinstance(report.get("source_atom_map_sha256"), str)
        or digest != report["source_atom_map_sha256"]
        or not np.array_equal(
            raw.get("generated_output_atom_indices"),
            mapping["generated_output_atom_indices"],
        )
        or mapping["n_output_atoms"] != prepared.topology.n_atoms
        or np.any(forward < 0)
    ):
        decline(
            READ,
            "source_atom_map",
            "Require the original map retaining every reference atom.",
        )
    if (
        reference.topology is None
        or reference.chemical_states is None
        or reference.chemical_states.n_chemical_states != 1
        or prepared.chemical_states.n_chemical_states != 1
        or reference.topology.n_atoms != len(forward)
    ):
        decline(
            READ,
            "reference_chemistry",
            "Supply the original atom inventory and one chemical state.",
        )

    # Only the verified immediate map relates particle indices to the prepared rows.
    inverse = report["atom_map"]["output_to_source_atom_indices"]
    extra = inverse[mapping["generated_output_atom_indices"]]
    if not prepared.topology.atoms["atom_type"].iloc[extra].isna().all():
        decline(
            READ,
            "extra_particles",
            "Generated particles must be elementless virtual sites.",
        )
    retained = inverse[forward]
    projected = MolSys._from_partial_domains(
        topology=prepared.topology._project_inventory(retained, ordered=True)[0],
        chemical_states=prepared.chemical_states._extract_atoms(retained),
    )
    chemistry = chemistry_sha256(reference, 0, include_atom_parameters=False)
    if (
        len(projected.chemical_states.get_bonds()) != report["n_mapped_bonds"]
        or chemistry_sha256(projected, 0, include_atom_parameters=False) != chemistry
    ):
        decline(
            READ,
            "reference_chemistry",
            "Preparation must preserve the original atoms and chemical bonds.",
        )
    return forward, dict(
        source_atom_map_sha256=digest,
        reference_chemistry_sha256=chemistry,
        reference_chemical_state_index=0,
        n_reference_atoms=len(forward),
    )


def require_no_cutoff(non_bonded_method, caller):
    if not isinstance(non_bonded_method, str) or non_bonded_method.lower() not in {
        "no cutoff",
        "nocutoff",
        "no_cutoff",
        "no-cutoff",
    }:
        raise ArgumentError(
            "non_bonded_method",
            caller=caller,
            message="Use 'no cutoff' for explicit particle transfer.",
        )


def check_particle_coverage(block, caller):
    """Require a position source for every particle, including fixed particles."""
    covered = np.zeros(len(block["mass"]), dtype=bool)
    covered[block["atom_to_particle"]] = True
    for group in block["virtual_sites"]:
        covered[group["site_indices"]] = True
    if not covered.all():
        decline(
            caller,
            "extra_particles",
            "Every particle without an atom needs a virtual site rule.",
        )


def check_table(block):
    missing = {
        *FAMILIES,
        "exceptions",
        "distance_constraints",
        "virtual_sites",
    } - block.keys()
    if missing:
        decline(
            BUILD,
            "missing_families",
            f"Undeclared particle terms: {sorted(missing)}. Only declare empty tables for verified absences.",
        )
    check_particle_coverage(block, BUILD)
    if block["combining_rule"] != "lorentz-berthelot":
        decline(
            BUILD,
            "combining_rule",
            "NoCutoff transfer requires Lorentz-Berthelot mixing.",
        )
    pairs = block["distance_constraints"]["particle_indices"]
    fixed = block["mass"][pairs] == 0
    if np.any(fixed[:, 0] != fixed[:, 1]):
        decline(
            BUILD,
            "mixed_constraint",
            "OpenMM cannot constrain a mobile particle to a fixed particle.",
        )
    if any(block[key]["pbc"].any() for key in FAMILIES):
        decline(BUILD, "force_scope", "Supply nonperiodic bonded terms.")
    if np.any(block["periodic_torsions"]["periodicity"] > np.iinfo(np.int32).max):
        decline(
            BUILD, "periodicity", "The periodicity exceeds the OpenMM integer range."
        )


def build_system(block):
    """Use canonical native columns directly in OpenMM MD units."""
    import openmm as mm

    check_table(block)
    system = mm.System()
    nb = mm.NonbondedForce()
    nb.setNonbondedMethod(mm.NonbondedForce.NoCutoff)
    for mass, charge, sigma, epsilon in zip(
        block["mass"], block["charge"], block["sigma"], block["epsilon"], strict=True
    ):
        system.addParticle(mass)
        nb.addParticle(charge, sigma, epsilon)
    try:
        install_sites(system, block["virtual_sites"])
    except ValueError as error:
        decline(BUILD, "particle_geometry", str(error))
    constraints = block["distance_constraints"]
    for (a, b), distance in zip(
        constraints["particle_indices"], constraints["distance"], strict=True
    ):
        system.addConstraint(int(a), int(b), distance)
    exceptions = block["exceptions"]
    for i, (first, second) in enumerate(exceptions["particle_pairs"]):
        nb.addException(
            int(first),
            int(second),
            exceptions["charge_product"][i],
            exceptions["sigma"][i],
            exceptions["epsilon"][i],
        )

    bonds = mm.HarmonicBondForce()
    angles = mm.HarmonicAngleForce()
    torsions = mm.PeriodicTorsionForce()
    b = block["harmonic_bonds"]
    for i, row in enumerate(b["particle_indices"]):
        bonds.addBond(*map(int, row), b["length"][i], b["force_constant"][i])
    a = block["harmonic_angles"]
    for i, row in enumerate(a["particle_indices"]):
        angles.addAngle(*map(int, row), a["angle"][i], a["force_constant"][i])
    t = block["periodic_torsions"]
    for i, row in enumerate(t["particle_indices"]):
        torsions.addTorsion(
            *map(int, row), int(t["periodicity"][i]), t["phase"][i], t["amplitude"][i]
        )
    for force in (bonds, angles, torsions, nb):
        system.addForce(force)
    return system
