import numpy as np

from molsysmt._private.argdigest import arg_digest
from molsysmt._private.smonitor import StructuralInconsistencyError
from molsysmt._private.variables import is_all

form = "molsysmt.MolSys"

###### Set

## to atom


@arg_digest(form=form)
def set_partial_charge_to_atom(item, indices="all", value=None, skip_digestion=False):
    """Setting mechanical partial charges in elementary-charge units.

    Parameters
    ----------
    item : molsysmt.MolSys
        Native system owning the complete atom inventory and mechanical store.
    indices : str, list, tuple or numpy.ndarray, default='all'
        Atom indices (0-based) to assign. An empty selection changes nothing.
    value : quantity, list or numpy.ndarray, default=None
        Finite one-dimensional charges aligned with selected atoms. Bare values
        use elementary charge. None clears charges only for indices='all'.
    skip_digestion : bool, default=False
        Whether to skip argument digestion.

    Notes
    -----
    Writes MolecularMechanics without changing formal charges in ChemicalStates.
    Native storage uses elementary charge regardless of configured output units.
    Explicit replacement clears named charge-assignment provenance.

    .. versionadded:: 1.0.0
    """
    from molsysmt._private.mechanics_parameters import assign_vector

    if not is_all(indices) and not len(indices):
        return
    n_atoms = item.get_n_atoms()
    if n_atoms is None:
        raise StructuralInconsistencyError(
            reason="Partial-charge editing requires a MolSys atom axis."
        )
    assign_vector(
        item.molecular_mechanics, "partial_charge", indices, value, parent_size=n_atoms
    )


@arg_digest(form=form)
def set_atom_ff_type_to_atom(item, indices="all", value=None, skip_digestion=False):
    """Setting manual mechanical type labels on the MolSys atom axis.

    Parameters
    ----------
    item : molsysmt.MolSys
        Native system supplying an atom domain and its mechanical store.
    indices : str, list, tuple or numpy.ndarray, default='all'
        Atom indices (0-based) in value order. An empty selection changes nothing.
    value : list, tuple, numpy.ndarray or None, default=None
        One-dimensional string labels aligned with selected atoms. None clears
        the full column and is unavailable for partial selections.
    skip_digestion : bool, default=False
        Whether to skip argument digestion for already validated inputs.

    Returns
    -------
    None
        The existing mechanical domain is updated in place.

    Raises
    ------
    ArgumentError
        If indices or value shape are invalid, or a partial edit uses None.
    StructuralInconsistencyError
        If the atom domain is absent or the mechanical table has a different size.

    Notes
    -----
    Unknown unselected labels remain missing. Partial initialization allocates
    the full source atom axis, not only the selected rows. Manual replacement
    delegates to MolecularMechanics and clears named typing provenance while
    preserving charges, chemical assignments and coordinates. Labels are
    dimensionless; they are not element symbols or a named chemical calculation.
    Mechanical edits require explicit owner invalidation of dependent analyses.

    See Also
    --------
    molsysmt.basic.set : Setting molecular attribute values.
    molsysmt.build.assign_autodock_atom_types : Assigning named AutoDock types.

    Examples
    --------
    >>> from molsysmt.native import MolSys
    >>> molsys = MolSys(n_atoms=2)
    >>> set_atom_ff_type_to_atom(molsys, value=['C', 'O'])
    >>> molsys.molecular_mechanics.atom_ff_type.tolist()
    ['C', 'O']

    .. admonition:: User guide

       See :ref:`Tutorial_Set` for public attribute editing.

    .. versionadded:: 1.0.0
    """
    from molsysmt._private.mechanics_parameters import assign_vector
    from molsysmt._private.smonitor import ArgumentError
    from molsysmt.basic._index_validation import validate_element_indices

    caller = __name__ + ".set_atom_ff_type_to_atom"
    indices = validate_element_indices(item, indices, "atom", "indices", caller)
    if indices is None:
        raise ArgumentError("indices", value=indices, caller=caller)
    if not is_all(indices) and not len(indices):
        return
    n_atoms = item.get_n_atoms()
    if n_atoms is None:
        raise StructuralInconsistencyError(
            reason="Mechanical type editing requires a MolSys atom axis."
        )
    assign_vector(
        item.molecular_mechanics, "atom_ff_type", indices, value, parent_size=n_atoms
    )


@arg_digest(form=form)
def set_formal_charge_to_atom(item, indices="all", value=None, skip_digestion=False):
    """
    Setting formal charge to atom on form molsysmt.MolSys.


    Parameters
    ----------
    item : molecular system
        Argument item.
    indices : object, default='all'
        Argument indices.
    value : object, default=None
        Argument value.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Notes
    -----
    Nonempty assignments invalidate all evaluated frames in every named
    interaction analysis. Earlier result/query snapshots remain unchanged.

    .. versionadded:: 1.0.0
    """
    from molsysmt.form import molsysmt_ChemicalStates

    if item.chemical_states is None:
        from molsysmt._private.smonitor import StructuralInconsistencyError

        raise StructuralInconsistencyError(
            reason="Chemical assignment requires an existing ChemicalStates domain.",
            caller="molsysmt.MolSys",
        )
    result = molsysmt_ChemicalStates.set_formal_charge_to_atom(
        item.chemical_states, indices=indices, value=value, skip_digestion=True
    )
    if (is_all(indices) or len(indices)) and item.molecular_mechanics is not None:
        # A successful chemical assignment supersedes the historical mechanical
        # formal-charge column; partial charges remain an independent field.
        item.molecular_mechanics.formal_charge = None
    return result


@arg_digest(form=form)
def set_atom_is_aromatic_to_atom(item, indices="all", value=None, skip_digestion=False):
    """
    Setting atom is aromatic to atom on form molsysmt.MolSys.


    Parameters
    ----------
    item : molecular system
        Argument item.
    indices : object, default='all'
        Argument indices.
    value : object, default=None
        Argument value.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Notes
    -----
    Nonempty assignments invalidate all evaluated frames in every named
    interaction analysis. Earlier result/query snapshots remain unchanged.

    .. versionadded:: 1.0.0
    """
    from molsysmt.form import molsysmt_ChemicalStates

    if item.chemical_states is None:
        from molsysmt._private.smonitor import StructuralInconsistencyError

        raise StructuralInconsistencyError(
            reason="Chemical assignment requires an existing ChemicalStates domain.",
            caller="molsysmt.MolSys",
        )
    return molsysmt_ChemicalStates.set_atom_is_aromatic_to_atom(
        item.chemical_states, indices=indices, value=value, skip_digestion=True
    )


@arg_digest(form=form)
def set_n_unpaired_electrons_to_atom(
    item, indices="all", value=None, skip_digestion=False
):
    """
    Setting n unpaired electrons to atom on form molsysmt.MolSys.


    Parameters
    ----------
    item : molecular system
        Argument item.
    indices : object, default='all'
        Argument indices.
    value : object, default=None
        Argument value.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Notes
    -----
    Nonempty assignments invalidate all evaluated frames in every named
    interaction analysis. Earlier result/query snapshots remain unchanged.

    .. versionadded:: 1.0.0
    """
    from molsysmt.form import molsysmt_ChemicalStates

    if item.chemical_states is None:
        from molsysmt._private.smonitor import StructuralInconsistencyError

        raise StructuralInconsistencyError(
            reason="Chemical assignment requires an existing ChemicalStates domain.",
            caller="molsysmt.MolSys",
        )
    return molsysmt_ChemicalStates.set_n_unpaired_electrons_to_atom(
        item.chemical_states, indices=indices, value=value, skip_digestion=True
    )


@arg_digest(form=form)
def set_n_implicit_hydrogens_to_atom(
    item, indices="all", value=None, skip_digestion=False
):
    """
    Setting n implicit hydrogens to atom on form molsysmt.MolSys.


    Parameters
    ----------
    item : molecular system
        Argument item.
    indices : object, default='all'
        Argument indices.
    value : object, default=None
        Argument value.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Notes
    -----
    Nonempty assignments invalidate all evaluated frames in every named
    interaction analysis. Earlier result/query snapshots remain unchanged.

    .. versionadded:: 1.0.0
    """
    from molsysmt.form import molsysmt_ChemicalStates

    if item.chemical_states is None:
        from molsysmt._private.smonitor import StructuralInconsistencyError

        raise StructuralInconsistencyError(
            reason="Chemical assignment requires an existing ChemicalStates domain.",
            caller="molsysmt.MolSys",
        )
    return molsysmt_ChemicalStates.set_n_implicit_hydrogens_to_atom(
        item.chemical_states, indices=indices, value=value, skip_digestion=True
    )


@arg_digest(form=form)
def set_n_explicit_hydrogens_to_atom(
    item, indices="all", value=None, skip_digestion=False
):
    """
    Setting bracket-declared hydrogen counts to atom on form molsysmt.MolSys.


    Parameters
    ----------
    item : molecular system
        Molecular system supplying the declared chemical state.
    indices : object, default='all'
        Atom indices whose coordinate-free explicit hydrogen counts are requested.
    value : object, default=None
        Nonnegative declared hydrogen counts; these are not bonded hydrogen atoms.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Notes
    -----
    Nonempty assignments invalidate all evaluated frames in every named
    interaction analysis. Earlier result/query snapshots remain unchanged.

    .. versionadded:: 1.0.0
    """
    from molsysmt.form import molsysmt_ChemicalStates

    if item.chemical_states is None:
        from molsysmt._private.smonitor import StructuralInconsistencyError

        raise StructuralInconsistencyError(
            reason="Chemical assignment requires an existing ChemicalStates domain.",
            caller="molsysmt.MolSys",
        )
    return molsysmt_ChemicalStates.set_n_explicit_hydrogens_to_atom(
        item.chemical_states, indices=indices, value=value, skip_digestion=True
    )


@arg_digest(form=form)
def set_allows_implicit_hydrogens_to_atom(
    item, indices="all", value=None, skip_digestion=False
):
    """
    Setting allows implicit hydrogens to atom on form molsysmt.MolSys.


    Parameters
    ----------
    item : molecular system
        Argument item.
    indices : object, default='all'
        Argument indices.
    value : object, default=None
        Argument value.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Notes
    -----
    Nonempty assignments invalidate all evaluated frames in every named
    interaction analysis. Earlier result/query snapshots remain unchanged.

    .. versionadded:: 1.0.0
    """
    from molsysmt.form import molsysmt_ChemicalStates

    if item.chemical_states is None:
        from molsysmt._private.smonitor import StructuralInconsistencyError

        raise StructuralInconsistencyError(
            reason="Chemical assignment requires an existing ChemicalStates domain.",
            caller="molsysmt.MolSys",
        )
    return molsysmt_ChemicalStates.set_allows_implicit_hydrogens_to_atom(
        item.chemical_states, indices=indices, value=value, skip_digestion=True
    )


@arg_digest(form=form)
def set_atom_stereochemistry_to_atom(
    item, indices="all", value=None, skip_digestion=False
):
    """
    Setting atom stereochemistry to atom on form molsysmt.MolSys.


    Parameters
    ----------
    item : molecular system
        Argument item.
    indices : object, default='all'
        Argument indices.
    value : object, default=None
        Argument value.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Notes
    -----
    Nonempty assignments invalidate all evaluated frames in every named
    interaction analysis. Earlier result/query snapshots remain unchanged.

    .. versionadded:: 1.0.0
    """
    from molsysmt.form import molsysmt_ChemicalStates

    if item.chemical_states is None:
        from molsysmt._private.smonitor import StructuralInconsistencyError

        raise StructuralInconsistencyError(
            reason="Chemical assignment requires an existing ChemicalStates domain.",
            caller="molsysmt.MolSys",
        )
    return molsysmt_ChemicalStates.set_atom_stereochemistry_to_atom(
        item.chemical_states, indices=indices, value=value, skip_digestion=True
    )


@arg_digest(form=form)
def set_bond_id_to_bond(item, indices="all", value=None, skip_digestion=False):
    """
    Setting bond id to bond on form molsysmt.MolSys.


    Parameters
    ----------
    item : molecular system
        Argument item.
    indices : object, default='all'
        Argument indices.
    value : object, default=None
        Argument value.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Notes
    -----
    Bond IDs are labels; this assignment preserves named interaction analyses.

    .. versionadded:: 1.0.0
    """
    from molsysmt.form import molsysmt_ChemicalStates

    if item.chemical_states is None:
        from molsysmt._private.smonitor import StructuralInconsistencyError

        raise StructuralInconsistencyError(
            reason="Chemical assignment requires an existing ChemicalStates domain.",
            caller="molsysmt.MolSys",
        )
    return molsysmt_ChemicalStates.set_bond_id_to_bond(
        item.chemical_states, indices=indices, value=value, skip_digestion=True
    )


