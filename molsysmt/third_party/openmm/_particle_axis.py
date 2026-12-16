"""Transport a prepared native axis to the contiguous groups required by OpenMM."""

from collections import Counter

import numpy as np

from molsysmt._private.atom_maps import SCHEMA, direct
from molsysmt._private.smonitor import ArgumentError, StructuralInconsistencyError

CALLER = "molsysmt.third_party.openmm.build_parameterized_system"


def _fail(reason):
    raise StructuralInconsistencyError(reason=reason, caller=CALLER)


def _particle_order(topology):
    """Preserve group indices and source order within each declared group."""
    atoms = topology.atoms
    if atoms[["atom_name", "atom_id"]].isna().any().any():
        _fail("Assign atom names and IDs before verifying the prepared OpenMM axis.")
    groups = atoms["group_index"].to_numpy(dtype=np.int64, na_value=-1)
    chains = atoms["chain_index"].to_numpy(dtype=np.int64, na_value=-1)
    if not len(groups) or np.any((groups < 0) | (groups >= len(topology.groups))):
        _fail("OpenMM requires a declared group for every prepared atom.")
    if np.any((chains < 0) | (chains >= len(topology.chains))):
        _fail("OpenMM requires a declared chain for every prepared atom.")
    order = np.argsort(groups, kind="stable")
    groups, chains = groups[order], chains[order]
    boundaries = np.diff(groups) != 0
    if 1 + np.count_nonzero(boundaries) != len(topology.groups):
        _fail("Remove empty groups before OpenMM parameterization.")
    if np.any(~boundaries & (np.diff(chains) != 0)):
        _fail("Assign all atoms of each group to a single chain for OpenMM export.")
    if np.any(np.diff(chains) < 0):
        _fail(
            "Group order must follow the declared chain order for mapped OpenMM export."
        )
    return order


def prepare_axis(source, structure_index):
    """Avoid copying resident domains for an already compatible atom axis."""
    from molsysmt import permute_atoms

    topology = source.topology
    if (
        topology is None
        or source.chemical_states is None
        or source.structures is None
        or not source.structures.n_structures
    ):
        _fail("Supply a prepared native topology, chemical state and coordinates.")
    if structure_index >= source.structures.n_structures:
        raise ArgumentError("structure_indices", value=structure_index, caller=CALLER)
    order = _particle_order(topology)
    if not np.array_equal(order, np.arange(len(order))):
        # Reorder only the requested structure, retaining the full chemistry.
        if source.structures.n_structures > 1:
            source = source.extract(structure_indices=[structure_index])
        transformed = permute_atoms(source, atom_indices=order, return_report=True)
        return transformed["molecular_system"], transformed["report"], 0

    ids = topology.atoms["atom_id"].to_numpy()
    names = topology.atoms["atom_name"].to_numpy()
    mapping = direct(
        dict(
            schema=SCHEMA,
            n_source_atoms=len(order),
            n_output_atoms=len(order),
            source_to_output_atom_indices=order,
            output_to_source_atom_indices=order.copy(),
            source_atom_ids=ids,
            output_atom_ids=ids,
            source_atom_names=names,
            output_atom_names=names,
        )
    )
    return source, mapping, structure_index


