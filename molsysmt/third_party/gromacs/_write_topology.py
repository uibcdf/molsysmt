"""Write explicitly parameterized native molecules as a GROMACS topology."""

import re
from collections import namedtuple
from hashlib import file_digest
from itertools import groupby
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

from molsysmt._private.atom_maps import map_sha256
from molsysmt._private.atom_types import ATOMIC_NUMBER_TO_SYMBOL
from molsysmt._private.mechanical_identity import json_sha256
from molsysmt._private.smonitor import StructuralInconsistencyError
from molsysmt._recorda import record_execution
from molsysmt.lib.topology import get_component_index_from_bonded_atom_pairs
from molsysmt.native._bonded_terms import FAMILIES
from molsysmt.native._mechanical_parameter_sets import select_particles
from molsysmt.native._particle_parameters import evidence

_CALLER = "molsysmt.third_party.gromacs._write_topology.write_topology"
_LABEL = re.compile(r"[A-Za-z0-9_+.'*\-]+")
_Partition = namedtuple("_Partition", "table endpoints order bounds")
_ATOMIC_NUMBERS = {
    symbol: number for number, symbol in enumerate(ATOMIC_NUMBER_TO_SYMBOL)
}


def _reject(message, reason):
    error = StructuralInconsistencyError(reason=message, caller=_CALLER)
    error.extra["gromacs_export"] = {"reason": reason}
    raise error


def _chemical_edges(source, block, state_index, atom_molecules, n_occurrences):
    chemical = source.chemical_states.get_bonds(chemical_state=state_index)
    if "bond_type" in chemical and chemical.bond_type.eq("dative").any():
        _reject("This topology profile requires covalent connectivity.", "connectivity")
    edges = chemical[["atom1_index", "atom2_index"]].to_numpy(dtype=np.int64)
    components = get_component_index_from_bonded_atom_pairs(edges, len(atom_molecules))
    if (
        np.any(atom_molecules[edges[:, 0]] != atom_molecules[edges[:, 1]])
        or np.unique(components).size != n_occurrences
    ):
        _reject(
            "Each exported molecule must be one connected chemical component.",
            "connectivity",
        )
    particle_to_source = np.argsort(block["atom_to_particle"])
    harmonic = particle_to_source[block["harmonic_bonds"]["particle_indices"]]
    constraints = particle_to_source[block["distance_constraints"]["particle_indices"]]
    physical = {tuple(pair) for pair in np.sort(edges, axis=1)}
    stretches = {tuple(pair) for pair in np.sort(harmonic, axis=1)}
    fixed = {tuple(pair) for pair in np.sort(constraints, axis=1)}
    if not stretches <= physical or not physical <= stretches | fixed:
        _reject(
            "Harmonic bonds and chemical distance constraints must cover the selected chemical graph.",
            "bond_endpoints",
        )
    return physical