@arg_digest(form=form)
def set_bond_order_to_bond(item, indices="all", value=None, skip_digestion=False):
    """
    Setting bond order to bond on form molsysmt.MolSys.


    Parameters
    ----------
    item : molecular system
        Argument item.
    indices : object, default='all'
        Argument indices.
    value : object, default=None
        Argument value.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Notes
    -----
    Nonempty scientific bond assignments invalidate all evaluated frames in
    every named analysis. Empty selections preserve analyses; no detector runs.

    .. versionadded:: 1.0.0
    """
    from molsysmt.form import molsysmt_ChemicalStates

    if item.chemical_states is None:
        from molsysmt._private.smonitor import StructuralInconsistencyError

        raise StructuralInconsistencyError(
            reason="Chemical assignment requires an existing ChemicalStates domain.",
            caller="molsysmt.MolSys",
        )
    return molsysmt_ChemicalStates.set_bond_order_to_bond(
        item.chemical_states, indices=indices, value=value, skip_digestion=True
    )


@arg_digest(form=form)
def set_fractional_bond_order_to_bond(
    item, indices="all", value=None, skip_digestion=False
):
    """
    Setting fractional bond order to bond on form molsysmt.MolSys.


    Parameters
    ----------
    item : molecular system
        Argument item.
    indices : object, default='all'
        Argument indices.
    value : object, default=None
        Argument value.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Notes
    -----
    Nonempty scientific bond assignments invalidate all evaluated frames in
    every named analysis. Empty selections preserve analyses; no detector runs.

    .. versionadded:: 1.0.0
    """
    from molsysmt.form import molsysmt_ChemicalStates

    if item.chemical_states is None:
        from molsysmt._private.smonitor import StructuralInconsistencyError

        raise StructuralInconsistencyError(
            reason="Chemical assignment requires an existing ChemicalStates domain.",
            caller="molsysmt.MolSys",
        )
    return molsysmt_ChemicalStates.set_fractional_bond_order_to_bond(
        item.chemical_states, indices=indices, value=value, skip_digestion=True
    )


@arg_digest(form=form)
def set_bond_type_to_bond(item, indices="all", value=None, skip_digestion=False):
    """
    Setting bond type to bond on form molsysmt.MolSys.


    Parameters
    ----------
    item : molecular system
        Argument item.
    indices : object, default='all'
        Argument indices.
    value : object, default=None
        Argument value.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Notes
    -----
    Nonempty scientific bond assignments invalidate all evaluated frames in
    every named analysis. Empty selections preserve analyses; no detector runs.

    .. versionadded:: 1.0.0
    """
    from molsysmt.form import molsysmt_ChemicalStates

    if item.chemical_states is None:
        from molsysmt._private.smonitor import StructuralInconsistencyError

        raise StructuralInconsistencyError(
            reason="Chemical assignment requires an existing ChemicalStates domain.",
            caller="molsysmt.MolSys",
        )
    return molsysmt_ChemicalStates.set_bond_type_to_bond(
        item.chemical_states, indices=indices, value=value, skip_digestion=True
    )


@arg_digest(form=form)
def set_bond_is_aromatic_to_bond(item, indices="all", value=None, skip_digestion=False):
    """
    Setting bond is aromatic to bond on form molsysmt.MolSys.


    Parameters
    ----------
    item : molecular system
        Argument item.
    indices : object, default='all'
        Argument indices.
    value : object, default=None
        Argument value.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Notes
    -----
    Nonempty scientific bond assignments invalidate all evaluated frames in
    every named analysis. Empty selections preserve analyses; no detector runs.

    .. versionadded:: 1.0.0
    """
    from molsysmt.form import molsysmt_ChemicalStates

    if item.chemical_states is None:
        from molsysmt._private.smonitor import StructuralInconsistencyError

        raise StructuralInconsistencyError(
            reason="Chemical assignment requires an existing ChemicalStates domain.",
            caller="molsysmt.MolSys",
        )
    return molsysmt_ChemicalStates.set_bond_is_aromatic_to_bond(
        item.chemical_states, indices=indices, value=value, skip_digestion=True
    )


@arg_digest(form=form)
def set_bond_is_conjugated_to_bond(
    item, indices="all", value=None, skip_digestion=False
):
    """
    Setting bond is conjugated to bond on form molsysmt.MolSys.


    Parameters
    ----------
    item : molecular system
        Argument item.
    indices : object, default='all'
        Argument indices.
    value : object, default=None
        Argument value.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Notes
    -----
    Nonempty scientific bond assignments invalidate all evaluated frames in
    every named analysis. Empty selections preserve analyses; no detector runs.

    .. versionadded:: 1.0.0
    """
    from molsysmt.form import molsysmt_ChemicalStates

    if item.chemical_states is None:
        from molsysmt._private.smonitor import StructuralInconsistencyError

        raise StructuralInconsistencyError(
            reason="Chemical assignment requires an existing ChemicalStates domain.",
            caller="molsysmt.MolSys",
        )
    return molsysmt_ChemicalStates.set_bond_is_conjugated_to_bond(
        item.chemical_states, indices=indices, value=value, skip_digestion=True
    )


@arg_digest(form=form)
def set_bond_stereochemistry_to_bond(
    item, indices="all", value=None, skip_digestion=False
):
    """
    Setting bond stereochemistry to bond on form molsysmt.MolSys.


    Parameters
    ----------
    item : molecular system
        Argument item.
    indices : object, default='all'
        Argument indices.
    value : object, default=None
        Argument value.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Notes
    -----
    Nonempty scientific bond assignments invalidate all evaluated frames in
    every named analysis. Empty selections preserve analyses; no detector runs.

    .. versionadded:: 1.0.0
    """
    from molsysmt.form import molsysmt_ChemicalStates

    if item.chemical_states is None:
        from molsysmt._private.smonitor import StructuralInconsistencyError

        raise StructuralInconsistencyError(
            reason="Chemical assignment requires an existing ChemicalStates domain.",
            caller="molsysmt.MolSys",
        )
    return molsysmt_ChemicalStates.set_bond_stereochemistry_to_bond(
        item.chemical_states, indices=indices, value=value, skip_digestion=True
    )


@arg_digest(form=form)
def set_bond_stereo_atom_indices_to_bond(
    item, indices="all", value=None, skip_digestion=False
):
    """
    Setting bond stereo atom indices to bond on form molsysmt.MolSys.


    Parameters
    ----------
    item : molecular system
        Argument item.
    indices : object, default='all'
        Argument indices.
    value : object, default=None
        Argument value.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Notes
    -----
    Nonempty scientific bond assignments invalidate all evaluated frames in
    every named analysis. Empty selections preserve analyses; no detector runs.

    .. versionadded:: 1.0.0
    """
    from molsysmt.form import molsysmt_ChemicalStates

    if item.chemical_states is None:
        from molsysmt._private.smonitor import StructuralInconsistencyError

        raise StructuralInconsistencyError(
            reason="Chemical assignment requires an existing ChemicalStates domain.",
            caller="molsysmt.MolSys",
        )
    return molsysmt_ChemicalStates.set_bond_stereo_atom_indices_to_bond(
        item.chemical_states, indices=indices, value=value, skip_digestion=True
    )


@arg_digest(form=form)
def set_bond_donor_atom_index_to_bond(
    item, indices="all", value=None, skip_digestion=False
):
    """
    Setting bond donor atom index to bond on form molsysmt.MolSys.


    Parameters
    ----------
    item : molecular system
        Argument item.
    indices : object, default='all'
        Argument indices.
    value : object, default=None
        Argument value.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Notes
    -----
    Nonempty scientific bond assignments invalidate all evaluated frames in
    every named analysis. Empty selections preserve analyses; no detector runs.

    .. versionadded:: 1.0.0
    """
    from molsysmt.form import molsysmt_ChemicalStates

    if item.chemical_states is None:
        from molsysmt._private.smonitor import StructuralInconsistencyError

        raise StructuralInconsistencyError(
            reason="Chemical assignment requires an existing ChemicalStates domain.",
            caller="molsysmt.MolSys",
        )
    return molsysmt_ChemicalStates.set_bond_donor_atom_index_to_bond(
        item.chemical_states, indices=indices, value=value, skip_digestion=True
    )


@arg_digest(form=form)
def set_bond_acceptor_atom_index_to_bond(
    item, indices="all", value=None, skip_digestion=False
):
    """
    Setting bond acceptor atom index to bond on form molsysmt.MolSys.


    Parameters
    ----------
    item : molecular system
        Argument item.
    indices : object, default='all'
        Argument indices.
    value : object, default=None
        Argument value.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Notes
    -----
    Nonempty scientific bond assignments invalidate all evaluated frames in
    every named analysis. Empty selections preserve analyses; no detector runs.

    .. versionadded:: 1.0.0
    """
    from molsysmt.form import molsysmt_ChemicalStates

    if item.chemical_states is None:
        from molsysmt._private.smonitor import StructuralInconsistencyError

        raise StructuralInconsistencyError(
            reason="Chemical assignment requires an existing ChemicalStates domain.",
            caller="molsysmt.MolSys",
        )
    return molsysmt_ChemicalStates.set_bond_acceptor_atom_index_to_bond(
        item.chemical_states, indices=indices, value=value, skip_digestion=True
    )


@arg_digest(form=form)
def set_bond_joins_components_to_bond(
    item, indices="all", value=None, skip_digestion=False
):
    """
    Setting bond joins components to bond on form molsysmt.MolSys.


    Parameters
    ----------
    item : molecular system
        Argument item.
    indices : object, default='all'
        Argument indices.
    value : object, default=None
        Argument value.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Notes
    -----
    Nonempty scientific bond assignments invalidate all evaluated frames in
    every named analysis. Empty selections preserve analyses; no detector runs.

    .. versionadded:: 1.0.0
    """
    from molsysmt.form import molsysmt_ChemicalStates

    if item.chemical_states is None:
        from molsysmt._private.smonitor import StructuralInconsistencyError

        raise StructuralInconsistencyError(
            reason="Chemical assignment requires an existing ChemicalStates domain.",
            caller="molsysmt.MolSys",
        )
    return molsysmt_ChemicalStates.set_bond_joins_components_to_bond(
        item.chemical_states, indices=indices, value=value, skip_digestion=True
    )


@arg_digest(form=form)
def set_bond_evidence_to_bond(item, indices="all", value=None, skip_digestion=False):
    """
    Setting bond evidence to bond on form molsysmt.MolSys.


    Parameters
    ----------
    item : molecular system
        Argument item.
    indices : object, default='all'
        Argument indices.
    value : object, default=None
        Argument value.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Notes
    -----
    Nonempty scientific bond assignments invalidate all evaluated frames in
    every named analysis. Empty selections preserve analyses; no detector runs.

    .. versionadded:: 1.0.0
    """
    from molsysmt.form import molsysmt_ChemicalStates

    if item.chemical_states is None:
        from molsysmt._private.smonitor import StructuralInconsistencyError

        raise StructuralInconsistencyError(
            reason="Chemical assignment requires an existing ChemicalStates domain.",
            caller="molsysmt.MolSys",
        )
    return molsysmt_ChemicalStates.set_bond_evidence_to_bond(
        item.chemical_states, indices=indices, value=value, skip_digestion=True
    )


@arg_digest(form=form)
def set_atom_index_to_atom(item, indices="all", value=None, skip_digestion=False):
    """
    Checking the selected atom positions on molsysmt.MolSys.


    Parameters
    ----------
    item : molecular system
        Native MolSys containing the selected atom rows.
    indices : object, default='all'
        Selected atom positions in assignment order.
    value : object, default=None
        Only the current positions in selection order are accepted.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    .. versionadded:: 1.0.0
    """
    from ..molsysmt_Topology.set import set_atom_index_to_atom as aux_set

    return aux_set(item.topology, indices=indices, value=value, skip_digestion=True)


@arg_digest(form=form)
def set_atom_name_to_atom(item, indices="all", value=None, skip_digestion=False):
    """
    Setting atom name to atom on form molsysmt.MolSys.


    Parameters
    ----------
    item : molecular system
        Argument item.
    indices : object, default='all'
        Argument indices.
    value : object, default=None
        Argument value.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    .. versionadded:: 1.0.0
    """
    from ..molsysmt_Topology.set import set_atom_name_to_atom as aux_set

    return aux_set(item.topology, indices=indices, value=value, skip_digestion=True)