def verify_export(source, topology, mapping, structure_index, coordinates):
    """Check particle traversal, selected coordinates and mapped covalent edges."""
    from molsysmt import pyunitwizard as puw

    state = topology._molsysmt_chemical_state_index
    if state is None or coordinates is None:
        _fail("A prepared chemical state and structure are required.")
    forward = mapping["source_to_output_atom_indices"]
    inverse = mapping["output_to_source_atom_indices"]
    inventory = source.topology.atoms
    if topology.getNumAtoms() != len(inventory):
        _fail("The OpenMM topology must represent every prepared atom exactly once.")
    for i, (atom, row) in enumerate(
        zip(
            topology.atoms(),
            inventory.iloc[inverse].itertuples(index=False),
            strict=True,
        )
    ):
        if (
            atom.index,
            atom.name,
            atom.id,
            atom.residue.index,
            atom.residue.chain.index,
        ) != (i, row.atom_name, row.atom_id, row.group_index, row.chain_index):
            _fail(f"OpenMM particle {i} does not match prepared atom {inverse[i]}.")

    positions = puw.get_value(coordinates, to_unit="nm")
    if positions.shape != (1, len(inventory), 3) or not np.isfinite(positions).all():
        _fail("Supply one finite Cartesian position for every prepared atom.")
    original = source.structures.get_coordinates(structure_indices=[structure_index])
    if not np.array_equal(positions[:, forward], puw.get_value(original, to_unit="nm")):
        _fail("The exported coordinates disagree with the prepared atom map.")

    bonds = source.chemical_states.get_bonds(chemical_state=state)
    endpoints = bonds[["atom1_index", "atom2_index"]].to_numpy(dtype=int)
    expected = Counter(map(tuple, np.sort(forward[endpoints], axis=1)))
    actual = Counter(tuple(sorted((a.index, b.index))) for a, b in topology.bonds())
    if actual != expected:
        _fail(
            "OpenMM bonds disagree with the mapped bonds of the selected chemical state."
        )
    return len(bonds)


def coordinates_nm(value, size):
    """Return a single finite particle axis in canonical digest order."""
    from molsysmt import pyunitwizard as puw

    if not puw.is_quantity(value) or not puw.check(
        puw.get_unit(value), dimensionality={"[L]": 1}
    ):
        raise ValueError("Missing length units.")
    array = puw.get_value(value, to_unit="nm")
    if np.ma.is_masked(array) or np.asarray(array).dtype.kind not in "fiu":
        raise ValueError("Invalid coordinates.")
    xyz = np.asarray(array, dtype="<f8")
    if xyz.shape != (1, size, 3) or not np.isfinite(xyz).all():
        raise ValueError("Invalid coordinate axis.")
    return xyz[0]


def rigid_water_input(exported, topology):
    """Give OpenMM its HOH label on a private axis for declared water groups."""
    from molsysmt.form.openmm_Topology.copy import copy as copy_topology

    declared = (
        exported.topology.groups["group_type"]
        .eq("water")
        .fillna(False)
        .to_numpy(dtype=bool)
    )
    renamed = []
    triangles = set()
    for residue in topology.residues():
        if residue.name != "HOH" and not declared[residue.index]:
            continue
        real = [a for a in residue.atoms() if a.element is not None]
        if sorted(a.element.atomic_number for a in real) != [1, 1, 8]:
            _fail(
                f"Rigid water group {residue.index} needs one oxygen and two hydrogens."
            )
        i, j, k = sorted(a.index for a in real)
        triangles.update(((i, j), (i, k), (j, k)))
        if residue.name != "HOH":
            renamed.append(residue.index)
    if renamed:
        topology = copy_topology(topology, skip_digestion=True)
        groups = list(topology.residues())
        for index in renamed:
            groups[index].name = "HOH"
    return topology, renamed, triangles


def verify_rigid_water(system, renamed, triangles):
    """Require effective O–H and H–H targets before certifying rigid water."""
    from openmm import unit

    count = len(triangles)
    if count:
        for index in range(system.getNumConstraints()):
            a, b, d = system.getConstraintParameters(index)
            key = (min(a, b), max(a, b))
            if key in triangles:
                distance = d.value_in_unit(unit.nanometer)
                if not np.isfinite(distance) or distance <= 0:
                    _fail("A rigid water constraint has an invalid distance.")
                triangles.remove(key)
        if triangles:
            _fail(f"OpenMM omitted {len(triangles)} requested rigid water distances.")
    return dict(
        n_groups=count // 3,
        n_normalized_groups=len(renamed),
        n_verified_distances=count,
        parameterization_name="HOH",
    )
