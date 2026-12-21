"""Write one explicitly parameterized native molecule as a GROMACS topology."""

import re
from hashlib import file_digest
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

from molsysmt._private.atom_maps import map_sha256
from molsysmt._private.smonitor import StructuralInconsistencyError
from molsysmt._recorda import record_execution
from molsysmt.lib.topology import get_component_index_from_bonded_atom_pairs
from molsysmt.native._bonded_terms import FAMILIES
from molsysmt.native._mechanical_parameter_sets import select_particles
from molsysmt.native._particle_parameters import evidence

_CALLER = "molsysmt.third_party.gromacs._write_topology.write_topology"
_LABEL = re.compile(r"[A-Za-z0-9_+.'*\-]+")


def _reject(message, reason):
    error = StructuralInconsistencyError(reason=message, caller=_CALLER)
    error.extra["gromacs_export"] = {"reason": reason}
    raise error


def _native_order(source, block, state_index):
    topology = source.topology
    n_atoms = topology.n_atoms
    required = {"exceptions", "virtual_sites", "distance_constraints", *FAMILIES}
    if not required.issubset(block):
        _reject(
            "Declare every bonded, exception, constraint and virtual-site table.",
            "missing_inventory",
        )
    if topology.n_molecules != 1:
        _reject("This topology profile writes one native molecule.", "molecule_count")
    if (
        len(block["mass"]) != n_atoms
        or np.any(block["mass"] <= 0)
        or block["virtual_sites"]
        or len(block["distance_constraints"]["particle_indices"])
    ):
        _reject(
            "Require one massive particle per atom and empty constraint and site tables.",
            "particle_layout",
        )
    if block["combining_rule"] != "lorentz-berthelot" or any(
        block[key]["pbc"].any() for key in FAMILIES
    ):
        _reject(
            "Require Lorentz–Berthelot mixing and nonperiodic bonded terms.",
            "potential_profile",
        )
    if np.any(block["periodic_torsions"]["kind"] == "unknown"):
        _reject("Declare each periodic torsion as proper or improper.", "torsion_kind")

    group_indices = topology.atoms.group_index
    if group_indices.isna().any():
        _reject("Every atom needs a native group.", "group_membership")
    output_to_source = np.argsort(group_indices.to_numpy(dtype=np.int64), kind="stable")
    source_to_output = np.argsort(output_to_source)
    output_to_particle = block["atom_to_particle"][output_to_source]
    particle_to_output = np.argsort(output_to_particle)
    labels = topology.atoms.atom_name.tolist() + topology.groups.group_name.tolist()
    if any(
        not isinstance(label, str) or _LABEL.fullmatch(label) is None
        for label in labels
    ):
        _reject(
            "Atom and group names must be valid single GROMACS tokens.",
            "group_or_atom_label",
        )

    chemical = source.chemical_states.get_bonds(chemical_state=state_index)
    if "bond_type" in chemical and chemical.bond_type.eq("dative").any():
        _reject(
            "The GROMACS topology profile requires covalent connectivity.",
            "connectivity",
        )
    edges = chemical[["atom1_index", "atom2_index"]].to_numpy(dtype=np.int64)
    components = get_component_index_from_bonded_atom_pairs(edges, n_atoms)
    if np.any(components != 0):
        _reject(
            "The molecule must be connected in the selected chemical state.",
            "connectivity",
        )
    physical_edges = source_to_output[edges]
    stretched_edges = particle_to_output[block["harmonic_bonds"]["particle_indices"]]
    if not np.array_equal(
        np.unique(np.sort(physical_edges, axis=1), axis=0),
        np.unique(np.sort(stretched_edges, axis=1), axis=0),
    ):
        _reject(
            "The harmonic bond endpoints must match the selected chemical graph.",
            "bond_endpoints",
        )
    return output_to_source, source_to_output, output_to_particle, particle_to_output