@arg_digest(form=form)
def set_atom_id_to_atom(item, indices="all", value=None, skip_digestion=False):
    """
    Setting atom id to atom on form molsysmt.MolSys.


    Parameters
    ----------
    item : molecular system
        Argument item.
    indices : object, default='all'
        Argument indices.
    value : object, default=None
        Argument value.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    .. versionadded:: 1.0.0
    """
    from ..molsysmt_Topology.set import set_atom_id_to_atom as aux_set

    return aux_set(item.topology, indices=indices, value=value, skip_digestion=True)


@arg_digest(form=form)
def set_atom_type_to_atom(item, indices="all", value=None, skip_digestion=False):
    """
    Setting atom type to atom on form molsysmt.MolSys.


    Parameters
    ----------
    item : molecular system
        Argument item.
    indices : object, default='all'
        Argument indices.
    value : object, default=None
        Argument value.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    .. versionadded:: 1.0.0
    """
    from ..molsysmt_Topology.set import set_atom_type_to_atom as aux_set

    return aux_set(item.topology, indices=indices, value=value, skip_digestion=True)


@arg_digest(form=form)
def set_isotope_to_atom(item, indices="all", value=None, skip_digestion=False):
    """
    Setting isotope to atom on form molsysmt.MolSys.


    Parameters
    ----------
    item : molecular system
        Argument item.
    indices : object, default='all'
        Argument indices.
    value : object, default=None
        Argument value.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    .. versionadded:: 1.0.0
    """
    from ..molsysmt_Topology.set import set_isotope_to_atom as aux_set

    return aux_set(item.topology, indices=indices, value=value, skip_digestion=True)


@arg_digest(form=form)
def set_group_index_to_atom(item, indices="all", value=None, skip_digestion=False):
    """
    Setting group index to atom on form molsysmt.MolSys.


    Parameters
    ----------
    item : molecular system
        Argument item.
    indices : object, default='all'
        Argument indices.
    value : object, default=None
        Argument value.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    .. versionadded:: 1.0.0
    """
    from ..molsysmt_Topology.set import set_group_index_to_atom as aux_set

    return aux_set(item.topology, indices=indices, value=value, skip_digestion=True)


@arg_digest(form=form)
def set_group_name_to_atom(item, indices="all", value=None, skip_digestion=False):
    """
    Setting group name to atom on form molsysmt.MolSys.


    Parameters
    ----------
    item : molecular system
        Argument item.
    indices : object, default='all'
        Argument indices.
    value : object, default=None
        Argument value.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    .. versionadded:: 1.0.0
    """
    from ..molsysmt_Topology.set import set_group_name_to_atom as aux_set

    return aux_set(item.topology, indices=indices, value=value, skip_digestion=True)


@arg_digest(form=form)
def set_group_id_to_atom(item, indices="all", value=None, skip_digestion=False):
    """
    Setting group id to atom on form molsysmt.MolSys.


    Parameters
    ----------
    item : molecular system
        Argument item.
    indices : object, default='all'
        Argument indices.
    value : object, default=None
        Argument value.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    .. versionadded:: 1.0.0
    """
    from ..molsysmt_Topology.set import set_group_id_to_atom as aux_set

    return aux_set(item.topology, indices=indices, value=value, skip_digestion=True)


@arg_digest(form=form)
def set_group_type_to_atom(item, indices="all", value=None, skip_digestion=False):
    """
    Setting group type to atom on form molsysmt.MolSys.


    Parameters
    ----------
    item : molecular system
        Argument item.
    indices : object, default='all'
        Argument indices.
    value : object, default=None
        Argument value.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    .. versionadded:: 1.0.0
    """
    from ..molsysmt_Topology.set import set_group_type_to_atom as aux_set

    return aux_set(item.topology, indices=indices, value=value, skip_digestion=True)


@arg_digest(form=form)
def set_component_index_to_atom(item, indices="all", value=None, skip_digestion=False):
    """
    Setting component index to atom on form molsysmt.MolSys.


    Parameters
    ----------
    item : molecular system
        Argument item.
    indices : object, default='all'
        Argument indices.
    value : object, default=None
        Argument value.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    .. versionadded:: 1.0.0
    """
    from molsysmt.form import molsysmt_ChemicalStates

    if item.chemical_states is None:
        from molsysmt._private.smonitor import StructuralInconsistencyError

        raise StructuralInconsistencyError(
            reason="Chemical assignment requires an existing ChemicalStates domain.",
            caller="molsysmt.MolSys",
        )
    return molsysmt_ChemicalStates.set_component_index_to_atom(
        item.chemical_states, indices=indices, value=value, skip_digestion=True
    )


@arg_digest(form=form)
def set_component_name_to_atom(item, indices="all", value=None, skip_digestion=False):
    """
    Setting component name to atom on form molsysmt.MolSys.


    Parameters
    ----------
    item : molecular system
        Argument item.
    indices : object, default='all'
        Argument indices.
    value : object, default=None
        Argument value.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    .. versionadded:: 1.0.0
    """
    from molsysmt.form import molsysmt_ChemicalStates

    if item.chemical_states is None:
        from molsysmt._private.smonitor import StructuralInconsistencyError

        raise StructuralInconsistencyError(
            reason="Chemical assignment requires an existing ChemicalStates domain.",
            caller="molsysmt.MolSys",
        )
    return molsysmt_ChemicalStates.set_component_name_to_atom(
        item.chemical_states, indices=indices, value=value, skip_digestion=True
    )


@arg_digest(form=form)
def set_component_id_to_atom(item, indices="all", value=None, skip_digestion=False):
    """Assigning component IDs through selected atoms of a native system.

    Parameters
    ----------
    item : molsysmt.MolSys
        System with an unambiguous selected/reference chemical state.
    indices : 'all', int or array-like of int, default='all'
        Unique atom positions whose known components receive the labels.
    value : scalar or array-like, default=None
        String/integer labels or None. Scalars and one-item vectors broadcast;
        other vectors follow selected atoms. Atoms sharing a component must
        receive the same label. Numeric IDs are stored as strings; lexical
        spelling is retained. Boolean and physical-quantity labels reject.
    skip_digestion : bool, default=False
        Skip digestion only for already validated arguments.

    Returns
    -------
    None
        Component IDs are assigned in the system's ChemicalStates owner.

    Raises
    ------
    ArgumentError
        If labels or atom positions are invalid.
    StructuralInconsistencyError
        If chemistry or component membership is unavailable or labels conflict.

    Notes
    -----
    Unknown membership or conflicting labels reject before publication. Empty
    selections are validated no-ops. Labels do not change bonds, membership,
    coordinates, other chemical states or attached interaction observations.
    Each attribute in a basic.set call is a separate staged edit.

    See Also
    --------
    molsysmt.form.molsysmt_ChemicalStates.set.set_component_id_to_atom
        Canonical chemical-owner assignment and projection contract.

    .. versionadded:: 1.0.0
    """
    from molsysmt.form import molsysmt_ChemicalStates

    if item.chemical_states is None:
        from molsysmt._private.smonitor import StructuralInconsistencyError

        raise StructuralInconsistencyError(
            reason="Chemical assignment requires an existing ChemicalStates domain.",
            caller="molsysmt.MolSys",
        )
    return molsysmt_ChemicalStates.set_component_id_to_atom(
        item.chemical_states, indices=indices, value=value, skip_digestion=True
    )


@arg_digest(form=form)
def set_component_type_to_atom(item, indices="all", value=None, skip_digestion=False):
    """
    Setting component type to atom on form molsysmt.MolSys.


    Parameters
    ----------
    item : molecular system
        Argument item.
    indices : object, default='all'
        Argument indices.
    value : object, default=None
        Argument value.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    .. versionadded:: 1.0.0
    """
    from molsysmt.form import molsysmt_ChemicalStates

    if item.chemical_states is None:
        from molsysmt._private.smonitor import StructuralInconsistencyError

        raise StructuralInconsistencyError(
            reason="Chemical assignment requires an existing ChemicalStates domain.",
            caller="molsysmt.MolSys",
        )
    return molsysmt_ChemicalStates.set_component_type_to_atom(
        item.chemical_states, indices=indices, value=value, skip_digestion=True
    )


@arg_digest(form=form)
def set_molecule_index_to_atom(item, indices="all", value=None, skip_digestion=False):
    """
    Setting molecule index to atom on form molsysmt.MolSys.


    Parameters
    ----------
    item : molecular system
        Argument item.
    indices : object, default='all'
        Argument indices.
    value : object, default=None
        Argument value.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    .. versionadded:: 1.0.0
    """
    from ..molsysmt_Topology.set import set_molecule_index_to_atom as aux_set

    return aux_set(item.topology, indices=indices, value=value, skip_digestion=True)


@arg_digest(form=form)
def set_molecule_name_to_atom(item, indices="all", value=None, skip_digestion=False):
    """
    Setting molecule name to atom on form molsysmt.MolSys.


    Parameters
    ----------
    item : molecular system
        Argument item.
    indices : object, default='all'
        Argument indices.
    value : object, default=None
        Argument value.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    .. versionadded:: 1.0.0
    """
    from ..molsysmt_Topology.set import set_molecule_name_to_atom as aux_set

    return aux_set(item.topology, indices=indices, value=value, skip_digestion=True)


@arg_digest(form=form)
def set_molecule_id_to_atom(item, indices="all", value=None, skip_digestion=False):
    """
    Setting molecule id to atom on form molsysmt.MolSys.


    Parameters
    ----------
    item : molecular system
        Argument item.
    indices : object, default='all'
        Argument indices.
    value : object, default=None
        Argument value.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    .. versionadded:: 1.0.0
    """
    from ..molsysmt_Topology.set import set_molecule_id_to_atom as aux_set

    return aux_set(item.topology, indices=indices, value=value, skip_digestion=True)


@arg_digest(form=form)
def set_molecule_type_to_atom(item, indices="all", value=None, skip_digestion=False):
    """
    Setting molecule type to atom on form molsysmt.MolSys.


    Parameters
    ----------
    item : molecular system
        Argument item.
    indices : object, default='all'
        Argument indices.
    value : object, default=None
        Argument value.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    .. versionadded:: 1.0.0
    """
    from ..molsysmt_Topology.set import set_molecule_type_to_atom as aux_set

    return aux_set(item.topology, indices=indices, value=value, skip_digestion=True)


@arg_digest(form=form)
def set_chain_index_to_atom(item, indices="all", value=None, skip_digestion=False):
    """
    Setting chain index to atom on form molsysmt.MolSys.


    Parameters
    ----------
    item : molecular system
        Argument item.
    indices : object, default='all'
        Argument indices.
    value : object, default=None
        Argument value.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    .. versionadded:: 1.0.0
    """
    from ..molsysmt_Topology.set import set_chain_index_to_atom as aux_set

    return aux_set(item.topology, indices=indices, value=value, skip_digestion=True)


@arg_digest(form=form)
def set_chain_name_to_atom(item, indices="all", value=None, skip_digestion=False):
    """
    Setting chain name to atom on form molsysmt.MolSys.


    Parameters
    ----------
    item : molecular system
        Argument item.
    indices : object, default='all'
        Argument indices.
    value : object, default=None
        Argument value.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    .. versionadded:: 1.0.0
    """
    from ..molsysmt_Topology.set import set_chain_name_to_atom as aux_set

    return aux_set(item.topology, indices=indices, value=value, skip_digestion=True)


@arg_digest(form=form)
def set_chain_id_to_atom(item, indices="all", value=None, skip_digestion=False):
    """
    Setting chain id to atom on form molsysmt.MolSys.


    Parameters
    ----------
    item : molecular system
        Argument item.
    indices : object, default='all'
        Argument indices.
    value : object, default=None
        Argument value.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    .. versionadded:: 1.0.0
    """
    from ..molsysmt_Topology.set import set_chain_id_to_atom as aux_set

    return aux_set(item.topology, indices=indices, value=value, skip_digestion=True)


@arg_digest(form=form)
def set_chain_type_to_atom(item, indices="all", value=None, skip_digestion=False):
    """
    Setting chain type to atom on form molsysmt.MolSys.


    Parameters
    ----------
    item : molecular system
        Argument item.
    indices : object, default='all'
        Argument indices.
    value : object, default=None
        Argument value.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    .. versionadded:: 1.0.0
    """
    from ..molsysmt_Topology.set import set_chain_type_to_atom as aux_set

    return aux_set(item.topology, indices=indices, value=value, skip_digestion=True)


@arg_digest(form=form)
def set_entity_index_to_atom(item, indices="all", value=None, skip_digestion=False):
    """
    Setting entity index to atom on form molsysmt.MolSys.


    Parameters
    ----------
    item : molecular system
        Argument item.
    indices : object, default='all'
        Argument indices.
    value : object, default=None
        Argument value.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    .. versionadded:: 1.0.0
    """
    from ..molsysmt_Topology.set import set_entity_index_to_atom as aux_set

    return aux_set(item.topology, indices=indices, value=value, skip_digestion=True)


