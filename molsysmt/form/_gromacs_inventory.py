"""Preserve molecule occurrences separately from chains and connectivity."""

import numpy as np
import pandas as pd

from molsysmt._private.smonitor import NotImplementedMethodError
from molsysmt._private.variables import is_all
from molsysmt._recorda import record_conversion_result

_WHOLE = "A parameterized GROMACS topology requires the complete atom inventory in source order."


def unsupported_projection(item, source, target, selection, structures, syntax):
    """Check the same selection limits as the resident readers before converting."""
    complete_inventory = target == source or (
        source == "parmed.GromacsTopologyFile" and target == "file:top"
    )
    if (
        complete_inventory
        or target in {"openmm.Topology", "molsysmt.Topology", "mdtraj.Topology"}
    ) and not is_all(structures):
        return (
            "structure_indices",
            "structures",
            "Use molsysmt.MolSys for structure selection.",
        )
    if item is not None and complete_inventory and not is_all(selection):
        from molsysmt.basic import select

        indices = select(item, selection=selection, syntax=syntax)
        if not _complete(item, indices):
            return "atom_indices", "topology", _WHOLE
    return None


def _size(item):
    return len(item.atoms) if hasattr(item, "atoms") else item.topology.getNumAtoms()


def _complete(item, indices):
    size = _size(item)
    return len(indices) == size and all(
        i == position for i, position in enumerate(indices)
    )


def require_complete_inventory(item, atom_indices, *, method):
    """Keep the entire ordered axis of an object carrying force-field terms."""
    if is_all(atom_indices):
        return
    from molsysmt._private.smonitor import ArgumentError
    from molsysmt.basic._index_validation import validate_element_indices

    if atom_indices is None:
        raise ArgumentError("atom_indices", caller=method)
    positions = validate_element_indices(
        item,
        atom_indices,
        "atom",
        "atom_indices",
        method,
        count_getter=lambda _: _size(item),
    )
    if not _complete(item, positions):
        raise NotImplementedMethodError(
            method=method,
            message=_WHOLE,
        )


def assign_occurrences(top, occurrences, *, source):
    """Apply complete occurrence evidence once, before selecting native groups."""
    if occurrences is not None:
        names, counts = zip(*occurrences, strict=True)
        top.reset_molecules(len(names))
        top.groups["molecule_index"] = pd.array(
            np.repeat(np.arange(len(names)), counts), dtype="Int64"
        )
        top.molecules["molecule_name"] = list(names)
        top.rebuild_molecules(redefine_indices=False, redefine_names=False)
        # Establish the entity axis first so its derivation cannot replace
        # the explicit molecule labels with names inferred from group types.
        top.rebuild_entities(redefine_names=False)
        top.rebuild_entities(
            redefine_indices=False, redefine_ids=False, redefine_types=False
        )
    else:
        top.rebuild_molecules()
        top.rebuild_entities()
    record_conversion_result(
        "gromacs_occurrences",
        source=source,
        membership=source if occurrences is not None else "native_group_inference",
        n_source_molecules=top.n_molecules,
    )