def _write_sections(stream, topology, block, order):
    output_to_source, _, output_to_particle, particle_to_output = order

    def write(section, rows):
        stream.write(f"[ {section} ]\n")
        stream.writelines(f"{row}\n" for row in rows)
        stream.write("\n")

    masses = block["mass"][output_to_particle]
    charges = block["charge"][output_to_particle]
    types, type_indices = np.unique(
        np.column_stack(
            (
                masses,
                block["sigma"][output_to_particle],
                block["epsilon"][output_to_particle],
            )
        ),
        axis=0,
        return_inverse=True,
    )
    groups = topology.atoms.group_index.to_numpy(dtype=np.int64)[output_to_source]
    names = topology.atoms.atom_name.to_numpy()[output_to_source]
    group_names = topology.groups.group_name.to_numpy()[groups]

    write("defaults", ["1 2 no 1.0 1.0"])
    write(
        "atomtypes",
        (
            f"T{i} {mass:.17g} 0 A {sigma:.17g} {epsilon:.17g}"
            for i, (mass, sigma, epsilon) in enumerate(types, 1)
        ),
    )
    # Every overridden pair is listed explicitly. The graph supplies no implicit exclusions.
    write("moleculetype", ["MSM 0"])
    write(
        "atoms",
        (
            f"{i} T{atom_type + 1} {group + 1} {group_name} {name} {i} {charge:.17g} {mass:.17g}"
            for i, (atom_type, group, group_name, name, charge, mass) in enumerate(
                zip(
                    type_indices,
                    groups,
                    group_names,
                    names,
                    charges,
                    masses,
                    strict=True,
                ),
                1,
            )
        ),
    )

    bonds, angles, torsions = (block[name] for name in FAMILIES)
    bond_atoms = particle_to_output[bonds["particle_indices"]] + 1
    angle_atoms = particle_to_output[angles["particle_indices"]] + 1
    torsion_atoms = particle_to_output[torsions["particle_indices"]] + 1
    write(
        "bonds",
        (
            f"{a} {b} 1 {length:.17g} {constant:.17g}"
            for (a, b), length, constant in zip(
                bond_atoms, bonds["length"], bonds["force_constant"], strict=True
            )
        ),
    )
    write(
        "angles",
        (
            f"{a} {b} {c} 1 {angle:.17g} {constant:.17g}"
            for (a, b, c), angle, constant in zip(
                angle_atoms,
                np.degrees(angles["angle"]),
                angles["force_constant"],
                strict=True,
            )
        ),
    )
    with np.errstate(over="ignore"):
        phases = np.degrees(torsions["phase"])
    if not np.isfinite(phases).all():
        _reject(
            "A torsion phase cannot be represented in GROMACS degrees.", "torsion_phase"
        )
    kinds = np.where(torsions["kind"] == "proper", 1, 4)
    write(
        "dihedrals",
        (
            f"{a} {b} {c} {d} {kind} {phase:.17g} {amp:.17g} {period}"
            for (a, b, c, d), kind, phase, amp, period in zip(
                torsion_atoms,
                kinds,
                phases,
                torsions["amplitude"],
                torsions["periodicity"],
                strict=True,
            )
        ),
    )

    pairs = block["exceptions"]
    endpoints = particle_to_output[pairs["particle_pairs"]] + 1
    active = (pairs["charge_product"] != 0.0) | (pairs["epsilon"] != 0.0)
    # Function 2 stores a pair-local charge product using fudgeQQ=1 and qi=1 e.
    write(
        "pairs",
        (
            f"{a} {b} 2 1 1 {product:.17g} {sigma:.17g} {epsilon:.17g}"
            for (a, b), product, sigma, epsilon in zip(
                endpoints[active],
                pairs["charge_product"][active],
                pairs["sigma"][active],
                pairs["epsilon"][active],
                strict=True,
            )
        ),
    )
    write("exclusions", (f"{a} {b}" for a, b in endpoints))
    write("system", ["MolSysMT explicit particle potential"])
    write("molecules", ["MSM 1"])
    return int(active.sum())


def write_topology(
    molecular_system,
    output_filename,
    particle_parameters=None,
    *,
    chemical_state=None,
    parameter_set_index=None,
):
    """Write an experimental single-molecule TOP and return its declared atom map."""
    block, facts = select_particles(
        molecular_system,
        particle_parameters,
        chemical_state,
        parameter_set_index,
        caller=_CALLER,
    )
    order = _native_order(molecular_system, block, facts["chemical_state_index"])
    output_to_source, source_to_output, _, _ = order
    target = Path(output_filename)
    if target.suffix.lower() != ".top":
        raise ValueError("Supply a destination with a .top suffix.")
    inventory = evidence(block, len(source_to_output))
    with TemporaryDirectory(prefix=".molsysmt-gromacs-", dir=target.parent) as temp:
        path = Path(temp) / target.name
        with path.open("w", encoding="ascii", newline="\n") as stream:
            n_active = _write_sections(stream, molecular_system.topology, block, order)
        with path.open("rb") as stream:
            digest = file_digest(stream, "sha256").hexdigest()
        path.replace(target)
    atom_map = {
        "schema": "molsysmt.atom_map@1",
        "n_source_atoms": len(source_to_output),
        "n_output_atoms": len(output_to_source),
        "source_to_output_atom_indices": source_to_output,
        "output_to_source_atom_indices": output_to_source,
    }
    report = {
        **facts,
        **inventory,
        "method": "native_gromacs_topology",
        "topology_sha256": digest,
        "atom_map_sha256": map_sha256(atom_map),
        "n_explicit_gromacs_exclusions": inventory["n_exceptions"],
        "n_active_pair_terms": n_active,
        "n_zero_exceptions": inventory["n_exceptions"] - n_active,
    }
    record_execution("gromacs_topology_export", **report)
    return {**report, "atom_map": atom_map}