@arg_digest(form=form)
def set_entity_name_to_atom(item, indices="all", value=None, skip_digestion=False):
    """
    Setting entity name to atom on form molsysmt.MolSys.


    Parameters
    ----------
    item : molecular system
        Argument item.
    indices : object, default='all'
        Argument indices.
    value : object, default=None
        Argument value.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    .. versionadded:: 1.0.0
    """
    from ..molsysmt_Topology.set import set_entity_name_to_atom as aux_set

    return aux_set(item.topology, indices=indices, value=value, skip_digestion=True)


@arg_digest(form=form)
def set_entity_id_to_atom(item, indices="all", value=None, skip_digestion=False):
    """
    Setting entity id to atom on form molsysmt.MolSys.


    Parameters
    ----------
    item : molecular system
        Argument item.
    indices : object, default='all'
        Argument indices.
    value : object, default=None
        Argument value.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    .. versionadded:: 1.0.0
    """
    from ..molsysmt_Topology.set import set_entity_id_to_atom as aux_set

    return aux_set(item.topology, indices=indices, value=value, skip_digestion=True)


@arg_digest(form=form)
def set_entity_type_to_atom(item, indices="all", value=None, skip_digestion=False):
    """
    Setting entity type to atom on form molsysmt.MolSys.


    Parameters
    ----------
    item : molecular system
        Argument item.
    indices : object, default='all'
        Argument indices.
    value : object, default=None
        Argument value.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    .. versionadded:: 1.0.0
    """
    from ..molsysmt_Topology.set import set_entity_type_to_atom as aux_set

    return aux_set(item.topology, indices=indices, value=value, skip_digestion=True)


@arg_digest(form=form)
def set_coordinates_to_atom(
    item, indices="all", structure_indices="all", value=None, skip_digestion=False
):
    """
    Setting coordinates to atom on form molsysmt.MolSys.


    Parameters
    ----------
    item : molecular system
        Argument item.
    indices : object, default='all'
        Argument indices.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Structure indices (0-based) to include or process.
    value : object, default=None
        Argument value.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Notes
    -----
    Coordinate edits preserve an existing atom domain. A first series can
    define a previously undeclared atom axis; None clears the full series.
    Native publication validates geometry before invalidation. Selected
    structures become unevaluated in named analyses; old result views survive.
    Empty atom/structure selections leave attached results intact.

    .. versionadded:: 1.0.0
    """
    from molsysmt.form.molsysmt_Structures.set import set_coordinates_to_atom as aux_set

    if value is not None and is_all(indices):
        n_atoms = item._get_n_atoms()
        if n_atoms is not None and n_atoms != value.shape[1]:
            raise StructuralInconsistencyError(
                "Coordinates mismatch with number of atoms",
                caller="molsysmt.form.molsysmt_MolSys.set",
            )

    if (
        value is not None
        and item.interactions
        and is_all(indices)
        and is_all(structure_indices)
        and value.shape[0] != item.structures.n_structures
    ):
        raise StructuralInconsistencyError(
            "Geometry setters cannot resize a structure axis with attached interactions; use extraction or append_structures.",
            caller="molsysmt.form.molsysmt_MolSys.set",
        )
    with item._invalidating_interaction_frames(structure_indices, atom_indices=indices):
        return aux_set(
            item.structures,
            indices=indices,
            structure_indices=structure_indices,
            value=value,
            skip_digestion=True,
        )


@arg_digest(form=form)
def set_velocities_to_atom(
    item, indices="all", structure_indices="all", value=None, skip_digestion=False
):
    """
    Setting velocities to atom on form molsysmt.MolSys.


    Parameters
    ----------
    item : molecular system
        Argument item.
    indices : object, default='all'
        Argument indices.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Structure indices (0-based) to include or process.
    value : object, default=None
        Argument value.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    .. versionadded:: 1.0.0
    """
    from molsysmt.form.molsysmt_Structures.set import set_velocities_to_atom as aux_set
    from molsysmt.form.molsysmt_Topology.get_topological_attributes import (
        get_n_atoms_from_system as get_n_atoms_from_system,
    )

    if is_all(indices):
        n_atoms = item._get_n_atoms()
        if n_atoms != value.shape[1]:
            raise StructuralInconsistencyError(
                "Coordinates mismatch with number of atoms",
                caller="molsysmt.form.molsysmt_MolSys.set",
            )

    return aux_set(
        item.structures,
        indices=indices,
        structure_indices=structure_indices,
        value=value,
        skip_digestion=True,
    )


@arg_digest(form=form)
def set_b_factor_to_atom(
    item, indices="all", structure_indices="all", value=None, skip_digestion=False
):
    """
    Setting b factor to atom on form molsysmt.MolSys.


    Parameters
    ----------
    item : molecular system
        Argument item.
    indices : object, default='all'
        Argument indices.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Structure indices (0-based) to include or process.
    value : object, default=None
        Argument value.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    .. versionadded:: 1.0.0
    """
    from molsysmt.form.molsysmt_Structures.set import set_b_factor_to_atom as aux_set

    return aux_set(
        item.structures,
        indices=indices,
        structure_indices=structure_indices,
        value=value,
        skip_digestion=True,
    )


@arg_digest(form=form)
def set_occupancy_to_atom(
    item, indices="all", structure_indices="all", value=None, skip_digestion=False
):
    """
    Setting occupancy to atom on form molsysmt.MolSys.


    Parameters
    ----------
    item : molecular system
        Argument item.
    indices : object, default='all'
        Argument indices.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Structure indices (0-based) to include or process.
    value : object, default=None
        Argument value.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    .. versionadded:: 1.0.0
    """
    from molsysmt.form.molsysmt_Structures.set import set_occupancy_to_atom as aux_set

    return aux_set(
        item.structures,
        indices=indices,
        structure_indices=structure_indices,
        value=value,
        skip_digestion=True,
    )


## Group


@arg_digest(form=form)
def set_group_index_to_group(item, indices="all", value=None, skip_digestion=False):
    """
    Checking the selected group positions on molsysmt.MolSys.


    Parameters
    ----------
    item : molecular system
        Native MolSys containing the selected group rows.
    indices : object, default='all'
        Selected group positions in assignment order.
    value : object, default=None
        Only the current positions in selection order are accepted.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    .. versionadded:: 1.0.0
    """
    from ..molsysmt_Topology.set import set_group_index_to_group as aux_set

    return aux_set(item.topology, indices=indices, value=value, skip_digestion=True)


@arg_digest(form=form)
def set_group_name_to_group(item, indices="all", value=None, skip_digestion=False):
    """
    Setting group name to group on form molsysmt.MolSys.


    Parameters
    ----------
    item : molecular system
        Argument item.
    indices : object, default='all'
        Argument indices.
    value : object, default=None
        Argument value.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    .. versionadded:: 1.0.0
    """
    from ..molsysmt_Topology.set import set_group_name_to_group as aux_set

    return aux_set(item.topology, indices=indices, value=value, skip_digestion=True)


@arg_digest(form=form)
def set_group_id_to_group(item, indices="all", value=None, skip_digestion=False):
    """
    Setting group id to group on form molsysmt.MolSys.


    Parameters
    ----------
    item : molecular system
        Argument item.
    indices : object, default='all'
        Argument indices.
    value : object, default=None
        Argument value.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    .. versionadded:: 1.0.0
    """
    from ..molsysmt_Topology.set import set_group_id_to_group as aux_set

    return aux_set(item.topology, indices=indices, value=value, skip_digestion=True)


@arg_digest(form=form)
def set_group_type_to_group(item, indices="all", value=None, skip_digestion=False):
    """
    Setting group type to group on form molsysmt.MolSys.


    Parameters
    ----------
    item : molecular system
        Argument item.
    indices : object, default='all'
        Argument indices.
    value : object, default=None
        Argument value.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    .. versionadded:: 1.0.0
    """
    from ..molsysmt_Topology.set import set_group_type_to_group as aux_set

    return aux_set(item.topology, indices=indices, value=value, skip_digestion=True)


@arg_digest(form=form)
def set_component_index_to_group(item, indices="all", value=None, skip_digestion=False):
    """
    Assigning component membership to the atoms of selected groups.


    Parameters
    ----------
    item : molecular system
        Native MolSys containing the selected group rows.
    indices : object, default='all'
        Selected group positions in assignment order.
    value : object, default=None
        One component index per distinct group or a single shared value.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    .. versionadded:: 1.0.0
    """
    from ..molsysmt_Topology.set import _group_atom_assignment

    atoms, values = _group_atom_assignment(item.topology, indices, value)
    if atoms:
        set_component_index_to_atom(
            item, indices=atoms, value=values, skip_digestion=True
        )


@arg_digest(form=form)
def set_component_name_to_group(item, indices="all", value=None, skip_digestion=False):
    """
    Setting component name to group on form molsysmt.MolSys.


    Parameters
    ----------
    item : molecular system
        Argument item.
    indices : object, default='all'
        Argument indices.
    value : object, default=None
        Argument value.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    .. versionadded:: 1.0.0
    """
    if is_all(indices):
        bridge = _get_component_index_for_group(item)
        _set_by_bridge(
            item.chemical_states._resolve_chemical_state().components,
            "component_name",
            bridge,
            value,
        )
    else:
        component_indices = item.chemical_states._get_component_indices()
        for i, gi in enumerate(list(indices)):
            ci = component_indices.loc[item.topology.atoms["group_index"] == gi].iloc[0]
            item.chemical_states._resolve_chemical_state().components.at[
                int(ci), "component_name"
            ] = value[i]

    pass


@arg_digest(form=form)
def set_component_id_to_group(item, indices="all", value=None, skip_digestion=False):
    """
    Setting component id to group on form molsysmt.MolSys.


    Parameters
    ----------
    item : molecular system
        Argument item.
    indices : object, default='all'
        Argument indices.
    value : object, default=None
        Argument value.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    .. versionadded:: 1.0.0
    """
    if is_all(indices):
        bridge = _get_component_index_for_group(item)
        _set_by_bridge(
            item.chemical_states._resolve_chemical_state().components,
            "component_id",
            bridge,
            value,
        )
    else:
        component_indices = item.chemical_states._get_component_indices()
        for i, gi in enumerate(list(indices)):
            ci = component_indices.loc[item.topology.atoms["group_index"] == gi].iloc[0]
            item.chemical_states._resolve_chemical_state().components.at[
                int(ci), "component_id"
            ] = value[i]

    pass


@arg_digest(form=form)
def set_component_type_to_group(item, indices="all", value=None, skip_digestion=False):
    """
    Setting component type to group on form molsysmt.MolSys.


    Parameters
    ----------
    item : molecular system
        Argument item.
    indices : object, default='all'
        Argument indices.
    value : object, default=None
        Argument value.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    .. versionadded:: 1.0.0
    """
    if is_all(indices):
        bridge = _get_component_index_for_group(item)
        _set_by_bridge(
            item.chemical_states._resolve_chemical_state().components,
            "component_type",
            bridge,
            value,
        )
    else:
        component_indices = item.chemical_states._get_component_indices()
        for i, gi in enumerate(list(indices)):
            ci = component_indices.loc[item.topology.atoms["group_index"] == gi].iloc[0]
            item.chemical_states._resolve_chemical_state().components.at[
                int(ci), "component_type"
            ] = value[i]

    pass


@arg_digest(form=form)
def set_molecule_index_to_group(item, indices="all", value=None, skip_digestion=False):
    """
    Setting molecule index to group on form molsysmt.MolSys.


    Parameters
    ----------
    item : molecular system
        Argument item.
    indices : object, default='all'
        Argument indices.
    value : object, default=None
        Argument value.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    .. versionadded:: 1.0.0
    """
    from ..molsysmt_Topology.set import set_molecule_index_to_group as aux_set

    return aux_set(item.topology, indices=indices, value=value, skip_digestion=True)


@arg_digest(form=form)
def set_molecule_name_to_group(item, indices="all", value=None, skip_digestion=False):
    """
    Setting molecule name to group on form molsysmt.MolSys.


    Parameters
    ----------
    item : molecular system
        Argument item.
    indices : object, default='all'
        Argument indices.
    value : object, default=None
        Argument value.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    .. versionadded:: 1.0.0
    """
    from ..molsysmt_Topology.set import set_molecule_name_to_group as aux_set

    return aux_set(item.topology, indices=indices, value=value, skip_digestion=True)


@arg_digest(form=form)
def set_molecule_id_to_group(item, indices="all", value=None, skip_digestion=False):
    """
    Setting molecule id to group on form molsysmt.MolSys.


    Parameters
    ----------
    item : molecular system
        Argument item.
    indices : object, default='all'
        Argument indices.
    value : object, default=None
        Argument value.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    .. versionadded:: 1.0.0
    """
    from ..molsysmt_Topology.set import set_molecule_id_to_group as aux_set

    return aux_set(item.topology, indices=indices, value=value, skip_digestion=True)


