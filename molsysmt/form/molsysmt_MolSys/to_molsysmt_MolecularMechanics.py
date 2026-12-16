from molsysmt._private.argdigest import arg_digest


@arg_digest(form="molsysmt.MolSys")
def to_molsysmt_MolecularMechanics(
    item, atom_indices="all", structure_indices="all", skip_digestion=False
):
    """
    Converting from molsysmt.MolSys to molsysmt.MolecularMechanics.


    Parameters
    ----------
    item : molecular system
        Argument item.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Atom positions to retain in native inventory order.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Structure indices (0-based) to include or process.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    molsysmt.MolecularMechanics
        Independent settings and aligned assignments on the retained inventory.
        Saved sets and mapped particle parameters require the full inventory.


    .. versionadded:: 1.0.0
    """

    import numpy as np

    from molsysmt._private.mechanics_parameters import checked_positions
    from molsysmt._private.smonitor import (
        ArgumentError,
        NotWithThisFormError,
        StructuralInconsistencyError,
    )
    from molsysmt._private.variables import is_all
    from molsysmt.form.molsysmt_MolecularMechanics.extract import extract

    mechanics = item.molecular_mechanics
    if mechanics is None:
        raise NotWithThisFormError(
            caller="molsysmt.convert",
            form="molsysmt.MolSys",
            requested_attribute="molecular_mechanics",
        )
    size = item._get_n_atoms()
    if mechanics._atom_count() is not None and mechanics._atom_count() != size:
        raise StructuralInconsistencyError(
            reason="Mechanical atom rows must match the complete MolSys atom axis."
        )
    if is_all(atom_indices):
        return mechanics.copy()
    if size is None:
        raise ArgumentError("atom_indices", caller="molsysmt.convert")
    positions = checked_positions(atom_indices, size)
    if item.topology is not None:
        positions.sort()
        if np.any(positions[1:] == positions[:-1]):
            raise ArgumentError(
                "atom_indices",
                caller="molsysmt.convert",
                message="Retain each inventory atom at most once.",
            )
    if (
        mechanics.n_parameter_sets
        or mechanics.n_particles is not None
        or mechanics.partial_charge_assignment is not None
        or mechanics.atom_type_assignment is not None
    ):
        # Only the parent knows the selected chemical graph and assignment maps.
        return item.extract(
            atom_indices=positions,
            structure_indices=structure_indices,
            copy_if_all=True,
        ).molecular_mechanics
    if mechanics.atoms_ff is None:
        return mechanics.copy()
    return extract(mechanics, atom_indices=positions, skip_digestion=True)
