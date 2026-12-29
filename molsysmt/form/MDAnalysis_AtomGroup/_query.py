"""Keep local AtomGroup positions when querying native-backed attributes."""

import numpy as np

from molsysmt._private.variables import is_all

_PARENTS = {"group", "component", "molecule", "chain", "entity"}
_MEMBERSHIP = {"atom_index", "atom_name", "atom_id", "atom_type", "n_atoms"}
_SERIES = {"coordinates", "velocities", "box", "time"}


def _local_members(members, occurrences):
    """Pair each local occurrence with its column in a native membership row."""
    return sorted(
        (local, column)
        for column, atom in enumerate(members)
        for local in occurrences[atom]
    )


def _project_positions(rows, element, inverse, size):
    """Restore local references without multiplying physical bonds."""
    occurrences = [[] for _ in range(size)]
    for position, atom in enumerate(inverse):
        occurrences[atom].append(position)

    if element in _PARENTS and "atom_index" in rows:
        members = [_local_members(row, occurrences) for row in rows["atom_index"]]
        rows["atom_index"] = [[pos for pos, _ in row] for row in members]
        if "n_atoms" in rows:
            rows["n_atoms"] = [len(row) for row in members]
        for field in ("atom_id", "atom_name", "atom_type"):
            if rows.get(field) is not None:
                rows[field] = [
                    [labels[col] for _, col in row]
                    for row, labels in zip(members, rows[field], strict=True)
                ]

    def neighbors(atoms):
        return sorted(pos for atom in atoms for pos in occurrences[atom])

    if rows.get("bonded_atoms") is not None:
        atoms = rows["bonded_atoms"]
        rows["bonded_atoms"] = (
            neighbors(atoms)
            if element in {"system", "bond"}
            else [neighbors(row) for row in atoms]
        )

    def endpoint(atom):
        if len(occurrences[atom]) != 1:
            from molsysmt._private.smonitor import NotWithThisFormError

            raise NotWithThisFormError(
                form="MDAnalysis.AtomGroup",
                requested_attribute="bonded_atom_pairs",
                message="A retained bond has a repeated endpoint. Query pairs on a unique AtomGroup.",
            )
        return occurrences[atom][0]

    def pairs(edges):
        return [[endpoint(a), endpoint(b)] for a, b in edges]

    if rows.get("bonded_atom_pairs") is not None:
        edges = rows["bonded_atom_pairs"]
        rows["bonded_atom_pairs"] = (
            [pairs(row) for row in edges] if element in _PARENTS else pairs(edges)
        )


def query_source_axis(
    item, element, indices, structure_indices, chemical_state, requested
):
    from molsysmt.basic import get

    from .attributes import attributes

    parent = item.indices
    positions = slice(None)
    if element == "atom" and not is_all(indices):
        positions = np.asarray(indices, dtype=np.intp)
    values = {name: None for name in requested if not attributes[name]}
    if element in {"atom", "system"}:
        if "n_atoms" in requested:
            values["n_atoms"] = (
                len(parent) if isinstance(positions, slice) else len(positions)
            )
        series = _SERIES.intersection(requested)
        metadata = {"n_structures", "structure_id", "structure_index"}.intersection(
            requested
        )
        if not series and metadata == {"n_structures"} and is_all(structure_indices):
            trajectory = getattr(item.universe, "trajectory", None)
            values["n_structures"] = len(trajectory) if trajectory is not None else 0
        elif series or metadata:
            from molsysmt.form.MDAnalysis_Universe.get_structural_attributes import (
                _get_frame_indices,
                _read_fields,
            )

            frames = _get_frame_indices(item.universe, structure_indices)
            if "n_structures" in metadata:
                values["n_structures"] = len(frames)
            if "structure_index" in metadata:
                values["structure_index"] = frames
            if "structure_id" in metadata:
                values["structure_id"] = [str(frame) for frame in frames]
            if series:
                trajectory = getattr(item.universe, "trajectory", None)
                fields = (
                    _read_fields(item.universe, parent[positions], frames, series)
                    if trajectory is not None and structure_indices is not None
                    else {}
                )
                values.update((name, fields.get(name)) for name in series)

    if element == "atom":
        if "atom_index" in requested:
            values["atom_index"] = (
                list(range(len(parent))) if is_all(indices) else positions.tolist()
            )
        if "atom_name" in requested:
            from .get_topological_attributes import get_atom_name_from_atom

            values["atom_name"] = get_atom_name_from_atom(
                item, indices=indices, skip_digestion=True
            )
        if "atom_id" in requested:
            ids = getattr(item, "ids", parent)
            values["atom_id"] = ids[positions].astype(str).tolist()

    remaining = dict.fromkeys((name for name in requested if name not in values), True)
    if not remaining:
        return values

    from molsysmt.form.MDAnalysis_Topology._read_native import read_native

    # The native graph contains one row per retained parent atom in source order.
    retained, inverse = np.unique(parent, return_inverse=True)
    if chemical_state == "structure":
        from .to_molsysmt_MolSys import to_molsysmt_MolSys

        native = to_molsysmt_MolSys(
            item, structure_indices=structure_indices, skip_digestion=True
        )
    else:
        native = read_native(
            item.universe._topology, atom_indices=retained, skip_digestion=True
        )
    if element in _PARENTS and not _MEMBERSHIP.isdisjoint(remaining):
        remaining["atom_index"] = True
    rows = get(
        native,
        element=element,
        selection=inverse[positions].tolist() if element == "atom" else indices,
        chemical_state=chemical_state,
        output_type="dictionary",
        **remaining,
    )
    if not np.array_equal(parent, retained):
        if element == "system" and rows.get("formal_charge") is not None:
            charges = rows["formal_charge"]
            rows["formal_charge"] = [charges[index] for index in inverse]
        if not {"atom_index", "bonded_atoms", "bonded_atom_pairs"}.isdisjoint(rows):
            _project_positions(rows, element, inverse, len(retained))
    if element == "atom" and not len(parent):
        for name in rows:
            if rows[name] is None and name.startswith(
                ("group_", "chain_", "entity_", "molecule_", "component_")
            ):
                rows[name] = []
    values.update(rows)
    return values
