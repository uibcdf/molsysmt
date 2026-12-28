from molsysmt._private.argdigest import arg_digest
from molsysmt._private.smonitor import ArgumentError, NotImplementedMethodError
from molsysmt.form._resident_edits import destinations as _destinations

__all__ = [
    "set_group_name_to_group",
    "set_coordinates_to_atom",
    "set_coordinates_to_system",
]


@arg_digest(form="pdbfixer.PDBFixer")
def set_group_name_to_group(item, indices="all", value=None, skip_digestion=False):
    """
    Rejecting group renaming without updating PDBFixer repair state.


    Parameters
    ----------
    item : molecular system
        Repair object whose inventory must remain unchanged.
    indices : object, default='all'
        Selected groups.
    value : object, default=None
        Requested group labels.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    .. versionadded:: 1.0.0
    """
    raise NotImplementedMethodError(
        method="renaming groups in a PDBFixer repair object",
        caller=set_group_name_to_group,
    )


@arg_digest(form="pdbfixer.PDBFixer")
def set_coordinates_to_atom(
    item, indices="all", structure_indices="all", value=None, skip_digestion=False
):
    """Setting selected positions in a PDBFixer pose.

    Parameters
    ----------
    item : pdbfixer.PDBFixer
        Repair object whose positions will be replaced in memory.
    indices : str or list of int, default='all'
        Distinct atom positions in assignment order.
    structure_indices : str or list of int, default='all'
        The single pose, selected by 'all' or [0].
    value : quantity, default=None
        Finite length coordinates of shape (1, n_selected_atoms, 3).
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Notes
    -----
    The edit keeps the topology, box, sequence records and repair decisions.
    It does not run a repair step.

    .. versionadded:: 1.0.0
    """
    import numpy as np
    from openmm import unit

    from molsysmt import pyunitwizard as puw

    from ._selection import check_positions

    check_positions(item, set_coordinates_to_atom)
    rows = _destinations(structure_indices, 1, "structure_indices")
    atoms = _destinations(indices, item.topology.getNumAtoms(), "indices")
    if not len(rows) or not len(atoms):
        return

    xyz = None if value is None else np.asarray(puw.get_value(value, to_unit="nm"))
    if xyz is None or xyz.shape != (1, len(atoms), 3) or not np.isfinite(xyz).all():
        raise ArgumentError(
            "value",
            caller=set_coordinates_to_atom,
            message=f"Supply finite coordinates of shape (1, {len(atoms)}, 3).",
        )
    updated = np.array(
        item.positions.value_in_unit(unit.nanometer), dtype=float, copy=True
    )
    if updated.shape != (item.topology.getNumAtoms(), 3):
        raise ArgumentError(
            "positions",
            caller=set_coordinates_to_atom,
            message="PDBFixer positions must have shape (n_atoms, 3).",
        )
    updated[atoms] = xyz[0]
    item.positions = unit.Quantity(updated, unit.nanometer)


@arg_digest(form="pdbfixer.PDBFixer")
def set_coordinates_to_system(
    item, structure_indices="all", value=None, skip_digestion=False
):
    """Replacing the full PDBFixer pose without changing its topology.

    Parameters
    ----------
    item : pdbfixer.PDBFixer
        Repair object to update in memory.
    structure_indices : str or list of int, default='all'
        The single pose, selected by 'all' or [0].
    value : quantity, default=None
        Finite length coordinates of shape (1, n_atoms, 3).
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    .. versionadded:: 1.0.0
    """
    return set_coordinates_to_atom(
        item, structure_indices=structure_indices, value=value, skip_digestion=True
    )
