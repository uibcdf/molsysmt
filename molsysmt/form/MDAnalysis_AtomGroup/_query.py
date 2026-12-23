"""Keep local AtomGroup positions when querying native-backed attributes."""

import numpy as np

from molsysmt._private.variables import is_all


def query_source_axis(
    item, element, indices, structure_indices, chemical_state, requested
):
    from molsysmt.basic import get
    from molsysmt.form.MDAnalysis_Universe.get_structural_attributes import (
        _get_frame_indices,
        _read_fields,
    )

    from .attributes import attributes

    structural = [
        field
        for field in requested
        if field in {"coordinates", "velocities", "box", "time"}
    ]
    if element != "atom" and (
        element != "system" or (not structural and "n_atoms" not in requested)
    ):
        return None

    parent = item.indices
    positions = (
        np.arange(len(parent))
        if is_all(indices)
        else np.asarray(indices, dtype=np.intp)
    )
    selected = parent[positions]
    values = {name: None for name in requested if not attributes[name]}
    if "n_atoms" in requested:
        values["n_atoms"] = len(selected)
    if structural:
        frames = _get_frame_indices(item.universe, structure_indices)
        trajectory = getattr(item.universe, "trajectory", None)
        fields = (
            _read_fields(item.universe, selected, frames, structural)
            if trajectory is not None and structure_indices is not None
            else {}
        )
        values.update((name, fields.get(name)) for name in structural)

    if element == "atom":
        if "atom_index" in requested:
            values["atom_index"] = positions.tolist()
        if "atom_name" in requested:
            from .get_topological_attributes import get_atom_name_from_atom

            values["atom_name"] = get_atom_name_from_atom(
                item, indices=positions, skip_digestion=True
            )
        if "atom_id" in requested:
            ids = getattr(item, "ids", parent)
            values["atom_id"] = ids[positions].astype(str).tolist()

    remaining = dict.fromkeys((name for name in requested if name not in values), True)
    if not remaining:
        return values
    if element == "system":
        values.update(
            get(
                item,
                structure_indices=structure_indices,
                chemical_state=chemical_state,
                output_type="dictionary",
                **remaining,
            )
        )
    else:
        from .to_molsysmt_MolSys import to_molsysmt_MolSys

        # Atom-level fields may still need the retained graph or the canonical
        # group inventory. Read that topology once and translate all query rows.
        frames = structure_indices if chemical_state == "structure" else []
        native = to_molsysmt_MolSys(item, structure_indices=frames, skip_digestion=True)
        native_positions = np.searchsorted(np.unique(parent), selected).tolist()
        values.update(
            get(
                native,
                element="atom",
                selection=native_positions,
                chemical_state=chemical_state,
                output_type="dictionary",
                **remaining,
            )
        )
    return values
