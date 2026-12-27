"""Guard and record complete GROMACS parameter inventories."""

from molsysmt.form._gromacs_inventory import (
    require_complete_inventory as require_complete_inventory,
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