def _native_order(source, block, state_index):
    topology = source.topology
    n_atoms = topology.n_atoms
    required = {"exceptions", "virtual_sites", "distance_constraints", *FAMILIES}
    if not required.issubset(block):
        _reject(
            "Declare every bonded, exception, constraint and virtual-site table.",
            "missing_inventory",
        )
    if (
        len(block["mass"]) != n_atoms
        or np.any(block["mass"] <= 0)
        or block["virtual_sites"]
    ):
        _reject(
            "Require one massive particle per atom and no virtual sites.",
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

    groups = topology.atoms.group_index.to_numpy(dtype=np.int64, na_value=-1)
    if (groups < 0).any():
        _reject("Every atom needs a native group.", "group_membership")
    molecules = topology.groups.molecule_index.to_numpy(dtype=np.int64, na_value=-1)[
        groups
    ]
    if (molecules < 0).any():
        _reject("Every populated group needs a native molecule.", "molecule_membership")
    atom_names = topology.atoms.atom_name.to_numpy()
    group_names = topology.groups.group_name.to_numpy()
    if any(
        not isinstance(name, str) or _LABEL.fullmatch(name) is None
        for labels in (atom_names, group_names)
        for name in labels
    ):
        _reject(
            "Atom and group names must be valid single GROMACS tokens.",
            "group_or_atom_label",
        )

    output_to_source = np.lexsort((groups, molecules))
    represented, counts = np.unique(molecules[output_to_source], return_counts=True)
    offsets = np.r_[0, np.cumsum(counts)]
    atomic_numbers = np.array(
        [_ATOMIC_NUMBERS.get(symbol, 0) for symbol in topology.atoms.atom_type],
        dtype=np.int64,
    )
    # In a three-atom water, put the oxygen first and preserve a reproducible H order.
    triples = offsets[:-1][counts == 3, None] + np.arange(3)
    candidates = output_to_source[triples]
    water = np.all(np.sort(atomic_numbers[candidates], axis=1) == [1, 1, 8], axis=1)
    water &= groups[candidates[:, 0]] == groups[candidates[:, 2]]
    candidates = candidates[water]
    order = np.lexsort(
        (atom_names[candidates], atomic_numbers[candidates] != 8), axis=1
    )
    output_to_source[triples[water]] = np.take_along_axis(candidates, order, axis=1)

    group_order = groups[output_to_source]
    group_starts = np.r_[True, group_order[1:] != group_order[:-1]]
    output_to_source_groups = group_order[group_starts]
    group_rank = np.cumsum(group_starts)
    if len(represented) == 1:
        group_numbers = group_order + 1
    else:
        group_numbers = group_rank - np.repeat(group_rank[offsets[:-1]] - 1, counts)
    physical = _chemical_edges(source, block, state_index, molecules, len(represented))
    source_to_output = np.argsort(output_to_source)
    output_to_particle = block["atom_to_particle"][output_to_source]
    return {
        "output_to_source": output_to_source,
        "source_to_output": source_to_output,
        "output_to_particle": output_to_particle,
        "atomic_numbers": atomic_numbers[output_to_source],
        "output_to_source_group_indices": output_to_source_groups,
        "output_to_source_molecule_indices": represented,
        "particle_molecule_indices": np.repeat(np.arange(len(counts)), counts),
        "molecule_offsets": offsets,
        "group_numbers": group_numbers,
        "snapshot_group_numbers": group_rank,
        "group_names": group_names[group_order],
        "atom_names": atom_names[output_to_source],
        "chemical_edges": physical,
    }


def _section(stream, section, rows):
    stream.write(f"[ {section} ]\n")
    stream.writelines(f"{row}\n" for row in rows)
    stream.write("\n")


def _partition(indices, layout, particle_to_output, reason):
    endpoints = particle_to_output[indices]
    owners = layout["particle_molecule_indices"][endpoints]
    if np.any(owners != owners[:, :1]):
        _reject(
            "This topology profile requires all bonded terms and exceptions to stay within each molecule.",
            reason,
        )
    ids = owners[:, 0]
    offsets = layout["molecule_offsets"]
    order = np.argsort(ids, kind="stable")
    bounds = np.r_[0, np.cumsum(np.bincount(ids, minlength=len(offsets) - 1))]
    local_endpoints = endpoints - offsets[ids, None] + 1
    return local_endpoints, order, bounds


def _template_rows(block, layout):
    particle_to_output = np.argsort(layout["output_to_particle"])
    partitions = {}
    for name in (*FAMILIES, "distance_constraints", "exceptions"):
        table = block[name]
        key = "particle_pairs" if name == "exceptions" else "particle_indices"
        endpoints, order, bounds = _partition(
            table[key], layout, particle_to_output, name
        )
        partitions[name] = _Partition(table, endpoints, order, bounds)

    def rows(name, occurrence):
        table, endpoints, order, bounds = partitions[name]
        chose = order[bounds[occurrence] : bounds[occurrence + 1]]
        return table, endpoints[chose], chose

    return rows


def _interactions(rows, occurrence, numbers, groups, atom_axis, chemical):
    bonds, endpoints, choose = rows("harmonic_bonds", occurrence)
    bond_rows = tuple(
        f"{a} {b} 1 {length:.17g} {constant:.17g}"
        for (a, b), length, constant in zip(
            endpoints,
            bonds["length"][choose],
            bonds["force_constant"][choose],
            strict=True,
        )
    )
    angles, endpoints, choose = rows("harmonic_angles", occurrence)
    angle_rows = tuple(
        f"{a} {b} {c} 1 {angle:.17g} {constant:.17g}"
        for (a, b, c), angle, constant in zip(
            endpoints,
            np.degrees(angles["angle"][choose]),
            angles["force_constant"][choose],
            strict=True,
        )
    )
    torsions, endpoints, choose = rows("periodic_torsions", occurrence)
    with np.errstate(over="ignore"):
        phases = np.degrees(torsions["phase"][choose])
    if not np.isfinite(phases).all():
        _reject(
            "A torsion phase cannot be represented in GROMACS degrees.", "torsion_phase"
        )
    dihedrals = tuple(
        f"{a} {b} {c} {d} {kind} {phase:.17g} {amp:.17g} {period}"
        for (a, b, c, d), kind, phase, amp, period in zip(
            endpoints,
            np.where(torsions["kind"][choose] == "proper", 1, 4),
            phases,
            torsions["amplitude"][choose],
            torsions["periodicity"][choose],
            strict=True,
        )
    )
    pairs, endpoints, choose = rows("exceptions", occurrence)
    parameters = zip(
        pairs["charge_product"][choose],
        pairs["sigma"][choose],
        pairs["epsilon"][choose],
        strict=True,
    )
    # Function 2 encodes the pair-specific charge product with fudgeQQ and first charge set to one.
    pair_rows = tuple(
        f"{a} {b} 2 1 1 {charge:.17g} {sigma:.17g} {epsilon:.17g}"
        for (a, b), (charge, sigma, epsilon) in zip(endpoints, parameters, strict=True)
        if charge != 0.0 or epsilon != 0.0
    )
    exclusions = tuple(f"{a} {b}" for a, b in endpoints)
    constraints, endpoints, choose = rows("distance_constraints", occurrence)
    distances = {
        tuple(sorted(pair)): length
        for pair, length in zip(endpoints, constraints["distance"][choose], strict=True)
    }

    def is_bond(a, b):
        return tuple(sorted((atom_axis[a - 1], atom_axis[b - 1]))) in chemical

    settle = ()
    if (
        len(numbers) == len(distances) == 3
        and numbers.tolist() == [8, 1, 1]
        and groups[0] == groups[-1]
        and not (bond_rows or angle_rows or dihedrals)
        and is_bond(1, 2)
        and is_bond(1, 3)
        and not is_bond(2, 3)
    ):
        doh, second, dhh = (distances[key] for key in ((1, 2), (1, 3), (2, 3)))
        if doh == second and dhh < 2.0 * doh:
            settle = (f"1 1 {doh:.17g} {dhh:.17g}",)
    constraint_rows = (
        ()
        if settle
        else tuple(
            f"{a} {b} {1 if is_bond(a, b) else 2} {length:.17g}"
            for (a, b), length in distances.items()
        )
    )
    return (
        (
            ("bonds", bond_rows),
            ("angles", angle_rows),
            ("dihedrals", dihedrals),
            ("constraints", constraint_rows),
            ("settles", settle),
            ("pairs", pair_rows),
            ("exclusions", exclusions),
        ),
        len(pair_rows),
        len(settle),
    )


def _write_sections(stream, block, layout):
    output_to_particle = layout["output_to_particle"]
    masses = block["mass"][output_to_particle]
    charges = block["charge"][output_to_particle]
    numbers = layout["atomic_numbers"]
    types, type_indices = np.unique(
        np.column_stack(
            (
                masses,
                block["sigma"][output_to_particle],
                block["epsilon"][output_to_particle],
                numbers,
            )
        ),
        axis=0,
        return_inverse=True,
    )
    _section(stream, "defaults", ["1 2 no 1.0 1.0"])
    _section(
        stream,
        "atomtypes",
        (
            f"T{i} {int(z)} {mass:.17g} 0 A {sigma:.17g} {epsilon:.17g}"
            for i, (mass, sigma, epsilon, z) in enumerate(types, 1)
        ),
    )
    rows = _template_rows(block, layout)
    templates = {}
    occurrences = []
    active_pairs = settle_terms = 0
    offsets = layout["molecule_offsets"]
    # Emit a definition once per distinct local atom and parameter inventory.
    for occurrence, (start, stop) in enumerate(
        zip(offsets[:-1], offsets[1:], strict=True)
    ):
        where = slice(start, stop)
        groups = layout["group_numbers"][where]
        atoms = tuple(
            f"{i} T{atom_type + 1} {group} {group_name} {name} {i} {charge:.17g} {mass:.17g}"
            for i, (atom_type, group, group_name, name, charge, mass) in enumerate(
                zip(
                    type_indices[where],
                    groups,
                    layout["group_names"][where],
                    layout["atom_names"][where],
                    charges[where],
                    masses[where],
                    strict=True,
                ),
                1,
            )
        )
        interactions, active, settle = _interactions(
            rows,
            occurrence,
            numbers[where],
            groups,
            layout["output_to_source"][where],
            layout["chemical_edges"],
        )
        active_pairs += active
        settle_terms += settle
        sections = (("atoms", atoms), *interactions)
        if sections not in templates:
            name = "MSM" if not templates else f"MSM{len(templates) + 1}"
            templates[sections] = name
            # Explicit pairs and exclusions own the complete nonbonded overrides.
            _section(stream, "moleculetype", [f"{name} 0"])
            for section, items in sections:
                if items:
                    _section(stream, section, items)
        occurrences.append(templates[sections])
    _section(stream, "system", ["MolSysMT explicit particle potential"])
    _section(
        stream,
        "molecules",
        (f"{name} {sum(1 for _ in run)}" for name, run in groupby(occurrences)),
    )
    return active_pairs, settle_terms, len(templates)


def write_topology(
    molecular_system,
    output_filename,
    particle_parameters=None,
    *,
    chemical_state=None,
    parameter_set_index=None,
    include_layout=False,
):
    """Write a self-contained TOP and return its declared atom correspondence."""
    block, facts = select_particles(
        molecular_system,
        particle_parameters,
        chemical_state,
        parameter_set_index,
        caller=_CALLER,
    )
    layout = _native_order(molecular_system, block, facts["chemical_state_index"])
    output_to_source = layout["output_to_source"]
    source_to_output = layout["source_to_output"]
    target = Path(output_filename)
    if target.suffix.lower() != ".top":
        raise ValueError("Supply a destination with a .top suffix.")
    inventory = evidence(block, len(source_to_output))
    with TemporaryDirectory(prefix=".molsysmt-gromacs-", dir=target.parent) as temp:
        path = Path(temp) / target.name
        with path.open("w", encoding="ascii", newline="\n") as stream:
            n_active, n_settle, n_types = _write_sections(stream, block, layout)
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
        "occurrence_map_sha256": json_sha256(
            {
                "groups": layout["output_to_source_group_indices"],
                "molecules": layout["output_to_source_molecule_indices"],
            }
        ),
        "n_molecule_occurrences": len(layout["output_to_source_molecule_indices"]),
        "n_molecule_types": n_types,
        "n_settle_terms": n_settle,
        "n_explicit_gromacs_exclusions": inventory["n_exceptions"],
        "n_active_pair_terms": n_active,
        "n_zero_exceptions": inventory["n_exceptions"] - n_active,
    }
    record_execution("gromacs_topology_export", **report)
    result = {**report, "atom_map": atom_map}
    if include_layout:
        result["layout"] = layout
    return result