@arg_digest(form=form)
def set_molecule_type_to_group(item, indices="all", value=None, skip_digestion=False):
    """
    Setting molecule type to group on form molsysmt.MolSys.


    Parameters
    ----------
    item : molecular system
        Argument item.
    indices : object, default='all'
        Argument indices.
    value : object, default=None
        Argument value.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    .. versionadded:: 1.0.0
    """
    from ..molsysmt_Topology.set import set_molecule_type_to_group as aux_set

    return aux_set(item.topology, indices=indices, value=value, skip_digestion=True)


@arg_digest(form=form)
def set_chain_index_to_group(item, indices="all", value=None, skip_digestion=False):
    """
    Assigning chain membership to the atoms of selected groups.


    Parameters
    ----------
    item : molecular system
        Native MolSys containing the selected group rows.
    indices : object, default='all'
        Selected group positions in assignment order.
    value : object, default=None
        One chain index per distinct group or a single shared value.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    .. versionadded:: 1.0.0
    """
    from ..molsysmt_Topology.set import set_chain_index_to_group as aux_set

    return aux_set(item.topology, indices=indices, value=value, skip_digestion=True)


@arg_digest(form=form)
def set_chain_name_to_group(item, indices="all", value=None, skip_digestion=False):
    """
    Setting chain name to group on form molsysmt.MolSys.


    Parameters
    ----------
    item : molecular system
        Argument item.
    indices : object, default='all'
        Argument indices.
    value : object, default=None
        Argument value.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    .. versionadded:: 1.0.0
    """
    from ..molsysmt_Topology.set import set_chain_name_to_group as aux_set

    return aux_set(item.topology, indices=indices, value=value, skip_digestion=True)


@arg_digest(form=form)
def set_chain_id_to_group(item, indices="all", value=None, skip_digestion=False):
    """
    Setting chain id to group on form molsysmt.MolSys.


    Parameters
    ----------
    item : molecular system
        Argument item.
    indices : object, default='all'
        Argument indices.
    value : object, default=None
        Argument value.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    .. versionadded:: 1.0.0
    """
    from ..molsysmt_Topology.set import set_chain_id_to_group as aux_set

    return aux_set(item.topology, indices=indices, value=value, skip_digestion=True)


@arg_digest(form=form)
def set_chain_type_to_group(item, indices="all", value=None, skip_digestion=False):
    """
    Setting chain type to group on form molsysmt.MolSys.


    Parameters
    ----------
    item : molecular system
        Argument item.
    indices : object, default='all'
        Argument indices.
    value : object, default=None
        Argument value.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    .. versionadded:: 1.0.0
    """
    from ..molsysmt_Topology.set import set_chain_type_to_group as aux_set

    return aux_set(item.topology, indices=indices, value=value, skip_digestion=True)


@arg_digest(form=form)
def set_entity_index_to_group(item, indices="all", value=None, skip_digestion=False):
    """
    Setting entity index to group on form molsysmt.MolSys.


    Parameters
    ----------
    item : molecular system
        Argument item.
    indices : object, default='all'
        Argument indices.
    value : object, default=None
        Argument value.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    .. versionadded:: 1.0.0
    """
    from ..molsysmt_Topology.set import set_entity_index_to_group as aux_set

    return aux_set(item.topology, indices=indices, value=value, skip_digestion=True)


@arg_digest(form=form)
def set_entity_name_to_group(item, indices="all", value=None, skip_digestion=False):
    """
    Setting entity name to group on form molsysmt.MolSys.


    Parameters
    ----------
    item : molecular system
        Argument item.
    indices : object, default='all'
        Argument indices.
    value : object, default=None
        Argument value.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    .. versionadded:: 1.0.0
    """
    from ..molsysmt_Topology.set import set_entity_name_to_group as aux_set

    return aux_set(item.topology, indices=indices, value=value, skip_digestion=True)


@arg_digest(form=form)
def set_entity_id_to_group(item, indices="all", value=None, skip_digestion=False):
    """
    Setting entity id to group on form molsysmt.MolSys.


    Parameters
    ----------
    item : molecular system
        Argument item.
    indices : object, default='all'
        Argument indices.
    value : object, default=None
        Argument value.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    .. versionadded:: 1.0.0
    """
    from ..molsysmt_Topology.set import set_entity_id_to_group as aux_set

    return aux_set(item.topology, indices=indices, value=value, skip_digestion=True)


@arg_digest(form=form)
def set_entity_type_to_group(item, indices="all", value=None, skip_digestion=False):
    """
    Setting entity type to group on form molsysmt.MolSys.


    Parameters
    ----------
    item : molecular system
        Argument item.
    indices : object, default='all'
        Argument indices.
    value : object, default=None
        Argument value.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    .. versionadded:: 1.0.0
    """
    from ..molsysmt_Topology.set import set_entity_type_to_group as aux_set

    return aux_set(item.topology, indices=indices, value=value, skip_digestion=True)


## Component


@arg_digest(form=form)
def set_component_index_to_component(
    item, indices="all", value=None, skip_digestion=False
):
    """
    Checking the selected component positions on molsysmt.MolSys.


    Parameters
    ----------
    item : molecular system
        Native MolSys containing the selected component rows.
    indices : object, default='all'
        Selected component positions in assignment order.
    value : object, default=None
        Only the current positions in selection order are accepted.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    .. versionadded:: 1.0.0
    """
    from ..molsysmt_Topology.set import _check_positions
    from .get_topological_attributes import get_n_components_from_system

    count = get_n_components_from_system(item, skip_digestion=True)
    _check_positions("component", count or 0, indices, value)


@arg_digest(form=form)
def set_component_name_to_component(
    item, indices="all", value=None, skip_digestion=False
):
    """
    Setting component name to component on form molsysmt.MolSys.


    Parameters
    ----------
    item : molecular system
        Argument item.
    indices : object, default='all'
        Argument indices.
    value : object, default=None
        Argument value.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    .. versionadded:: 1.0.0
    """
    from molsysmt.form import molsysmt_ChemicalStates

    if item.chemical_states is None:
        from molsysmt._private.smonitor import StructuralInconsistencyError

        raise StructuralInconsistencyError(
            reason="Chemical assignment requires an existing ChemicalStates domain.",
            caller="molsysmt.MolSys",
        )
    return molsysmt_ChemicalStates.set_component_name_to_component(
        item.chemical_states, indices=indices, value=value, skip_digestion=True
    )


@arg_digest(form=form)
def set_component_id_to_component(
    item, indices="all", value=None, skip_digestion=False
):
    """Assigning string component IDs in a native system's chemical owner.

    Parameters
    ----------
    item : molsysmt.MolSys
        System with an unambiguous selected/reference chemical state and stored
        component inventory.
    indices : 'all', int or array-like of int, default='all'
        Unique component positions in the selected state.
    value : scalar or array-like, default=None
        String/integer labels or None. Scalars and one-item vectors broadcast;
        other vectors follow selected positions. Numeric IDs are stored as
        strings; lexical spelling is retained. Boolean and physical-quantity
        labels reject. None clears the selected labels.
    skip_digestion : bool, default=False
        Skip digestion only for already validated arguments.

    Returns
    -------
    None
        Component IDs are assigned in the system's ChemicalStates owner.

    Raises
    ------
    ArgumentError
        If labels or component positions are invalid.
    StructuralInconsistencyError
        If the selected chemical state or component inventory is unavailable.

    Notes
    -----
    Assignment is staged before publication; failure leaves the source unchanged.
    Empty selections are validated no-ops. Label changes preserve bonds,
    membership, coordinates, other states and attached interaction observations.
    Each attribute in a basic.set call is a separate edit.

    See Also
    --------
    molsysmt.form.molsysmt_ChemicalStates.set.set_component_id_to_component
        Canonical chemical-owner component label contract.

    Examples
    --------
    >>> import molsysmt as msm
    >>> from molsysmt.native import MolSys
    >>> molsys = MolSys(n_atoms=1, n_components=1)
    >>> msm.set(molsys, element='atom', component_index=[0])
    >>> msm.set(molsys, element='component', component_id='001')
    >>> msm.get(molsys, element='component', component_id=True)
    ['001']

    .. versionadded:: 1.0.0
    """
    from molsysmt.form import molsysmt_ChemicalStates

    if item.chemical_states is None:
        from molsysmt._private.smonitor import StructuralInconsistencyError

        raise StructuralInconsistencyError(
            reason="Chemical assignment requires an existing ChemicalStates domain.",
            caller="molsysmt.MolSys",
        )
    return molsysmt_ChemicalStates.set_component_id_to_component(
        item.chemical_states, indices=indices, value=value, skip_digestion=True
    )


@arg_digest(form=form)
def set_component_type_to_component(
    item, indices="all", value=None, skip_digestion=False
):
    """
    Setting component type to component on form molsysmt.MolSys.


    Parameters
    ----------
    item : molecular system
        Argument item.
    indices : object, default='all'
        Argument indices.
    value : object, default=None
        Argument value.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    .. versionadded:: 1.0.0
    """
    from molsysmt.form import molsysmt_ChemicalStates

    if item.chemical_states is None:
        from molsysmt._private.smonitor import StructuralInconsistencyError

        raise StructuralInconsistencyError(
            reason="Chemical assignment requires an existing ChemicalStates domain.",
            caller="molsysmt.MolSys",
        )
    return molsysmt_ChemicalStates.set_component_type_to_component(
        item.chemical_states, indices=indices, value=value, skip_digestion=True
    )


@arg_digest(form=form)
def set_molecule_index_to_component(
    item, indices="all", value=None, skip_digestion=False
):
    """
    Setting molecule index to component on form molsysmt.MolSys.


    Parameters
    ----------
    item : molecular system
        Argument item.
    indices : object, default='all'
        Argument indices.
    value : object, default=None
        Argument value.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    .. versionadded:: 1.0.0
    """
    comp_idx = item.chemical_states._get_component_indices().to_numpy()
    group_idx = item.topology.atoms["group_index"].to_numpy()
    mol_idx_arr = item.topology.groups["molecule_index"].to_numpy(copy=True)

    if is_all(indices):
        for ai in range(len(comp_idx)):
            ci = int(comp_idx[ai])
            gi = int(group_idx[ai])
            mol_idx_arr[gi] = value[ci]
    else:
        idx_set = {int(i): pos for pos, i in enumerate(indices)}
        for ai in range(len(comp_idx)):
            ci = int(comp_idx[ai])
            if ci in idx_set:
                mol_idx_arr[int(group_idx[ai])] = value[idx_set[ci]]

    item.topology.groups["molecule_index"] = mol_idx_arr

    pass


@arg_digest(form=form)
def set_molecule_name_to_component(
    item, indices="all", value=None, skip_digestion=False
):
    """
    Setting molecule name to component on form molsysmt.MolSys.


    Parameters
    ----------
    item : molecular system
        Argument item.
    indices : object, default='all'
        Argument indices.
    value : object, default=None
        Argument value.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    .. versionadded:: 1.0.0
    """
    if is_all(indices):
        bridge = _get_molecule_index_for_component(item)
        _set_by_bridge(item.topology.molecules, "molecule_name", bridge, value)
    else:
        bridge = _get_molecule_index_for_component(item)
        for i, ci in enumerate(list(indices)):
            item.topology.molecules.at[int(bridge[ci]), "molecule_name"] = value[i]

    pass


@arg_digest(form=form)
def set_molecule_id_to_component(item, indices="all", value=None, skip_digestion=False):
    """
    Setting molecule id to component on form molsysmt.MolSys.


    Parameters
    ----------
    item : molecular system
        Argument item.
    indices : object, default='all'
        Argument indices.
    value : object, default=None
        Argument value.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    .. versionadded:: 1.0.0
    """
    if is_all(indices):
        bridge = _get_molecule_index_for_component(item)
        _set_by_bridge(item.topology.molecules, "molecule_id", bridge, value)
    else:
        bridge = _get_molecule_index_for_component(item)
        for i, ci in enumerate(list(indices)):
            item.topology.molecules.at[int(bridge[ci]), "molecule_id"] = value[i]

    pass


@arg_digest(form=form)
def set_molecule_type_to_component(
    item, indices="all", value=None, skip_digestion=False
):
    """
    Setting molecule type to component on form molsysmt.MolSys.


    Parameters
    ----------
    item : molecular system
        Argument item.
    indices : object, default='all'
        Argument indices.
    value : object, default=None
        Argument value.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    .. versionadded:: 1.0.0
    """
    if is_all(indices):
        bridge = _get_molecule_index_for_component(item)
        _set_by_bridge(item.topology.molecules, "molecule_type", bridge, value)
    else:
        bridge = _get_molecule_index_for_component(item)
        for i, ci in enumerate(list(indices)):
            item.topology.molecules.at[int(bridge[ci]), "molecule_type"] = value[i]

    pass


