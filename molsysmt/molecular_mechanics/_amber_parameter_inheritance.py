"""Compare the supported terms of mapped dry AMBER OBC2/ACE models."""

from collections import Counter, defaultdict
from hashlib import file_digest
from itertools import combinations_with_replacement, product
from math import isfinite, sqrt
from pathlib import Path

import numpy as np

from molsysmt._private.smonitor import (
    ArgumentError,
    NotImplementedMethodError,
    StructuralInconsistencyError,
)

from ._amber_parameter_identity import map_sha256, system_sha256

CALLER = "molsysmt.molecular_mechanics.compare_amber_parameter_inheritance"
PROFILE = "molsysmt.amber_obc2_ace_model@1"
LJ_RTOL = 1e-7
LJ_ATOL = 1e-13
ATOL = 1e-12


def unsupported(reason):
    raise NotImplementedMethodError(
        method="AMBER parameter inheritance", caller=CALLER, message=reason
    )


def invalid(reason):
    raise StructuralInconsistencyError(reason, caller=CALLER)


def read_model(record, argument):
    import openmm
    import parmed

    from molsysmt.element.atom import compose_atom_maps

    model, report = record["system"], record["report"]
    if (
        not isinstance(model, openmm.System)
        or not isinstance(report, dict)
        or report.get("schema") != PROFILE
    ):
        raise ArgumentError(
            argument, caller=CALLER, message="Supply the result of import_amber_model."
        )
    mapping = compose_atom_maps([record["atom_map"]])
    atoms = mapping["output_to_source_atom_indices"].tolist()
    if (
        len(atoms) != model.getNumParticles()
        or min(atoms, default=-1) < 0
        or report.get("atom_map_sha256") != map_sha256(mapping)
        or report.get("system_sha256") != system_sha256(model)
        or not report.get("carrier_sha256")
        or type(report.get("chemical_state_index")) is not int
    ):
        invalid(
            f"The {argument} or its map changed since import. Reimport the original AMBER file."
        )
    path = Path(record["source_filename"])
    try:
        with path.open("rb") as stream:
            if file_digest(stream, "sha256").hexdigest() != report.get(
                "topology_sha256"
            ):
                invalid(f"The source AMBER file for {argument} changed since import.")
        parm = parmed.load_file(str(path))
        with path.open("rb") as stream:
            if file_digest(stream, "sha256").hexdigest() != report["topology_sha256"]:
                invalid(
                    f"The source AMBER file for {argument} changed during comparison."
                )
    except OSError as error:
        raise ArgumentError(
            argument,
            caller=CALLER,
            message="The original AMBER file must be readable.",
            cause=error,
        ) from error
    if type(parm) is not parmed.amber.AmberParm or len(parm.atoms) != len(atoms):
        unsupported("This check requires standard AMBER topology parameters.")
    data = parm.parm_data
    populated = {index - 1 for index in data["ATOM_TYPE_INDEX"]}
    n_types = parm.ptr("ntypes")
    pair_indices = data["NONBONDED_PARM_INDEX"]
    if (
        len(pair_indices) != n_types**2
        or len(data["ATOM_TYPE_INDEX"]) != len(atoms)
        or not populated
        or min(populated) < 0
        or max(populated) >= n_types
        or any(pair_indices[i * n_types + j] <= 0 for i in populated for j in populated)
    ):
        unsupported(
            "10–12 terms and invalid pair indices for populated AMBER types are outside the 12–6 profile."
        )
    return model, report, atoms, parm


def pair_key(a, b):
    return (a, b) if a < b else (b, a)


