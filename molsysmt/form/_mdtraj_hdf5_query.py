"""Query an MDTraj HDF5 path or borrowed reader on its original axes."""

from contextlib import nullcontext
from os import PathLike

import numpy as np
from depdigest import dep_digest

from molsysmt._private.attribute_derivation import DERIVED_ATTRIBUTE_DEPENDENCIES
from molsysmt._private.variables import is_all

_BOX = {"box", *DERIVED_ATTRIBUTE_DEPENDENCIES}
_AXES = {"atom_index", "n_atoms", "structure_index", "n_structures"}
_LABELS = {
    "atom_id",
    "atom_name",
    "atom_type",
    "group_index",
    "group_id",
    "group_name",
    "chain_index",
    "chain_id",
}
_COUNTS = {"n_groups", "n_chains"}


@dep_digest("mdtraj")
def _open(path):
    import mdtraj as md

    return md.open(str(path))


def _reader(item):
    return _open(item) if isinstance(item, (str, PathLike)) else nullcontext(item)


def _present(reader, requested):
    from ._engine_bonds import ANNOTATIONS, has_annotation
    from .mdtraj_HDF5TrajectoryFile._selection import _FIELDS

    stored = reader.root
    known = _AXES.intersection(requested)
    for name, (node, _) in _FIELDS.items():
        if name in requested and node in stored:
            known.add(name)
    if "cell_lengths" in stored and "cell_angles" in stored:
        known.update(_BOX.intersection(requested))
    if (
        "total_energy" in requested
        and "kineticEnergy" in stored
        and "potentialEnergy" in stored
    ):
        known.add("total_energy")

    inventory = requested.difference(_AXES, _FIELDS, _BOX, {"total_energy"})
    if inventory and "topology" in stored:
        top = reader.topology
        if top is not None and top.n_atoms == stored.coordinates.shape[1]:
            known.update(
                name
                for name in inventory
                if name not in ANNOTATIONS or has_annotation(top, name)
            )
    return known


def present_attributes(item, requested):
    """Check stored fields without reading a trajectory record."""
    requested = set(requested)
    if requested <= _AXES:
        return requested
    with _reader(item) as reader:
        return _present(reader, requested)


def _read_series(reader, atoms, rows, names):
    from molsysmt._private.attribute_derivation import derive_box_attribute

    from .mdtraj_HDF5TrajectoryFile._selection import read_fields

    available = _present(reader, names)
    raw = available - _BOX - {"total_energy"}
    if available & _BOX:
        raw.add("box")
    if "total_energy" in available:
        raw.update(("kinetic_energy", "potential_energy"))
    # MDTraj always returns vectors, even on a time-only read. The empty
    # atom query uses at most one placeholder particle for system fields.
    subset = atoms if raw.intersection({"coordinates", "velocities"}) else []
    result = read_fields(reader, subset, rows, fields=raw) if raw else {}
    if "total_energy" in available:
        result["total_energy"] = result["kinetic_energy"] + result["potential_energy"]
    for name in available.intersection(DERIVED_ATTRIBUTE_DEPENDENCIES):
        result[name] = derive_box_attribute(name, result["box"])
    return {name: result.get(name) for name in names}


def project_query(item, element, selection, structure_indices, requested):
    """Resolve flat numeric selections before pipes split topology and vectors."""
    from molsysmt.basic._index_validation import (
        validate_element_indices,
        validate_structure_indices,
    )

    from .mdtraj_HDF5TrajectoryFile._selection import _FIELDS, inventory

    names = set(requested)
    if names == {"n_structures"} and is_all(selection):
        # Keep the path reader's streaming fallback if len() is unavailable.
        return None
    if selection is None or (isinstance(selection, str) and not is_all(selection)):
        return None
    if not is_all(selection):
        try:
            axis = np.asarray(selection)
        except ValueError:
            return None
        if axis.ndim > 1 or (axis.size and axis.dtype.kind not in "iu"):
            return None
    atom_view = element == "atom" or not is_all(selection)
    supported = _AXES | _BOX | _FIELDS.keys() | _LABELS | _COUNTS | {"total_energy"}
    if not names <= supported:
        return None
    if not atom_view and names & (_LABELS | {"atom_index"}):
        return None
    with _reader(item) as reader:
        n_atoms = int(reader.root.coordinates.shape[1])
        n_rows = len(reader)
        atoms = validate_element_indices(
            item,
            selection,
            "atom",
            "selection",
            "molsysmt.get",
            count_getter=lambda _: n_atoms,
        )
        rows = validate_structure_indices(
            item, structure_indices, "molsysmt.get", count_getter=lambda _: n_rows
        )
        output = {}
        if "atom_index" in names:
            output["atom_index"] = list(range(n_atoms)) if is_all(atoms) else atoms
        if "n_atoms" in names:
            output["n_atoms"] = n_atoms if is_all(atoms) else len(atoms)
        if "structure_index" in names:
            output["structure_index"] = list(range(n_rows)) if is_all(rows) else rows
        if "n_structures" in names:
            output["n_structures"] = n_rows if is_all(rows) else len(rows)
        labels = names.intersection(_LABELS | _COUNTS)
        if labels:
            from molsysmt.basic import get

            if "topology" in reader.root:
                topology, _ = inventory(reader, "all", project_query)
                output.update(
                    get(
                        topology,
                        element="atom" if atom_view else "system",
                        selection=atoms,
                        output_type="dictionary",
                        **dict.fromkeys(labels, True),
                    )
                )
            else:
                output.update(dict.fromkeys(labels))
        series = names - output.keys()
        if series:
            output.update(_read_series(reader, atoms, rows, series))
    return output