@arg_digest(form=form)
def set_chain_index_to_component(item, indices="all", value=None, skip_digestion=False):
    """
    Setting chain index to component on form molsysmt.MolSys.


    Parameters
    ----------
    item : molecular system
        Argument item.
    indices : object, default='all'
        Argument indices.
    value : object, default=None
        Argument value.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    .. versionadded:: 1.0.0
    """
    comp_idx = item.chemical_states._get_component_indices().to_numpy()
    new_chain = item.topology.atoms["chain_index"].to_numpy(copy=True)

    if is_all(indices):
        for ai in range(len(comp_idx)):
            ci = int(comp_idx[ai])
            new_chain[ai] = value[ci]
    else:
        idx_set = {int(i): pos for pos, i in enumerate(indices)}
        for ai in range(len(comp_idx)):
            ci = int(comp_idx[ai])
            if ci in idx_set:
                new_chain[ai] = value[idx_set[ci]]

    item.topology.atoms["chain_index"] = new_chain
    n_chains = len(np.unique(new_chain))
    if n_chains != item.topology.chains.shape[0]:
        item.reset_chains(n_chains=n_chains)
        item.rebuild_chains(
            redefine_indices=True,
            redefine_ids=True,
            redefine_types=True,
            redefine_names=True,
        )

    pass


@arg_digest(form=form)
def set_chain_name_to_component(item, indices="all", value=None, skip_digestion=False):
    """
    Setting chain name to component on form molsysmt.MolSys.


    Parameters
    ----------
    item : molecular system
        Argument item.
    indices : object, default='all'
        Argument indices.
    value : object, default=None
        Argument value.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    .. versionadded:: 1.0.0
    """
    if is_all(indices):
        bridge = _get_chain_index_for_component(item)
        _set_by_bridge(item.topology.chains, "chain_name", bridge, value)
    else:
        bridge = _get_chain_index_for_component(item)
        for i, ci in enumerate(list(indices)):
            item.topology.chains.at[int(bridge[ci]), "chain_name"] = value[i]

    pass


@arg_digest(form=form)
def set_chain_id_to_component(item, indices="all", value=None, skip_digestion=False):
    """
    Setting chain id to component on form molsysmt.MolSys.


    Parameters
    ----------
    item : molecular system
        Argument item.
    indices : object, default='all'
        Argument indices.
    value : object, default=None
        Argument value.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    .. versionadded:: 1.0.0
    """
    if is_all(indices):
        bridge = _get_chain_index_for_component(item)
        _set_by_bridge(item.topology.chains, "chain_id", bridge, value)
    else:
        bridge = _get_chain_index_for_component(item)
        for i, ci in enumerate(list(indices)):
            item.topology.chains.at[int(bridge[ci]), "chain_id"] = value[i]

    pass


@arg_digest(form=form)
def set_chain_type_to_component(item, indices="all", value=None, skip_digestion=False):
    """
    Setting chain type to component on form molsysmt.MolSys.


    Parameters
    ----------
    item : molecular system
        Argument item.
    indices : object, default='all'
        Argument indices.
    value : object, default=None
        Argument value.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    .. versionadded:: 1.0.0
    """
    if is_all(indices):
        bridge = _get_chain_index_for_component(item)
        _set_by_bridge(item.topology.chains, "chain_type", bridge, value)
    else:
        bridge = _get_chain_index_for_component(item)
        for i, ci in enumerate(list(indices)):
            item.topology.chains.at[int(bridge[ci]), "chain_type"] = value[i]

    pass


@arg_digest(form=form)
def set_entity_index_to_component(
    item, indices="all", value=None, skip_digestion=False
):
    """
    Setting entity index to component on form molsysmt.MolSys.


    Parameters
    ----------
    item : molecular system
        Argument item.
    indices : object, default='all'
        Argument indices.
    value : object, default=None
        Argument value.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    .. versionadded:: 1.0.0
    """
    mol_for_comp = _get_molecule_index_for_component(item)

    if is_all(indices):
        for ci, mi in enumerate(mol_for_comp):
            item.topology.molecules.at[int(mi), "entity_index"] = value[ci]
    else:
        for i, ci in enumerate(list(indices)):
            item.topology.molecules.at[int(mol_for_comp[ci]), "entity_index"] = value[i]

    pass


@arg_digest(form=form)
def set_entity_name_to_component(item, indices="all", value=None, skip_digestion=False):
    """
    Setting entity name to component on form molsysmt.MolSys.


    Parameters
    ----------
    item : molecular system
        Argument item.
    indices : object, default='all'
        Argument indices.
    value : object, default=None
        Argument value.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    .. versionadded:: 1.0.0
    """
    if is_all(indices):
        mol_for_comp = _get_molecule_index_for_component(item)
        ent_idx = item.topology.molecules["entity_index"].to_numpy()
        bridge = ent_idx[mol_for_comp]
        _set_by_bridge(item.topology.entities, "entity_name", bridge, value)
    else:
        mol_for_comp = _get_molecule_index_for_component(item)
        for i, ci in enumerate(list(indices)):
            mi = int(mol_for_comp[ci])
            ei = item.topology.molecules.at[mi, "entity_index"]
            item.topology.entities.at[int(ei), "entity_name"] = value[i]

    pass


@arg_digest(form=form)
def set_entity_id_to_component(item, indices="all", value=None, skip_digestion=False):
    """
    Setting entity id to component on form molsysmt.MolSys.


    Parameters
    ----------
    item : molecular system
        Argument item.
    indices : object, default='all'
        Argument indices.
    value : object, default=None
        Argument value.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    .. versionadded:: 1.0.0
    """
    if is_all(indices):
        mol_for_comp = _get_molecule_index_for_component(item)
        ent_idx = item.topology.molecules["entity_index"].to_numpy()
        bridge = ent_idx[mol_for_comp]
        _set_by_bridge(item.topology.entities, "entity_id", bridge, value)
    else:
        mol_for_comp = _get_molecule_index_for_component(item)
        for i, ci in enumerate(list(indices)):
            mi = int(mol_for_comp[ci])
            ei = item.topology.molecules.at[mi, "entity_index"]
            item.topology.entities.at[int(ei), "entity_id"] = value[i]

    pass


@arg_digest(form=form)
def set_entity_type_to_component(item, indices="all", value=None, skip_digestion=False):
    """
    Setting entity type to component on form molsysmt.MolSys.


    Parameters
    ----------
    item : molecular system
        Argument item.
    indices : object, default='all'
        Argument indices.
    value : object, default=None
        Argument value.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    .. versionadded:: 1.0.0
    """
    if is_all(indices):
        mol_for_comp = _get_molecule_index_for_component(item)
        ent_idx = item.topology.molecules["entity_index"].to_numpy()
        bridge = ent_idx[mol_for_comp]
        _set_by_bridge(item.topology.entities, "entity_type", bridge, value)
    else:
        mol_for_comp = _get_molecule_index_for_component(item)
        for i, ci in enumerate(list(indices)):
            mi = int(mol_for_comp[ci])
            ei = item.topology.molecules.at[mi, "entity_index"]
            item.topology.entities.at[int(ei), "entity_type"] = value[i]

    pass


## Molecule


@arg_digest(form=form)
def set_molecule_index_to_molecule(
    item, indices="all", value=None, skip_digestion=False
):
    """
    Checking the selected molecule positions on molsysmt.MolSys.


    Parameters
    ----------
    item : molecular system
        Native MolSys containing the selected molecule rows.
    indices : object, default='all'
        Selected molecule positions in assignment order.
    value : object, default=None
        Only the current positions in selection order are accepted.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    .. versionadded:: 1.0.0
    """
    from ..molsysmt_Topology.set import set_molecule_index_to_molecule as aux_set

    return aux_set(item.topology, indices=indices, value=value, skip_digestion=True)


@arg_digest(form=form)
def set_molecule_name_to_molecule(
    item, indices="all", value=None, skip_digestion=False
):
    """
    Setting molecule name to molecule on form molsysmt.MolSys.


    Parameters
    ----------
    item : molecular system
        Argument item.
    indices : object, default='all'
        Argument indices.
    value : object, default=None
        Argument value.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    .. versionadded:: 1.0.0
    """
    from ..molsysmt_Topology.set import set_molecule_name_to_molecule as aux_set

    return aux_set(item.topology, indices=indices, value=value, skip_digestion=True)


@arg_digest(form=form)
def set_molecule_id_to_molecule(item, indices="all", value=None, skip_digestion=False):
    """
    Setting molecule id to molecule on form molsysmt.MolSys.


    Parameters
    ----------
    item : molecular system
        Argument item.
    indices : object, default='all'
        Argument indices.
    value : object, default=None
        Argument value.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    .. versionadded:: 1.0.0
    """
    from ..molsysmt_Topology.set import set_molecule_id_to_molecule as aux_set

    return aux_set(item.topology, indices=indices, value=value, skip_digestion=True)


@arg_digest(form=form)
def set_molecule_type_to_molecule(
    item, indices="all", value=None, skip_digestion=False
):
    """
    Setting molecule type to molecule on form molsysmt.MolSys.


    Parameters
    ----------
    item : molecular system
        Argument item.
    indices : object, default='all'
        Argument indices.
    value : object, default=None
        Argument value.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    .. versionadded:: 1.0.0
    """
    from ..molsysmt_Topology.set import set_molecule_type_to_molecule as aux_set

    return aux_set(item.topology, indices=indices, value=value, skip_digestion=True)


@arg_digest(form=form)
def set_chain_index_to_molecule(item, indices="all", value=None, skip_digestion=False):
    """
    Setting chain index to molecule on form molsysmt.MolSys.


    Parameters
    ----------
    item : molecular system
        Argument item.
    indices : object, default='all'
        Argument indices.
    value : object, default=None
        Argument value.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    .. versionadded:: 1.0.0
    """
    from ..molsysmt_Topology.set import set_chain_index_to_molecule as aux_set

    return aux_set(item.topology, indices=indices, value=value, skip_digestion=True)


@arg_digest(form=form)
def set_chain_name_to_molecule(item, indices="all", value=None, skip_digestion=False):
    """
    Setting chain name to molecule on form molsysmt.MolSys.


    Parameters
    ----------
    item : molecular system
        Argument item.
    indices : object, default='all'
        Argument indices.
    value : object, default=None
        Argument value.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    .. versionadded:: 1.0.0
    """
    from ..molsysmt_Topology.set import set_chain_name_to_molecule as aux_set

    return aux_set(item.topology, indices=indices, value=value, skip_digestion=True)


@arg_digest(form=form)
def set_chain_id_to_molecule(item, indices="all", value=None, skip_digestion=False):
    """
    Setting chain id to molecule on form molsysmt.MolSys.


    Parameters
    ----------
    item : molecular system
        Argument item.
    indices : object, default='all'
        Argument indices.
    value : object, default=None
        Argument value.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    .. versionadded:: 1.0.0
    """
    from ..molsysmt_Topology.set import set_chain_id_to_molecule as aux_set

    return aux_set(item.topology, indices=indices, value=value, skip_digestion=True)


@arg_digest(form=form)
def set_chain_type_to_molecule(item, indices="all", value=None, skip_digestion=False):
    """
    Setting chain type to molecule on form molsysmt.MolSys.


    Parameters
    ----------
    item : molecular system
        Argument item.
    indices : object, default='all'
        Argument indices.
    value : object, default=None
        Argument value.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    .. versionadded:: 1.0.0
    """
    from ..molsysmt_Topology.set import set_chain_type_to_molecule as aux_set

    return aux_set(item.topology, indices=indices, value=value, skip_digestion=True)


@arg_digest(form=form)
def set_entity_index_to_molecule(item, indices="all", value=None, skip_digestion=False):
    """
    Setting entity index to molecule on form molsysmt.MolSys.


    Parameters
    ----------
    item : molecular system
        Argument item.
    indices : object, default='all'
        Argument indices.
    value : object, default=None
        Argument value.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    .. versionadded:: 1.0.0
    """
    from ..molsysmt_Topology.set import set_entity_index_to_molecule as aux_set

    return aux_set(item.topology, indices=indices, value=value, skip_digestion=True)


