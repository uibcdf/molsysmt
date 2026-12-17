"""Delivering assigned OpenFF partial charges on the atom axis."""

from molsysmt._private.argdigest import arg_digest


@arg_digest(form="openff.Topology")
def get_partial_charge_from_atom(item, indices="all", skip_digestion=False):
    """
    Getting partial charge from atom in form openff.Topology.


    Parameters
    ----------
    item : molecular system
        OpenFF Topology supplying the atom order and charge assignments.
    indices : array-like, default='all'
        Atom positions to read in request order, including repetitions.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    quantity or None
        Independent partial charges in elementary charge units, or None
        when the source has no assignments.
        Unassigned molecules contribute NaN at their atom positions.


    .. versionadded:: 1.0.0
    """
    from ..openff_Molecule._atom_data import partial_charge_quantity

    return partial_charge_quantity(item, indices)


@arg_digest(form="openff.Topology")
def get_partial_charge_from_system(item, skip_digestion=False):
    """
    Getting partial charge from system in form openff.Topology.


    Parameters
    ----------
    item : molecular system
        OpenFF Topology supplying the atom order and charge assignments.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    quantity or None
        Independent partial charges in elementary charge units, or None
        when the source has no assignments.
        Unassigned molecules contribute NaN at their atom positions.


    .. versionadded:: 1.0.0
    """

    return get_partial_charge_from_atom(item, skip_digestion=True)