def parameters(model, atoms):
    """Read compiled particle, exception, and accessible 12–6 parameter axes."""
    import openmm as mm
    from openmm import unit

    allowed = (
        mm.HarmonicBondForce,
        mm.HarmonicAngleForce,
        mm.PeriodicTorsionForce,
        mm.NonbondedForce,
        mm.CustomNonbondedForce,
        mm.GBSAOBCForce,
    )
    forces = defaultdict(list)
    for force in model.getForces():
        if not isinstance(force, allowed):
            unsupported(
                f"Force {type(force).__name__} is outside the supported AMBER profile."
            )
        forces[type(force)].append(force)
    if (
        any(len(items) > 1 for items in forces.values())
        or not forces[mm.NonbondedForce]
        or not forces[mm.GBSAOBCForce]
        or any(model.isVirtualSite(i) for i in range(len(atoms)))
    ):
        unsupported(
            "The supported profile requires one nonbonded and one OBC2 force without virtual sites."
        )
    nb = forces[mm.NonbondedForce][0]
    gb = forces[mm.GBSAOBCForce][0]
    if (
        nb.getNumGlobalParameters()
        or nb.getNumParticleParameterOffsets()
        or nb.getNumExceptionParameterOffsets()
        or nb.getNumParticles() != len(atoms)
        or gb.getNumParticles() != len(atoms)
    ):
        unsupported(
            "Parameterized offsets or mismatched particle counts are outside the supported profile."
        )
    particles, lj = {}, {}
    for i, atom in enumerate(atoms):
        charge, sigma, epsilon = nb.getParticleParameters(i)
        gb_charge, radius, screen = gb.getParticleParameters(i)
        particles[atom] = (
            charge.value_in_unit(unit.elementary_charge),
            gb_charge.value_in_unit(unit.elementary_charge),
            radius.value_in_unit(unit.nanometer),
            screen,
            model.getParticleMass(i).value_in_unit(unit.dalton),
        )
        lj[atom] = (
            sigma.value_in_unit(unit.nanometer),
            epsilon.value_in_unit(unit.kilojoule_per_mole),
        )
    exceptions = {}
    for i in range(nb.getNumExceptions()):
        first, second, charge_product, sigma, epsilon = nb.getExceptionParameters(i)
        sigma = sigma.value_in_unit(unit.nanometer)
        epsilon = epsilon.value_in_unit(unit.kilojoule_per_mole)
        exceptions[pair_key(atoms[first], atoms[second])] = (
            charge_product.value_in_unit(unit.elementary_charge**2),
            4 * epsilon * sigma**12,
            4 * epsilon * sigma**6,
        )
    if (
        not np.isfinite(list(particles.values())).all()
        or not np.isfinite(list(lj.values())).all()
        or not np.isfinite(list(exceptions.values())).all()
        or any(sigma < 0 or epsilon < 0 for sigma, epsilon in lj.values())
    ):
        invalid(
            "Expected finite AMBER particle and exception parameters with nonnegative LJ inputs."
        )
    tables = forces[mm.CustomNonbondedForce]
    if tables:
        lj, coefficients = tabulated_lj(tables[0], atoms, lj, exceptions)
    else:
        coefficients = mixed_lj
    return particles, exceptions, lj, coefficients


def mixed_lj(first, second):
    sigma = (first[0] + second[0]) / 2
    epsilon = sqrt(first[1] * second[1])
    return (4 * epsilon * sigma**12, 4 * epsilon * sigma**6)


def tabulated_lj(force, atoms, lj, exceptions):
    from openmm import Discrete2DFunction

    expression = "".join(force.getEnergyFunction().split())
    if (
        expression != "(a/r6)^2-b/r6;r6=r^6;a=acoef(type1,type2);b=bcoef(type1,type2);"
        or force.getNumParticles() != len(atoms)
        or force.getNumPerParticleParameters() != 1
        or force.getPerParticleParameterName(0) != "type"
        or force.getNumGlobalParameters()
        or force.getNumInteractionGroups()
        or force.getNumTabulatedFunctions() != 2
        or any(epsilon != 0 for _, epsilon in lj.values())
    ):
        unsupported(
            "The custom force does not match OpenMM's AMBER 12–6 table representation."
        )
    exclusions = {
        pair_key(atoms[i], atoms[j])
        for i, j in (
            force.getExclusionParticles(i) for i in range(force.getNumExclusions())
        )
    }
    if exclusions != exceptions.keys():
        unsupported(
            "AMBER 12–6 table exclusions must match the ordinary force exceptions."
        )
    tables = {
        force.getTabulatedFunctionName(i): force.getTabulatedFunction(i)
        for i in range(force.getNumTabulatedFunctions())
    }
    if tables.keys() != {"acoef", "bcoef"} or not all(
        isinstance(table, Discrete2DFunction) for table in tables.values()
    ):
        unsupported("Expected the two AMBER 12–6 coefficient tables.")
    size, height, acoef = tables["acoef"].getFunctionParameters()
    other_size, other_height, bcoef = tables["bcoef"].getFunctionParameters()
    if not size or size != height or (size, size) != (other_size, other_height):
        unsupported(
            "The two AMBER coefficient tables must have the same square type axis."
        )
    for table in (acoef, bcoef):
        entries = np.asarray(table).reshape(size, size)
        if not np.isfinite(entries).all() or not np.array_equal(entries, entries.T):
            unsupported("Expected finite, symmetric AMBER pair coefficients.")
    types = {}
    for i, atom in enumerate(atoms):
        (atom_type,) = force.getParticleParameters(i)
        if not 0 <= atom_type < size or int(atom_type) != atom_type:
            unsupported("The AMBER 12–6 table has an invalid particle type.")
        types[atom] = int(atom_type)

    def coefficients(first, second):
        index = first + size * second
        return acoef[index] ** 2, bcoef[index]

    return types, coefficients