@arg_digest(form=form)
def set_entity_name_to_molecule(item, indices="all", value=None, skip_digestion=False):
    """
    Setting entity name to molecule on form molsysmt.MolSys.


    Parameters
    ----------
    item : molecular system
        Argument item.
    indices : object, default='all'
        Argument indices.
    value : object, default=None
        Argument value.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    .. versionadded:: 1.0.0
    """
    from ..molsysmt_Topology.set import set_entity_name_to_molecule as aux_set

    return aux_set(item.topology, indices=indices, value=value, skip_digestion=True)


@arg_digest(form=form)
def set_entity_id_to_molecule(item, indices="all", value=None, skip_digestion=False):
    """
    Setting entity id to molecule on form molsysmt.MolSys.


    Parameters
    ----------
    item : molecular system
        Argument item.
    indices : object, default='all'
        Argument indices.
    value : object, default=None
        Argument value.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    .. versionadded:: 1.0.0
    """
    from ..molsysmt_Topology.set import set_entity_id_to_molecule as aux_set

    return aux_set(item.topology, indices=indices, value=value, skip_digestion=True)


@arg_digest(form=form)
def set_entity_type_to_molecule(item, indices="all", value=None, skip_digestion=False):
    """
    Setting entity type to molecule on form molsysmt.MolSys.


    Parameters
    ----------
    item : molecular system
        Argument item.
    indices : object, default='all'
        Argument indices.
    value : object, default=None
        Argument value.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    .. versionadded:: 1.0.0
    """
    from ..molsysmt_Topology.set import set_entity_type_to_molecule as aux_set

    return aux_set(item.topology, indices=indices, value=value, skip_digestion=True)


## Chain


@arg_digest(form=form)
def set_molecule_index_to_chain(item, indices="all", value=None, skip_digestion=False):
    """
    Setting molecule index to chain on form molsysmt.MolSys.


    Parameters
    ----------
    item : molecular system
        Argument item.
    indices : object, default='all'
        Argument indices.
    value : object, default=None
        Argument value.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    .. versionadded:: 1.0.0
    """
    from ..molsysmt_Topology.set import set_molecule_index_to_chain as aux_set

    return aux_set(item.topology, indices=indices, value=value, skip_digestion=True)


@arg_digest(form=form)
def set_molecule_name_to_chain(item, indices="all", value=None, skip_digestion=False):
    """
    Setting molecule name to chain on form molsysmt.MolSys.


    Parameters
    ----------
    item : molecular system
        Argument item.
    indices : object, default='all'
        Argument indices.
    value : object, default=None
        Argument value.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    .. versionadded:: 1.0.0
    """
    from ..molsysmt_Topology.set import set_molecule_name_to_chain as aux_set

    return aux_set(item.topology, indices=indices, value=value, skip_digestion=True)


@arg_digest(form=form)
def set_molecule_id_to_chain(item, indices="all", value=None, skip_digestion=False):
    """
    Setting molecule id to chain on form molsysmt.MolSys.


    Parameters
    ----------
    item : molecular system
        Argument item.
    indices : object, default='all'
        Argument indices.
    value : object, default=None
        Argument value.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    .. versionadded:: 1.0.0
    """
    from ..molsysmt_Topology.set import set_molecule_id_to_chain as aux_set

    return aux_set(item.topology, indices=indices, value=value, skip_digestion=True)


@arg_digest(form=form)
def set_molecule_type_to_chain(item, indices="all", value=None, skip_digestion=False):
    """
    Setting molecule type to chain on form molsysmt.MolSys.


    Parameters
    ----------
    item : molecular system
        Argument item.
    indices : object, default='all'
        Argument indices.
    value : object, default=None
        Argument value.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    .. versionadded:: 1.0.0
    """
    from ..molsysmt_Topology.set import set_molecule_type_to_chain as aux_set

    return aux_set(item.topology, indices=indices, value=value, skip_digestion=True)


@arg_digest(form=form)
def set_chain_index_to_chain(item, indices="all", value=None, skip_digestion=False):
    """
    Checking the selected chain positions on molsysmt.MolSys.


    Parameters
    ----------
    item : molecular system
        Native MolSys containing the selected chain rows.
    indices : object, default='all'
        Selected chain positions in assignment order.
    value : object, default=None
        Only the current positions in selection order are accepted.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    .. versionadded:: 1.0.0
    """
    from ..molsysmt_Topology.set import set_chain_index_to_chain as aux_set

    return aux_set(item.topology, indices=indices, value=value, skip_digestion=True)


@arg_digest(form=form)
def set_chain_name_to_chain(item, indices="all", value=None, skip_digestion=False):
    """
    Setting chain name to chain on form molsysmt.MolSys.


    Parameters
    ----------
    item : molecular system
        Argument item.
    indices : object, default='all'
        Argument indices.
    value : object, default=None
        Argument value.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    .. versionadded:: 1.0.0
    """
    from ..molsysmt_Topology.set import set_chain_name_to_chain as aux_set

    return aux_set(item.topology, indices=indices, value=value, skip_digestion=True)


@arg_digest(form=form)
def set_chain_id_to_chain(item, indices="all", value=None, skip_digestion=False):
    """
    Setting chain id to chain on form molsysmt.MolSys.


    Parameters
    ----------
    item : molecular system
        Argument item.
    indices : object, default='all'
        Argument indices.
    value : object, default=None
        Argument value.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    .. versionadded:: 1.0.0
    """
    from ..molsysmt_Topology.set import set_chain_id_to_chain as aux_set

    return aux_set(item.topology, indices=indices, value=value, skip_digestion=True)


@arg_digest(form=form)
def set_chain_type_to_chain(item, indices="all", value=None, skip_digestion=False):
    """
    Setting chain type to chain on form molsysmt.MolSys.


    Parameters
    ----------
    item : molecular system
        Argument item.
    indices : object, default='all'
        Argument indices.
    value : object, default=None
        Argument value.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    .. versionadded:: 1.0.0
    """
    from ..molsysmt_Topology.set import set_chain_type_to_chain as aux_set

    return aux_set(item.topology, indices=indices, value=value, skip_digestion=True)


@arg_digest(form=form)
def set_entity_index_to_chain(item, indices="all", value=None, skip_digestion=False):
    """
    Setting entity index to chain on form molsysmt.MolSys.


    Parameters
    ----------
    item : molecular system
        Argument item.
    indices : object, default='all'
        Argument indices.
    value : object, default=None
        Argument value.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    .. versionadded:: 1.0.0
    """
    from ..molsysmt_Topology.set import set_entity_index_to_chain as aux_set

    return aux_set(item.topology, indices=indices, value=value, skip_digestion=True)


@arg_digest(form=form)
def set_entity_name_to_chain(item, indices="all", value=None, skip_digestion=False):
    """
    Setting entity name to chain on form molsysmt.MolSys.


    Parameters
    ----------
    item : molecular system
        Argument item.
    indices : object, default='all'
        Argument indices.
    value : object, default=None
        Argument value.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    .. versionadded:: 1.0.0
    """
    from ..molsysmt_Topology.set import set_entity_name_to_chain as aux_set

    return aux_set(item.topology, indices=indices, value=value, skip_digestion=True)


@arg_digest(form=form)
def set_entity_id_to_chain(item, indices="all", value=None, skip_digestion=False):
    """
    Setting entity id to chain on form molsysmt.MolSys.


    Parameters
    ----------
    item : molecular system
        Argument item.
    indices : object, default='all'
        Argument indices.
    value : object, default=None
        Argument value.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    .. versionadded:: 1.0.0
    """
    from ..molsysmt_Topology.set import set_entity_id_to_chain as aux_set

    return aux_set(item.topology, indices=indices, value=value, skip_digestion=True)


@arg_digest(form=form)
def set_entity_type_to_chain(item, indices="all", value=None, skip_digestion=False):
    """
    Setting entity type to chain on form molsysmt.MolSys.


    Parameters
    ----------
    item : molecular system
        Argument item.
    indices : object, default='all'
        Argument indices.
    value : object, default=None
        Argument value.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    .. versionadded:: 1.0.0
    """
    from ..molsysmt_Topology.set import set_entity_type_to_chain as aux_set

    return aux_set(item.topology, indices=indices, value=value, skip_digestion=True)


## Entity


@arg_digest(form=form)
def set_entity_index_to_entity(item, indices="all", value=None, skip_digestion=False):
    """
    Checking the selected entity positions on molsysmt.MolSys.


    Parameters
    ----------
    item : molecular system
        Native MolSys containing the selected entity rows.
    indices : object, default='all'
        Selected entity positions in assignment order.
    value : object, default=None
        Only the current positions in selection order are accepted.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    .. versionadded:: 1.0.0
    """
    from ..molsysmt_Topology.set import set_entity_index_to_entity as aux_set

    return aux_set(item.topology, indices=indices, value=value, skip_digestion=True)


@arg_digest(form=form)
def set_entity_name_to_entity(item, indices="all", value=None, skip_digestion=False):
    """
    Setting entity name to entity on form molsysmt.MolSys.


    Parameters
    ----------
    item : molecular system
        Argument item.
    indices : object, default='all'
        Argument indices.
    value : object, default=None
        Argument value.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    .. versionadded:: 1.0.0
    """
    from ..molsysmt_Topology.set import set_entity_name_to_entity as aux_set

    return aux_set(item.topology, indices=indices, value=value, skip_digestion=True)


@arg_digest(form=form)
def set_entity_id_to_entity(item, indices="all", value=None, skip_digestion=False):
    """
    Setting entity id to entity on form molsysmt.MolSys.


    Parameters
    ----------
    item : molecular system
        Argument item.
    indices : object, default='all'
        Argument indices.
    value : object, default=None
        Argument value.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    .. versionadded:: 1.0.0
    """
    from ..molsysmt_Topology.set import set_entity_id_to_entity as aux_set

    return aux_set(item.topology, indices=indices, value=value, skip_digestion=True)


@arg_digest(form=form)
def set_entity_type_to_entity(item, indices="all", value=None, skip_digestion=False):
    """
    Setting entity type to entity on form molsysmt.MolSys.


    Parameters
    ----------
    item : molecular system
        Argument item.
    indices : object, default='all'
        Argument indices.
    value : object, default=None
        Argument value.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    .. versionadded:: 1.0.0
    """
    from ..molsysmt_Topology.set import set_entity_type_to_entity as aux_set

    return aux_set(item.topology, indices=indices, value=value, skip_digestion=True)


###
### System
###


@arg_digest(form=form)
def set_structure_id_to_system(
    item, structure_indices="all", value=None, skip_digestion=False
):
    """
    Setting structure id to system on form molsysmt.MolSys.


    Parameters
    ----------
    item : molecular system
        Argument item.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Structure indices (0-based) to include or process.
    value : object, default=None
        Argument value.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    .. versionadded:: 1.0.0
    """
    from ..molsysmt_Structures.set import set_structure_id_to_system as aux_set

    return aux_set(
        item.structures,
        structure_indices=structure_indices,
        value=value,
        skip_digestion=True,
    )


@arg_digest(form=form)
def set_structure_chemical_state_index_to_system(
    item, structure_indices="all", value=None, skip_digestion=False
):
    """
    Setting structure chemical state index to system on form molsysmt.MolSys.


    Parameters
    ----------
    item : molecular system
        Argument item.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Structure indices (0-based) to include or process.
    value : object, default=None
        Argument value.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Notes
    -----
    Assigning or clearing the association invalidates named analyses only for
    the selected structures. Unselected structures keep their resolved
    associations. Invalid values are rejected before publishing edits.

    .. versionadded:: 1.0.0
    """

    return item._set_structure_chemical_state_indices(
        value, structure_indices=structure_indices
    )


@arg_digest(form=form)
def set_time_to_system(item, structure_indices="all", value=None, skip_digestion=False):
    """
    Setting time to system on form molsysmt.MolSys.


    Parameters
    ----------
    item : molecular system
        Argument item.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Structure indices (0-based) to include or process.
    value : object, default=None
        Argument value.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    .. versionadded:: 1.0.0
    """
    from ..molsysmt_Structures.set import set_time_to_system as aux_set

    return aux_set(
        item.structures,
        structure_indices=structure_indices,
        value=value,
        skip_digestion=True,
    )


@arg_digest(form=form)
def set_box_to_system(item, structure_indices="all", value=None, skip_digestion=False):
    """
    Setting box to system on form molsysmt.MolSys.


    Parameters
    ----------
    item : molecular system
        Argument item.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Structure indices (0-based) to include or process.
    value : object, default=None
        Argument value.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Notes
    -----
    Selected structures become unevaluated in every named interaction analysis
    once geometry delegation starts, including when clearing a full box series.
    Full assignment preserves alignment with every stored structural series,
    including when no analyses are attached. Supply one box per addressed
    structure; a single box is not broadcast across multiple structures.

    .. versionadded:: 1.0.0
    """
    from ..molsysmt_Structures.set import set_box_to_system as aux_set

    if (
        item.interactions
        and is_all(structure_indices)
        and value is not None
        and value.shape[0] != item.structures.n_structures
    ):
        raise StructuralInconsistencyError(
            "Geometry setters cannot resize a structure axis with attached interactions; use extraction or append_structures.",
            caller="molsysmt.form.molsysmt_MolSys.set",
        )
    with item._invalidating_interaction_frames(structure_indices):
        return aux_set(
            item.structures,
            structure_indices=structure_indices,
            value=value,
            skip_digestion=True,
        )


