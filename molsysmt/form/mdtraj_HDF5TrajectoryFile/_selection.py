"""Project HDF5 inventories and gather aligned structural fields."""

import numpy as np

from molsysmt import pyunitwizard as puw
from molsysmt._private.smonitor import ArgumentError
from molsysmt._private.variables import is_all

_FIELDS = {
    "coordinates": ("coordinates", "nm"),
    "velocities": ("velocities", "nm/ps"),
    "time": ("time", "ps"),
    "temperature": ("temperature", "K"),
    "kinetic_energy": ("kineticEnergy", "kJ/mol"),
    "potential_energy": ("potentialEnergy", "kJ/mol"),
}


def inventory(reader, atom_indices, caller):
    from molsysmt.form.mdtraj_Topology._selection import retained_atoms

    topology = reader.topology
    if topology is None or topology.n_atoms != reader.root.coordinates.shape[1]:
        raise ArgumentError(
            "item",
            caller=caller,
            message="An embedded MDTraj topology matching the coordinate atom axis is required.",
        )
    return topology, retained_atoms(topology, atom_indices, caller)


def structure_runs(reader, requested, caller):
    """Return contiguous source intervals, unique positions and the output gather."""
    total = len(reader)
    if is_all(requested):
        return ([(0, total)] if total else []), None, None
    indices = np.asarray(requested)
    if indices.ndim != 1 or (indices.size and indices.dtype.kind not in "iu"):
        raise ArgumentError("structure_indices", value=requested, caller=caller)
    indices = np.where(indices < 0, indices + total, indices)
    if np.any((indices < 0) | (indices >= total)):
        raise ArgumentError("structure_indices", value=requested, caller=caller)
    if not indices.size:
        return [], None, None
    unique, order = np.unique(indices, return_inverse=True)
    gaps = np.flatnonzero(np.diff(unique) != 1) + 1
    runs = [(int(part[0]), len(part)) for part in np.split(unique, gaps)]
    return runs, unique, None if np.array_equal(unique, indices) else order


def atom_query(indices, n_atoms):
    """Read each atom once. PyTables rejects repeated and empty fancy indices."""
    if is_all(indices):
        return None, None
    from molsysmt.basic._index_validation import validate_element_indices

    indices = validate_element_indices(
        None,
        indices,
        "atom",
        "atom_indices",
        atom_query,
        count_getter=lambda _: n_atoms,
    )
    if not indices:
        # MDTraj also fetches system fields in this call. Drop the placeholder
        # before exposing coordinates or velocities.
        return ([0] if n_atoms else None), np.empty(0, dtype=np.intp)
    unique, order = np.unique(indices, return_inverse=True)
    return unique, None if np.array_equal(unique, indices) else order


def read_fields(reader, atom_indices, structure_indices, *, fields=None):
    """Materialize one resident selection with MDTraj's storage-unit decoding."""
    n_atoms = reader.root.coordinates.shape[1]
    read_atoms, atom_order = atom_query(atom_indices, n_atoms)
    runs, _, order = structure_runs(reader, structure_indices, read_fields)
    position = reader.tell()
    try:
        blocks = []
        for start, count in runs:
            reader.seek(start)
            blocks.append(reader.read(n_frames=count, atom_indices=read_atoms))
    finally:
        reader.seek(position)

    def quantity(name, unit):
        if not blocks:
            node = getattr(reader.root, name, None)
            if node is None:
                return None
            shape = node.shape[1:]
            if name in {"coordinates", "velocities"} and not is_all(atom_indices):
                shape = (len(atom_indices), 3)
            return puw.quantity(np.empty((0, *shape), dtype=node.dtype), unit)
        values = getattr(blocks[0], name)
        if values is None:
            return None
        if len(blocks) > 1:
            values = np.concatenate([getattr(block, name) for block in blocks])
        if order is not None:
            values = values[order]
        if name in {"coordinates", "velocities"} and atom_order is not None:
            values = values[:, atom_order, :]
        return puw.quantity(values, unit)

    result = {
        key: quantity(name, unit)
        for key, (name, unit) in _FIELDS.items()
        if fields is None or key in fields
    }
    if fields is None or "box" in fields:
        from molsysmt.pbc import get_box_from_lengths_and_angles

        lengths, angles = (
            quantity("cell_lengths", "nm"),
            quantity("cell_angles", "degrees"),
        )
        result["box"] = (
            get_box_from_lengths_and_angles(lengths, angles)
            if lengths is not None and angles is not None
            else None
        )
    return result
