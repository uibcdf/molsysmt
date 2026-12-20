"""Guard and record complete GROMACS parameter inventories."""

from molsysmt._private.smonitor import ArgumentError, NotImplementedMethodError
from molsysmt._private.variables import is_all


def require_complete_inventory(item, atom_indices, *, method):
    """Reject requests that would change the parameterized atom axis."""
    if is_all(atom_indices):
        return
    if atom_indices is None:
        raise ArgumentError("atom_indices", caller=method)

    from molsysmt.basic._index_validation import validate_element_indices

    n_atoms = len(item.atoms)
    indices = validate_element_indices(
        item,
        atom_indices,
        "atom",
        "atom_indices",
        method,
        count_getter=lambda _: n_atoms,
    )
    if len(indices) != n_atoms or any(
        index != position for position, index in enumerate(indices)
    ):
        raise NotImplementedMethodError(
            method=method,
            message="A parameterized GROMACS topology requires the complete atom inventory in source order.",
        )


def record_inventory(item, target):
    """Record the inventory delivered by the reader or writer."""
    from molsysmt._recorda import record_conversion_result

    record_conversion_result(
        "gromacs_parameter_inventory",
        target=target,
        n_atoms=len(item.atoms),
        n_explicit_pair_adjustments=len(item.adjusts),
        source_atom_indices="all",
        order="source_order",
    )