@arg_digest(form=form)
def set_coordinates_to_system(
    item, structure_indices="all", value=None, skip_digestion=False
):
    """
    Setting coordinates to system on form molsysmt.MolSys.


    Parameters
    ----------
    item : molecular system
        Argument item.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Structure indices (0-based) to include or process.
    value : object, default=None
        Argument value.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    .. versionadded:: 1.0.0
    """
    return set_coordinates_to_atom(
        item,
        indices="all",
        structure_indices=structure_indices,
        value=value,
        skip_digestion=True,
    )


# Mechanical


@arg_digest(form=form)
def set_forcefield_to_system(item, value=None, skip_digestion=False):
    """
    Setting forcefield to system on form molsysmt.MolSys.


    Parameters
    ----------
    item : molecular system
        Argument item.
    value : object, default=None
        Argument value.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    .. versionadded:: 1.0.0
    """
    from ..molsysmt_MolecularMechanics.set import set_forcefield_to_system as aux_set

    return aux_set(item.molecular_mechanics, value=value, skip_digestion=True)


@arg_digest(form=form)
def set_non_bonded_method_to_system(item, value=None, skip_digestion=False):
    """
    Setting non bonded method to system on form molsysmt.MolSys.


    Parameters
    ----------
    item : molecular system
        Argument item.
    value : object, default=None
        Argument value.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    .. versionadded:: 1.0.0
    """
    from ..molsysmt_MolecularMechanics.set import (
        set_non_bonded_method_to_system as aux_set,
    )

    return aux_set(item.molecular_mechanics, value=value, skip_digestion=True)


@arg_digest(form=form)
def set_cutoff_distance_to_system(item, value=None, skip_digestion=False):
    """
    Setting cutoff distance to system on form molsysmt.MolSys.


    Parameters
    ----------
    item : molecular system
        Argument item.
    value : object, default=None
        Argument value.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    .. versionadded:: 1.0.0
    """
    from ..molsysmt_MolecularMechanics.set import (
        set_cutoff_distance_to_system as aux_set,
    )

    return aux_set(item.molecular_mechanics, value=value, skip_digestion=True)


@arg_digest(form=form)
def set_switch_distance_to_system(item, value=None, skip_digestion=False):
    """
    Setting switch distance to system on form molsysmt.MolSys.


    Parameters
    ----------
    item : molecular system
        Argument item.
    value : object, default=None
        Argument value.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    .. versionadded:: 1.0.0
    """
    from ..molsysmt_MolecularMechanics.set import (
        set_switch_distance_to_system as aux_set,
    )

    return aux_set(item.molecular_mechanics, value=value, skip_digestion=True)


@arg_digest(form=form)
def set_dispersion_correction_to_system(item, value=None, skip_digestion=False):
    """
    Setting dispersion correction to system on form molsysmt.MolSys.


    Parameters
    ----------
    item : molecular system
        Argument item.
    value : object, default=None
        Argument value.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    .. versionadded:: 1.0.0
    """
    from ..molsysmt_MolecularMechanics.set import (
        set_dispersion_correction_to_system as aux_set,
    )

    return aux_set(item.molecular_mechanics, value=value, skip_digestion=True)


@arg_digest(form=form)
def set_ewald_error_tolerance_to_system(item, value=None, skip_digestion=False):
    """
    Setting ewald error tolerance to system on form molsysmt.MolSys.


    Parameters
    ----------
    item : molecular system
        Argument item.
    value : object, default=None
        Argument value.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    .. versionadded:: 1.0.0
    """
    from ..molsysmt_MolecularMechanics.set import (
        set_ewald_error_tolerance_to_system as aux_set,
    )

    return aux_set(item.molecular_mechanics, value=value, skip_digestion=True)


@arg_digest(form=form)
def set_hydrogen_mass_to_system(item, value=None, skip_digestion=False):
    """
    Setting hydrogen mass to system on form molsysmt.MolSys.


    Parameters
    ----------
    item : molecular system
        Argument item.
    value : object, default=None
        Argument value.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    .. versionadded:: 1.0.0
    """
    from ..molsysmt_MolecularMechanics.set import set_hydrogen_mass_to_system as aux_set

    return aux_set(item.molecular_mechanics, value=value, skip_digestion=True)


@arg_digest(form=form)
def set_constraints_to_system(item, value=None, skip_digestion=False):
    """
    Setting constraints to system on form molsysmt.MolSys.


    Parameters
    ----------
    item : molecular system
        Argument item.
    value : object, default=None
        Argument value.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    .. versionadded:: 1.0.0
    """
    from ..molsysmt_MolecularMechanics.set import set_constraints_to_system as aux_set

    return aux_set(item.molecular_mechanics, value=value, skip_digestion=True)


@arg_digest(form=form)
def set_flexible_constraints_to_system(item, value=None, skip_digestion=False):
    """
    Setting flexible constraints to system on form molsysmt.MolSys.


    Parameters
    ----------
    item : molecular system
        Argument item.
    value : object, default=None
        Argument value.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    .. versionadded:: 1.0.0
    """
    from ..molsysmt_MolecularMechanics.set import (
        set_flexible_constraints_to_system as aux_set,
    )

    return aux_set(item.molecular_mechanics, value=value, skip_digestion=True)


@arg_digest(form=form)
def set_water_model_to_system(item, value=None, skip_digestion=False):
    """
    Setting water model to system on form molsysmt.MolSys.


    Parameters
    ----------
    item : molecular system
        Argument item.
    value : object, default=None
        Argument value.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    .. versionadded:: 1.0.0
    """
    from ..molsysmt_MolecularMechanics.set import set_water_model_to_system as aux_set

    return aux_set(item.molecular_mechanics, value=value, skip_digestion=True)


@arg_digest(form=form)
def set_rigid_water_to_system(item, value=None, skip_digestion=False):
    """
    Setting rigid water to system on form molsysmt.MolSys.


    Parameters
    ----------
    item : molecular system
        Argument item.
    value : object, default=None
        Argument value.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    .. versionadded:: 1.0.0
    """
    from ..molsysmt_MolecularMechanics.set import set_rigid_water_to_system as aux_set

    return aux_set(item.molecular_mechanics, value=value, skip_digestion=True)


@arg_digest(form=form)
def set_implicit_solvent_to_system(item, value=None, skip_digestion=False):
    """
    Setting implicit solvent to system on form molsysmt.MolSys.


    Parameters
    ----------
    item : molecular system
        Argument item.
    value : object, default=None
        Argument value.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    .. versionadded:: 1.0.0
    """
    from ..molsysmt_MolecularMechanics.set import (
        set_implicit_solvent_to_system as aux_set,
    )

    return aux_set(item.molecular_mechanics, value=value, skip_digestion=True)


@arg_digest(form=form)
def set_solute_dielectric_to_system(item, value=None, skip_digestion=False):
    """
    Setting solute dielectric to system on form molsysmt.MolSys.


    Parameters
    ----------
    item : molecular system
        Argument item.
    value : object, default=None
        Argument value.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    .. versionadded:: 1.0.0
    """
    from ..molsysmt_MolecularMechanics.set import (
        set_solute_dielectric_to_system as aux_set,
    )

    return aux_set(item.molecular_mechanics, value=value, skip_digestion=True)


@arg_digest(form=form)
def set_solvent_dielectric_to_system(item, value=None, skip_digestion=False):
    """
    Setting solvent dielectric to system on form molsysmt.MolSys.


    Parameters
    ----------
    item : molecular system
        Argument item.
    value : object, default=None
        Argument value.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    .. versionadded:: 1.0.0
    """
    from ..molsysmt_MolecularMechanics.set import (
        set_solvent_dielectric_to_system as aux_set,
    )

    return aux_set(item.molecular_mechanics, value=value, skip_digestion=True)


@arg_digest(form=form)
def set_salt_concentration_to_system(item, value=None, skip_digestion=False):
    """
    Setting salt concentration to system on form molsysmt.MolSys.


    Parameters
    ----------
    item : molecular system
        Argument item.
    value : object, default=None
        Argument value.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    .. versionadded:: 1.0.0
    """
    from ..molsysmt_MolecularMechanics.set import (
        set_salt_concentration_to_system as aux_set,
    )

    return aux_set(item.molecular_mechanics, value=value, skip_digestion=True)


@arg_digest(form=form)
def set_kappa_to_system(item, value=None, skip_digestion=False):
    """
    Setting kappa to system on form molsysmt.MolSys.


    Parameters
    ----------
    item : molecular system
        Argument item.
    value : object, default=None
        Argument value.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    .. versionadded:: 1.0.0
    """
    from ..molsysmt_MolecularMechanics.set import set_kappa_to_system as aux_set

    return aux_set(item.molecular_mechanics, value=value, skip_digestion=True)


def _get_component_index_for_group(item):
    """Array of component_index, one per group (first atom found)."""
    n_groups = len(item.topology.groups)
    bridge = np.zeros(n_groups, dtype=int)
    seen = np.zeros(n_groups, dtype=bool)
    group_idx = item.topology.atoms["group_index"].to_numpy()
    comp_idx = item.chemical_states._get_component_indices().to_numpy()
    for ai in range(len(group_idx)):
        gi = int(group_idx[ai])
        if not seen[gi]:
            bridge[gi] = int(comp_idx[ai])
            seen[gi] = True
    return bridge


def _set_by_bridge(target_df, target_col, bridge_indices, value):
    """Set target_df[target_col] using first value per unique bridge index.

    Uses full column reassignment to avoid dtype enforcement of .at[].
    """
    n_target = len(target_df)
    new_values = [None] * n_target
    for src_i, bi in enumerate(bridge_indices):
        bi_int = int(bi)
        if new_values[bi_int] is None:
            new_values[bi_int] = value[src_i]
    # Only update positions that were touched (keep original for untouched)
    current = target_df[target_col].tolist()
    for i, v in enumerate(new_values):
        if v is not None:
            current[i] = v
    target_df[target_col] = current


def _get_chain_index_for_component(item):
    """Array of chain_index, one per component (first atom found)."""
    n_components = len(item.chemical_states._resolve_chemical_state().components)
    bridge = np.zeros(n_components, dtype=int)
    seen = np.zeros(n_components, dtype=bool)
    comp_idx = item.chemical_states._get_component_indices().to_numpy()
    chain_idx = item.topology.atoms["chain_index"].to_numpy()
    for ai in range(len(comp_idx)):
        ci = int(comp_idx[ai])
        if not seen[ci]:
            bridge[ci] = int(chain_idx[ai])
            seen[ci] = True
    return bridge


def _get_molecule_index_for_component(item):
    """Array of molecule_index, one per component (first atom found)."""
    n_components = len(item.chemical_states._resolve_chemical_state().components)
    bridge = np.zeros(n_components, dtype=int)
    seen = np.zeros(n_components, dtype=bool)
    comp_idx = item.chemical_states._get_component_indices().to_numpy()
    group_idx = item.topology.atoms["group_index"].to_numpy()
    mol_idx_arr = item.topology.groups["molecule_index"].to_numpy()
    for ai in range(len(comp_idx)):
        ci = int(comp_idx[ai])
        if not seen[ci]:
            bridge[ci] = int(mol_idx_arr[int(group_idx[ai])])
            seen[ci] = True
    return bridge


@arg_digest(form="molsysmt.MolSys")
def set_particle_parameters_to_system(item, value=None, skip_digestion=False):
    """Replacing the entire working particle table and its map together.

    Parameters
    ----------
    item : molsysmt.MolSys
        System receiving the complete particle table.
    value : dict or None, default=None
        Atom-to-particle positions and unit-bearing mass, charge, sigma and
        epsilon vectors. None clears the working particles.
    skip_digestion : bool, default=False
        Skip argument digestion only for validated inputs.

    .. versionadded:: 1.0.0
    """
    from molsysmt.native._particle_parameters import normalize

    count = item._get_n_atoms()
    domain = item.molecular_mechanics
    if domain is None or count is None or domain._atom_count() not in (None, count):
        raise StructuralInconsistencyError(
            reason="Particle parameters require a common declared MolSys atom axis."
        )
    domain._particle_parameters = normalize(value, count, "molsysmt.set")
