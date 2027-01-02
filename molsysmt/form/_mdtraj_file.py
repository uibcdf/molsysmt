"""Common operations on MDTraj file readers."""

import numpy as np

from molsysmt._private.smonitor import ArgumentError
from molsysmt._private.variables import is_all


def reader_topology(item, n_atoms, caller):
    """Check the provider inventory against the structural width without reading frames."""
    topology = item.topology
    if topology is None or topology.n_atoms != n_atoms:
        raise ArgumentError(
            "item",
            caller=caller,
            message="The reader topology and coordinates must share an atom axis.",
        )
    return topology


def reader_inventory_getters(form, attributes, source, elements):
    """Bind supported row queries to the provider's existing MDTraj topology."""
    from ._query_delegation import make_native_getter
    from .mdtraj_Topology import get_topological_attributes as native

    getters = {}
    for name in native.__all__:
        field, element = name[4:].rsplit("_from_", 1)
        if (
            element in elements
            and attributes.get(field)
            and name
            not in {
                "get_atom_index_from_atom",
                "get_n_atoms_from_system",
                "get_n_groups_from_system",
                "get_n_groups_from_atom",
            }
        ):
            getter = make_native_getter(name, getattr(native, name), form, source)
            getter.__doc__ = getter.__doc__.replace("mdtraj.Topology", form)
            getters[name] = getter
    return getters


def selected_structures(indices, size, caller):
    """Normalize positions on a resident structure axis, including negative offsets."""
    if is_all(indices):
        return slice(None), size
    positions = np.asarray(indices)
    if positions.ndim != 1 or (positions.size and positions.dtype.kind not in "iu"):
        raise ArgumentError("structure_indices", value=indices, caller=caller)
    if np.any(positions >= size) or np.any(positions < -size):
        raise ArgumentError("structure_indices", value=indices, caller=caller)
    return positions.astype(np.intp, copy=False), len(positions)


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


def shared_cell(lengths, angles, count, caller):
    """Convert one PDB or AMBER unit cell and repeat it on the selected axis."""
    if lengths is None and angles is None:
        return None
    from molsysmt import pyunitwizard as puw
    from molsysmt.pbc import get_box_from_lengths_and_angles

    if any(np.shape(field) not in ((3,), (1, 3)) for field in (lengths, angles)):
        raise ArgumentError(
            "item", caller=caller, message="Expected one cell length and angle triple."
        )
    box = get_box_from_lengths_and_angles(
        puw.quantity(np.atleast_2d(lengths), "angstrom"),
        puw.quantity(np.atleast_2d(angles), "degree"),
    )
    return box[np.zeros(count, dtype=np.intp)]


def count_structures(path, structure_indices):
    import mdtraj as md

    with md.open(path) as reader:
        if not is_all(structure_indices):
            return len(structure_indices)
        try:
            return len(reader)
        except (TypeError, OSError, RuntimeError) as error:
            length_error = error

    # Start with a fresh cursor even if the failed length query advanced it.
    with md.open(path) as reader:
        count = 0
        while True:
            try:
                fields = reader.read(n_frames=1)
            except Exception as error:
                raise error from length_error
            # HDF5 returns an empty list at EOF, XTC returns empty arrays.
            if not fields or len(fields[0]) == 0:
                return count
            count += len(fields[0])