def bonded(parm, atoms, population):
    """Read AMBER term identities, including the proper/improper distinction."""
    terms = defaultdict(Counter)
    definitions = (
        ("bond", parm.bonds, 2, ("req", "k")),
        ("angle", parm.angles, 3, ("theteq", "k")),
        ("torsion", parm.dihedrals, 4, ("phi_k", "per", "phase")),
    )
    for kind, rows, arity, fields in definitions:
        labels = [f"atom{i}" for i in range(1, arity + 1)]
        for term in rows:
            order = tuple(atoms[getattr(term, label).idx] for label in labels)
            present = sum(atom in population for atom in order)
            if not present:
                continue
            if present != arity:
                invalid(
                    f"The mapped partner cuts a covalent {kind} on carrier atoms {list(order)}."
                )
            key = "improper" if kind == "torsion" and term.improper else kind
            parameters = tuple(getattr(term.type, field) for field in fields)
            if not all(map(isfinite, parameters)):
                invalid(
                    f"AMBER {key} parameters on carrier atoms {list(order)} must be finite."
                )
            terms[key][min(order, order[::-1]), parameters] += 1
    return terms


def bonded_changes(reference, partner):
    """Report missing and extra terms together for each affected atom set."""
    changes = []
    for kind in sorted(reference.keys() | partner.keys()):
        left, right = reference[kind], partner[kind]
        affected = defaultdict(lambda: {"reference": [], "partner": []})
        for label, rows in (("reference", left - right), ("partner", right - left)):
            for (order, parameters), count in rows.items():
                affected[tuple(sorted(order))][label].append(
                    dict(
                        atom_indices=list(order),
                        parameters=list(parameters),
                        multiplicity=count,
                    )
                )
        for atoms, sides in sorted(affected.items()):
            changes.append(dict(kind=kind, carrier_atom_indices=list(atoms), **sides))
    return changes


def evaluate_lj(reference_lj, partner_lj, reference_coeffs, partner_coeffs, excluded):
    """Compare coefficient classes with at least one accessible atom pair."""
    classes, keys = defaultdict(list), {}
    for atom, partner_type in partner_lj.items():
        keys[atom] = (reference_lj[atom], partner_type)
        classes[keys[atom]].append(atom)
    excluded_counts = Counter(frozenset((keys[a], keys[b])) for a, b in excluded)
    inspected, changes = 0, []
    for first, second in combinations_with_replacement(classes, 2):
        first_atoms, second_atoms = classes[first], classes[second]
        if first == second:
            count = len(first_atoms) * (len(first_atoms) - 1) // 2
        else:
            count = len(first_atoms) * len(second_atoms)
        accessible = count - excluded_counts[frozenset((first, second))]
        if not accessible:
            continue
        inspected += accessible
        left = reference_coeffs(first[0], second[0])
        right = partner_coeffs(first[1], second[1])
        if not np.allclose(left, right, rtol=LJ_RTOL, atol=LJ_ATOL):
            pair = next(
                pair_key(a, b)
                for a, b in product(first_atoms, second_atoms)
                if a != b and pair_key(a, b) not in excluded
            )
            changes.append(
                dict(
                    kind="lennard_jones_12_6",
                    carrier_atom_indices=list(pair),
                    n_accessible_pairs=accessible,
                    reference=list(left),
                    partner=list(right),
                )
            )
    return inspected, changes
