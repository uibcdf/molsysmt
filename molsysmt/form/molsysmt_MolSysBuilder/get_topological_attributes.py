import importlib

from molsysmt._private.argdigest import arg_digest
from molsysmt.form._bond_projection import FIELDS as _BOND_FIELDS
from molsysmt.form._bond_projection import PARENTS as _BOND_PARENTS
from molsysmt.native._group_hierarchy import GROUP_TYPES, MOLECULE_TYPES

from ._delegated_getter import make_delegated_getter

form = "molsysmt.MolSysBuilder"


@arg_digest(form=form)
def get_n_bonds_from_system(item, skip_digestion=False):
    """
    Getting n bonds from system in form molsysmt.MolSysBuilder.


    Parameters
    ----------
    item : molecular system
        Argument item.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    object
        Resulting object in object form.


    .. versionadded:: 1.0.0
    """
    from molsysmt.form import molsysmt_MolSys

    return molsysmt_MolSys.get_n_bonds_from_system(
        item._query_view(), skip_digestion=True
    )


@arg_digest(form=form)
def get_bonded_atom_pairs_from_system(item, skip_digestion=False):
    """
    Getting bonded atom pairs from system in form molsysmt.MolSysBuilder.


    Parameters
    ----------
    item : molecular system
        Argument item.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    object
        Resulting object in object form.


    .. versionadded:: 1.0.0
    """
    from molsysmt.form import molsysmt_MolSys

    return molsysmt_MolSys.get_bonded_atom_pairs_from_system(
        item._query_view(), skip_digestion=True
    )


# All stable fields use the owning inventory, including direct atom-to-molecule links.
_target_module = importlib.import_module(
    "molsysmt.form.molsysmt_Topology.get_topological_attributes"
)
for _name in _target_module.__all__:
    if _name not in globals():
        globals()[_name] = make_delegated_getter(
            _name,
            getattr(_target_module, _name),
            "topology",
        )

del _name, _target_module


@arg_digest(form=form)
def get_formal_charge_from_atom(item, indices="all", skip_digestion=False):
    """Reading stored integer formal charges in elementary-charge units.

    Parameters
    ----------
    item : molsysmt.MolSysBuilder
        Collection with an unambiguous active or reference chemical state.
    indices : 'all' or array-like of int, default='all'
        Positions on the selected state's atom axis, retaining order and repetitions.
    skip_digestion : bool, default=False
        Skip digestion only for already validated arguments.

    Returns
    -------
    list of int or None, or None
        Formal charge per atom, in integer multiples of the elementary charge;
        not a partial charge or a summed system charge.
        An absent atom-property column returns None; a materialized column retains
        one nullable value per selected atom, including an empty list for no atoms.

    .. versionadded:: 1.0.0
    """
    from molsysmt.form import molsysmt_MolSys

    return molsysmt_MolSys.get_formal_charge_from_atom(
        item._query_view(), indices=indices, skip_digestion=True
    )


@arg_digest(form=form)
def get_atom_is_aromatic_from_atom(item, indices="all", skip_digestion=False):
    """Reading stored atom aromaticity assignments.

    Parameters
    ----------
    item : molsysmt.MolSysBuilder
        Collection with an unambiguous active or reference chemical state.
    indices : 'all' or array-like of int, default='all'
        Positions on the selected state's atom axis, retaining order and repetitions.
    skip_digestion : bool, default=False
        Skip digestion only for already validated arguments.

    Returns
    -------
    list of bool or None, or None
        Declared aromaticity per atom; no ring perception or aromaticity model
        is executed.
        An absent atom-property column returns None; a materialized column retains
        one nullable value per selected atom, including an empty list for no atoms.

    .. versionadded:: 1.0.0
    """
    from molsysmt.form import molsysmt_MolSys

    return molsysmt_MolSys.get_atom_is_aromatic_from_atom(
        item._query_view(), indices=indices, skip_digestion=True
    )


@arg_digest(form=form)
def get_n_unpaired_electrons_from_atom(item, indices="all", skip_digestion=False):
    """Reading stored unpaired-electron counts.

    Parameters
    ----------
    item : molsysmt.MolSysBuilder
        Collection with an unambiguous active or reference chemical state.
    indices : 'all' or array-like of int, default='all'
        Positions on the selected state's atom axis, retaining order and repetitions.
    skip_digestion : bool, default=False
        Skip digestion only for already validated arguments.

    Returns
    -------
    list of int or None, or None
        Assigned unpaired-electron count per atom; unknown radical state remains
        missing.
        An absent atom-property column returns None; a materialized column retains
        one nullable value per selected atom, including an empty list for no atoms.

    .. versionadded:: 1.0.0
    """
    from molsysmt.form import molsysmt_MolSys

    return molsysmt_MolSys.get_n_unpaired_electrons_from_atom(
        item._query_view(), indices=indices, skip_digestion=True
    )


@arg_digest(form=form)
def get_n_implicit_hydrogens_from_atom(item, indices="all", skip_digestion=False):
    """Reading stored implicit-hydrogen counts.

    Parameters
    ----------
    item : molsysmt.MolSysBuilder
        Collection with an unambiguous active or reference chemical state.
    indices : 'all' or array-like of int, default='all'
        Positions on the selected state's atom axis, retaining order and repetitions.
    skip_digestion : bool, default=False
        Skip digestion only for already validated arguments.

    Returns
    -------
    list of int or None, or None
        Assigned implicit-hydrogen count per atom; no valence completion is performed.
        An absent atom-property column returns None; a materialized column retains
        one nullable value per selected atom, including an empty list for no atoms.

    .. versionadded:: 1.0.0
    """
    from molsysmt.form import molsysmt_MolSys

    return molsysmt_MolSys.get_n_implicit_hydrogens_from_atom(
        item._query_view(), indices=indices, skip_digestion=True
    )


@arg_digest(form=form)
def get_n_explicit_hydrogens_from_atom(item, indices="all", skip_digestion=False):
    """Reading stored explicit-hydrogen counts.

    Parameters
    ----------
    item : molsysmt.MolSysBuilder
        Collection with an unambiguous active or reference chemical state.
    indices : 'all' or array-like of int, default='all'
        Positions on the selected state's atom axis, retaining order and repetitions.
    skip_digestion : bool, default=False
        Skip digestion only for already validated arguments.

    Returns
    -------
    list of int or None, or None
        Assigned explicit-hydrogen count per atom; bonds and atom inventory are
        not recounted.
        An absent atom-property column returns None; a materialized column retains
        one nullable value per selected atom, including an empty list for no atoms.

    .. versionadded:: 1.0.0
    """
    from molsysmt.form import molsysmt_MolSys

    return molsysmt_MolSys.get_n_explicit_hydrogens_from_atom(
        item._query_view(), indices=indices, skip_digestion=True
    )


@arg_digest(form=form)
def get_allows_implicit_hydrogens_from_atom(item, indices="all", skip_digestion=False):
    """Reading stored permission for implicit hydrogens.

    Parameters
    ----------
    item : molsysmt.MolSysBuilder
        Collection with an unambiguous active or reference chemical state.
    indices : 'all' or array-like of int, default='all'
        Positions on the selected state's atom axis, retaining order and repetitions.
    skip_digestion : bool, default=False
        Skip digestion only for already validated arguments.

    Returns
    -------
    list of bool or None, or None
        Declared permission per atom; false is an available assignment, not a
        missing value.
        An absent atom-property column returns None; a materialized column retains
        one nullable value per selected atom, including an empty list for no atoms.

    .. versionadded:: 1.0.0
    """
    from molsysmt.form import molsysmt_MolSys

    return molsysmt_MolSys.get_allows_implicit_hydrogens_from_atom(
        item._query_view(), indices=indices, skip_digestion=True
    )


@arg_digest(form=form)
def get_atom_stereochemistry_from_atom(item, indices="all", skip_digestion=False):
    """Reading stored atom stereochemistry labels.

    Parameters
    ----------
    item : molsysmt.MolSysBuilder
        Collection with an unambiguous active or reference chemical state.
    indices : 'all' or array-like of int, default='all'
        Positions on the selected state's atom axis, retaining order and repetitions.
    skip_digestion : bool, default=False
        Skip digestion only for already validated arguments.

    Returns
    -------
    list of str or None, or None
        Assigned stereochemistry per atom; labels are not derived from
        coordinates or connectivity.
        An absent atom-property column returns None; a materialized column retains
        one nullable value per selected atom, including an empty list for no atoms.

    .. versionadded:: 1.0.0
    """
    from molsysmt.form import molsysmt_MolSys

    return molsysmt_MolSys.get_atom_stereochemistry_from_atom(
        item._query_view(), indices=indices, skip_digestion=True
    )


@arg_digest(form=form)
def get_formal_charge_from_system(item, skip_digestion=False):
    """Reading stored integer formal charges in elementary-charge units.

    Parameters
    ----------
    item : molsysmt.MolSysBuilder
        Collection with an unambiguous active or reference chemical state.
    skip_digestion : bool, default=False
        Skip digestion only for already validated arguments.

    Returns
    -------
    list of int or None, or None
        Formal charge per atom, in integer multiples of the elementary charge;
        not a partial charge or a summed system charge.
        An absent atom-property column returns None; a materialized column retains
        one nullable value per selected atom, including an empty list for no atoms.

    .. versionadded:: 1.0.0
    """
    from molsysmt.form import molsysmt_MolSys

    return molsysmt_MolSys.get_formal_charge_from_system(
        item._query_view(), skip_digestion=True
    )


@arg_digest(form=form)
def get_bond_id_from_bond(item, indices="all", skip_digestion=False):
    """Reading stored bond labels without interpreting them as positions.

    Parameters
    ----------
    item : molsysmt.MolSysBuilder
        Collection with an unambiguous active or reference chemical state.
    indices : 'all' or array-like of int, default='all'
        Positions on the selected state's bond axis, retaining order and repetitions.
    skip_digestion : bool, default=False
        Skip digestion only for already validated arguments.

    Returns
    -------
    list of str or None
        String labels in bond-row order; labels need not be unique and are not
        bond indices. Missing fields return one None per selected edge, or []
        for no edges.

    .. versionadded:: 1.0.0
    """
    from molsysmt.form import molsysmt_MolSys

    return molsysmt_MolSys.get_bond_id_from_bond(
        item._query_view(), indices=indices, skip_digestion=True
    )


@arg_digest(form=form)
def get_bond_order_from_bond(item, indices="all", skip_digestion=False):
    """Reading stored integer bond orders.

    Parameters
    ----------
    item : molsysmt.MolSysBuilder
        Collection with an unambiguous active or reference chemical state.
    indices : 'all' or array-like of int, default='all'
        Positions on the selected state's bond axis, retaining order and repetitions.
    skip_digestion : bool, default=False
        Skip digestion only for already validated arguments.

    Returns
    -------
    list of int or None
        Declared integer order per edge; unknown order is not replaced with a
        single bond. Missing fields return one None per selected edge, or [] for
        no edges.

    .. versionadded:: 1.0.0
    """
    from molsysmt.form import molsysmt_MolSys

    return molsysmt_MolSys.get_bond_order_from_bond(
        item._query_view(), indices=indices, skip_digestion=True
    )


@arg_digest(form=form)
def get_fractional_bond_order_from_bond(item, indices="all", skip_digestion=False):
    """Reading stored fractional bond orders.

    Parameters
    ----------
    item : molsysmt.MolSysBuilder
        Collection with an unambiguous active or reference chemical state.
    indices : 'all' or array-like of int, default='all'
        Positions on the selected state's bond axis, retaining order and repetitions.
    skip_digestion : bool, default=False
        Skip digestion only for already validated arguments.

    Returns
    -------
    list of float or None
        Declared dimensionless fractional order per edge; no electronic
        calculation is performed. Missing fields return one None per selected
        edge, or [] for no edges.

    .. versionadded:: 1.0.0
    """
    from molsysmt.form import molsysmt_MolSys

    return molsysmt_MolSys.get_fractional_bond_order_from_bond(
        item._query_view(), indices=indices, skip_digestion=True
    )


@arg_digest(form=form)
def get_bond_type_from_bond(item, indices="all", skip_digestion=False):
    """Reading stored chemical bond types.

    Parameters
    ----------
    item : molsysmt.MolSysBuilder
        Collection with an unambiguous active or reference chemical state.
    indices : 'all' or array-like of int, default='all'
        Positions on the selected state's bond axis, retaining order and repetitions.
    skip_digestion : bool, default=False
        Skip digestion only for already validated arguments.

    Returns
    -------
    list of str or None
        Declared covalent, dative or unknown type per edge; geometric proximity
        is not interpreted. Missing fields return one None per selected edge, or
        [] for no edges.

    .. versionadded:: 1.0.0
    """
    from molsysmt.form import molsysmt_MolSys

    return molsysmt_MolSys.get_bond_type_from_bond(
        item._query_view(), indices=indices, skip_digestion=True
    )


@arg_digest(form=form)
def get_bond_is_aromatic_from_bond(item, indices="all", skip_digestion=False):
    """Reading stored bond aromaticity assignments.

    Parameters
    ----------
    item : molsysmt.MolSysBuilder
        Collection with an unambiguous active or reference chemical state.
    indices : 'all' or array-like of int, default='all'
        Positions on the selected state's bond axis, retaining order and repetitions.
    skip_digestion : bool, default=False
        Skip digestion only for already validated arguments.

    Returns
    -------
    list of bool or None
        Declared aromaticity per edge; false remains distinct from an unknown
        assignment. Missing fields return one None per selected edge, or [] for
        no edges.

    .. versionadded:: 1.0.0
    """
    from molsysmt.form import molsysmt_MolSys

    return molsysmt_MolSys.get_bond_is_aromatic_from_bond(
        item._query_view(), indices=indices, skip_digestion=True
    )


@arg_digest(form=form)
def get_bond_is_conjugated_from_bond(item, indices="all", skip_digestion=False):
    """Reading stored bond conjugation assignments.

    Parameters
    ----------
    item : molsysmt.MolSysBuilder
        Collection with an unambiguous active or reference chemical state.
    indices : 'all' or array-like of int, default='all'
        Positions on the selected state's bond axis, retaining order and repetitions.
    skip_digestion : bool, default=False
        Skip digestion only for already validated arguments.

    Returns
    -------
    list of bool or None
        Declared conjugation per edge; no aromaticity or conjugation perception
        is performed. Missing fields return one None per selected edge, or []
        for no edges.

    .. versionadded:: 1.0.0
    """
    from molsysmt.form import molsysmt_MolSys

    return molsysmt_MolSys.get_bond_is_conjugated_from_bond(
        item._query_view(), indices=indices, skip_digestion=True
    )


@arg_digest(form=form)
def get_bond_stereochemistry_from_bond(item, indices="all", skip_digestion=False):
    """Reading stored bond stereochemistry labels.

    Parameters
    ----------
    item : molsysmt.MolSysBuilder
        Collection with an unambiguous active or reference chemical state.
    indices : 'all' or array-like of int, default='all'
        Positions on the selected state's bond axis, retaining order and repetitions.
    skip_digestion : bool, default=False
        Skip digestion only for already validated arguments.

    Returns
    -------
    list of str or None
        Assigned stereochemistry per edge; no coordinate-based stereochemistry
        is inferred. Missing fields return one None per selected edge, or [] for
        no edges.

    .. versionadded:: 1.0.0
    """
    from molsysmt.form import molsysmt_MolSys

    return molsysmt_MolSys.get_bond_stereochemistry_from_bond(
        item._query_view(), indices=indices, skip_digestion=True
    )


@arg_digest(form=form)
def get_bond_stereo_atom_indices_from_bond(item, indices="all", skip_digestion=False):
    """Reading stored atom references for bond stereochemistry.

    Parameters
    ----------
    item : molsysmt.MolSysBuilder
        Collection with an unambiguous active or reference chemical state.
    indices : 'all' or array-like of int, default='all'
        Positions on the selected state's bond axis, retaining order and repetitions.
    skip_digestion : bool, default=False
        Skip digestion only for already validated arguments.

    Returns
    -------
    list of list of int or None
        Two independently nullable atom indices per edge, in stored reference
        order; these are not atom IDs. Missing references retain two nullable
        positions per edge; no edges returns [].

    .. versionadded:: 1.0.0
    """
    from molsysmt.form import molsysmt_MolSys

    return molsysmt_MolSys.get_bond_stereo_atom_indices_from_bond(
        item._query_view(), indices=indices, skip_digestion=True
    )


@arg_digest(form=form)
def get_bond_donor_atom_index_from_bond(item, indices="all", skip_digestion=False):
    """Reading stored donor atom indices of directed bonds.

    Parameters
    ----------
    item : molsysmt.MolSysBuilder
        Collection with an unambiguous active or reference chemical state.
    indices : 'all' or array-like of int, default='all'
        Positions on the selected state's bond axis, retaining order and repetitions.
    skip_digestion : bool, default=False
        Skip digestion only for already validated arguments.

    Returns
    -------
    list of int or None
        Declared donor atom position per edge; undirected or unassigned edges
        remain missing. Missing fields return one None per selected edge, or []
        for no edges.

    .. versionadded:: 1.0.0
    """
    from molsysmt.form import molsysmt_MolSys

    return molsysmt_MolSys.get_bond_donor_atom_index_from_bond(
        item._query_view(), indices=indices, skip_digestion=True
    )


@arg_digest(form=form)
def get_bond_acceptor_atom_index_from_bond(item, indices="all", skip_digestion=False):
    """Reading stored acceptor atom indices of directed bonds.

    Parameters
    ----------
    item : molsysmt.MolSysBuilder
        Collection with an unambiguous active or reference chemical state.
    indices : 'all' or array-like of int, default='all'
        Positions on the selected state's bond axis, retaining order and repetitions.
    skip_digestion : bool, default=False
        Skip digestion only for already validated arguments.

    Returns
    -------
    list of int or None
        Declared acceptor atom position per edge; no direction is inferred from
        endpoint order. Missing fields return one None per selected edge, or []
        for no edges.

    .. versionadded:: 1.0.0
    """
    from molsysmt.form import molsysmt_MolSys

    return molsysmt_MolSys.get_bond_acceptor_atom_index_from_bond(
        item._query_view(), indices=indices, skip_digestion=True
    )


@arg_digest(form=form)
def get_bond_joins_components_from_bond(item, indices="all", skip_digestion=False):
    """Reading stored bond participation in component connectivity.

    Parameters
    ----------
    item : molsysmt.MolSysBuilder
        Collection with an unambiguous active or reference chemical state.
    indices : 'all' or array-like of int, default='all'
        Positions on the selected state's bond axis, retaining order and repetitions.
    skip_digestion : bool, default=False
        Skip digestion only for already validated arguments.

    Returns
    -------
    list of bool or None
        Declared participation flag per edge; no components are rebuilt or flags
        synthesized during reading. Missing fields return one None per selected
        edge, or [] for no edges.

    .. versionadded:: 1.0.0
    """
    from molsysmt.form import molsysmt_MolSys

    return molsysmt_MolSys.get_bond_joins_components_from_bond(
        item._query_view(), indices=indices, skip_digestion=True
    )


@arg_digest(form=form)
def get_bond_evidence_from_bond(item, indices="all", skip_digestion=False):
    """Reading stored evidence labels for chemical bonds.

    Parameters
    ----------
    item : molsysmt.MolSysBuilder
        Collection with an unambiguous active or reference chemical state.
    indices : 'all' or array-like of int, default='all'
        Positions on the selected state's bond axis, retaining order and repetitions.
    skip_digestion : bool, default=False
        Skip digestion only for already validated arguments.

    Returns
    -------
    list of str or None
        Original evidence declaration per edge; reading a value does not certify
        its scientific provenance. Missing fields return one None per selected
        edge, or [] for no edges.

    .. versionadded:: 1.0.0
    """
    from molsysmt.form import molsysmt_MolSys

    return molsysmt_MolSys.get_bond_evidence_from_bond(
        item._query_view(), indices=indices, skip_digestion=True
    )


@arg_digest(form=form)
def get_component_id_from_component(item, indices="all", skip_digestion=False):
    """Reading stored state-local component labels.

    Parameters
    ----------
    item : molsysmt.MolSysBuilder
        Collection with an unambiguous active or reference chemical state.
    indices : 'all' or array-like of int, default='all'
        Positions on the selected state's component axis, retaining order and
        repetitions.
    skip_digestion : bool, default=False
        Skip digestion only for already validated arguments.

    Returns
    -------
    list of str or None
        String component labels; they are not component indices and are not
        regenerated. Missing labels retain None.

    .. versionadded:: 1.0.0
    """
    from molsysmt.form import molsysmt_MolSys

    return molsysmt_MolSys.get_component_id_from_component(
        item._query_view(), indices=indices, skip_digestion=True
    )


@arg_digest(form=form)
def get_component_id_from_atom(item, indices="all", skip_digestion=False):
    """Reading stored state-local component labels.

    Parameters
    ----------
    item : molsysmt.MolSysBuilder
        Collection with an unambiguous active or reference chemical state.
    indices : 'all' or array-like of int, default='all'
        Positions on the selected state's atom axis, retaining order and repetitions.
    skip_digestion : bool, default=False
        Skip digestion only for already validated arguments.

    Returns
    -------
    list of str or None
        String component labels; they are not component indices and are not
        regenerated. Each atom receives its component label; unknown membership
        returns None.

    .. versionadded:: 1.0.0
    """
    from molsysmt.form import molsysmt_MolSys

    return molsysmt_MolSys.get_component_id_from_atom(
        item._query_view(), indices=indices, skip_digestion=True
    )


@arg_digest(form=form)
def get_component_name_from_component(item, indices="all", skip_digestion=False):
    """Reading stored state-local component names.

    Parameters
    ----------
    item : molsysmt.MolSysBuilder
        Collection with an unambiguous active or reference chemical state.
    indices : 'all' or array-like of int, default='all'
        Positions on the selected state's component axis, retaining order and
        repetitions.
    skip_digestion : bool, default=False
        Skip digestion only for already validated arguments.

    Returns
    -------
    list of str or None
        Assigned component names; no molecular identity or chemical name is
        inferred. Missing labels retain None.

    .. versionadded:: 1.0.0
    """
    from molsysmt.form import molsysmt_MolSys

    return molsysmt_MolSys.get_component_name_from_component(
        item._query_view(), indices=indices, skip_digestion=True
    )


@arg_digest(form=form)
def get_component_name_from_atom(item, indices="all", skip_digestion=False):
    """Reading stored state-local component names.

    Parameters
    ----------
    item : molsysmt.MolSysBuilder
        Collection with an unambiguous active or reference chemical state.
    indices : 'all' or array-like of int, default='all'
        Positions on the selected state's atom axis, retaining order and repetitions.
    skip_digestion : bool, default=False
        Skip digestion only for already validated arguments.

    Returns
    -------
    list of str or None
        Assigned component names; no molecular identity or chemical name is
        inferred. Each atom receives its component label; unknown membership
        returns None.

    .. versionadded:: 1.0.0
    """
    from molsysmt.form import molsysmt_MolSys

    return molsysmt_MolSys.get_component_name_from_atom(
        item._query_view(), indices=indices, skip_digestion=True
    )


@arg_digest(form=form)
def get_component_type_from_component(item, indices="all", skip_digestion=False):
    """Reading stored state-local component types.

    Parameters
    ----------
    item : molsysmt.MolSysBuilder
        Collection with an unambiguous active or reference chemical state.
    indices : 'all' or array-like of int, default='all'
        Positions on the selected state's component axis, retaining order and
        repetitions.
    skip_digestion : bool, default=False
        Skip digestion only for already validated arguments.

    Returns
    -------
    list of str or None
        Assigned component types; no chemical classification or component
        rebuilding is performed. Missing labels retain None.

    .. versionadded:: 1.0.0
    """
    from molsysmt.form import molsysmt_MolSys

    return molsysmt_MolSys.get_component_type_from_component(
        item._query_view(), indices=indices, skip_digestion=True
    )


@arg_digest(form=form)
def get_component_type_from_atom(item, indices="all", skip_digestion=False):
    """Reading stored state-local component types.

    Parameters
    ----------
    item : molsysmt.MolSysBuilder
        Collection with an unambiguous active or reference chemical state.
    indices : 'all' or array-like of int, default='all'
        Positions on the selected state's atom axis, retaining order and repetitions.
    skip_digestion : bool, default=False
        Skip digestion only for already validated arguments.

    Returns
    -------
    list of str or None
        Assigned component types; no chemical classification or component
        rebuilding is performed. Each atom receives its component label; unknown
        membership returns None.

    .. versionadded:: 1.0.0
    """
    from molsysmt.form import molsysmt_MolSys

    return molsysmt_MolSys.get_component_type_from_atom(
        item._query_view(), indices=indices, skip_digestion=True
    )


@arg_digest(form="molsysmt.MolSysBuilder")
def get_n_chemical_states_from_system(item, skip_digestion=False):
    """Getting the number of chemical states."""
    from molsysmt.form import molsysmt_MolSys

    return molsysmt_MolSys.get_n_chemical_states_from_system(
        item._query_view(), skip_digestion=True
    )


@arg_digest(form="molsysmt.MolSysBuilder")
def get_reference_chemical_state_index_from_system(item, skip_digestion=False):
    """Getting the reference chemical-state index."""
    from molsysmt.form import molsysmt_MolSys

    return molsysmt_MolSys.get_reference_chemical_state_index_from_system(
        item._query_view(), skip_digestion=True
    )


@arg_digest(form=form)
def get_n_components_from_system(item, skip_digestion=False):
    """Counting component rows in the selected chemical state.

    Parameters
    ----------
    item : molsysmt.MolSysBuilder
        Collection supplying state-local component inventory.
    skip_digestion : bool, default=False
        Skip digestion only for already validated arguments.

    Returns
    -------
    int
        Stored component count, including declared components without atoms.

    .. versionadded:: 1.0.0
    """
    from molsysmt.form import molsysmt_MolSys

    return molsysmt_MolSys.get_n_components_from_system(
        item._query_view(), skip_digestion=True
    )


@arg_digest(form=form)
def get_chemical_state_index_from_system(item, skip_digestion=False):
    """Listing every chemical-state position without changing the reference.

    Parameters
    ----------
    item : molsysmt.MolSysBuilder
        Ordered collection whose complete inventory is requested.
    skip_digestion : bool, default=False
        Skip digestion only for already validated arguments.

    Returns
    -------
    list of int
        All state indices, even when another attribute selects one state.

    .. versionadded:: 1.0.0
    """
    from molsysmt.form import molsysmt_MolSys

    return molsysmt_MolSys.get_chemical_state_index_from_system(
        item._query_view(), skip_digestion=True
    )


@arg_digest(form=form)
def get_chemical_state_id_from_system(item, skip_digestion=False):
    """Listing stored string labels for the complete chemical-state inventory.

    Parameters
    ----------
    item : molsysmt.MolSysBuilder
        Ordered collection whose labels are requested.
    skip_digestion : bool, default=False
        Skip digestion only for already validated arguments.

    Returns
    -------
    list of str or None
        One label per state, retaining missing labels and collection order.

    .. versionadded:: 1.0.0
    """
    from molsysmt.form import molsysmt_MolSys

    return molsysmt_MolSys.get_chemical_state_id_from_system(
        item._query_view(), skip_digestion=True
    )


@arg_digest(form=form)
def get_connectivity_completeness_from_system(item, skip_digestion=False):
    """Reading the selected state's connectivity declaration without inference.

    Parameters
    ----------
    item : molsysmt.MolSysBuilder
        Collection with a resolvable chemical state.
    skip_digestion : bool, default=False
        Skip digestion only for already validated arguments.

    Returns
    -------
    str
        'unavailable', 'partial' or 'complete' for that state, not all states.

    .. versionadded:: 1.0.0
    """
    from molsysmt.form import molsysmt_MolSys

    return molsysmt_MolSys.get_connectivity_completeness_from_system(
        item._query_view(), skip_digestion=True
    )


@arg_digest(form=form)
def get_component_completeness_from_system(item, skip_digestion=False):
    """Reading the selected state's component-completeness declaration.

    Parameters
    ----------
    item : molsysmt.MolSysBuilder
        Collection with a resolvable chemical state.
    skip_digestion : bool, default=False
        Skip digestion only for already validated arguments.

    Returns
    -------
    str
        'unavailable', 'partial' or 'complete', independently of connectivity.

    .. versionadded:: 1.0.0
    """
    from molsysmt.form import molsysmt_MolSys

    return molsysmt_MolSys.get_component_completeness_from_system(
        item._query_view(), skip_digestion=True
    )


@arg_digest(form=form)
def get_component_evidence_from_system(item, skip_digestion=False):
    """Reading the selected state's recorded component evidence.

    Parameters
    ----------
    item : molsysmt.MolSysBuilder
        Collection retaining the original component assignment evidence.
    skip_digestion : bool, default=False
        Skip digestion only for already validated arguments.

    Returns
    -------
    str
        Stored evidence label, without classifying or rebuilding components.

    .. versionadded:: 1.0.0
    """
    from molsysmt.form import molsysmt_MolSys

    return molsysmt_MolSys.get_component_evidence_from_system(
        item._query_view(), skip_digestion=True
    )


@arg_digest(form=form)
def get_n_atoms_from_atom(item, indices="all", skip_digestion=False):
    """Counting positions in an atom selection without requiring a state.

    Parameters
    ----------
    item : molsysmt.MolSysBuilder
        Collection declaring the shared atom-domain size.
    indices : str or list of int, default='all'
        Atom positions; repetitions contribute to the selected length.
    skip_digestion : bool, default=False
        Skip digestion only for already validated arguments.

    Returns
    -------
    int or None
        Selection length, or the complete atom-domain size for 'all'.

    .. versionadded:: 1.0.0
    """
    from molsysmt.form import molsysmt_MolSys

    return molsysmt_MolSys.get_n_atoms_from_atom(
        item._query_view(), indices=indices, skip_digestion=True
    )


@arg_digest(form=form)
def get_bond_index_from_bond(item, indices="all", skip_digestion=False):
    """Returning validated positions in the selected state's bond table.

    Parameters
    ----------
    item : molsysmt.MolSysBuilder
        Collection supplying the active chemical-state axis.
    indices : str or list of int, default='all'
        Bond positions in that state, not bond IDs or another state's positions.
    skip_digestion : bool, default=False
        Skip digestion only for already validated arguments.

    Returns
    -------
    list of int or None
        Ordered selected positions, including repetitions or an empty list.

    .. versionadded:: 1.0.0
    """
    from molsysmt.form import molsysmt_MolSys

    return molsysmt_MolSys.get_bond_index_from_bond(
        item._query_view(), indices=indices, skip_digestion=True
    )


@arg_digest(form=form)
def get_bond_index_from_system(item, skip_digestion=False):
    """Listing all stored bond positions in the selected chemical state.

    Parameters
    ----------
    item : molsysmt.MolSysBuilder
        Collection with an unambiguous active or reference state.
    skip_digestion : bool, default=False
        Skip digestion only for already validated arguments.

    Returns
    -------
    list of int
        Contiguous state-local positions; an edge-free table returns [].

    .. versionadded:: 1.0.0
    """
    from molsysmt.form import molsysmt_MolSys

    return molsysmt_MolSys.get_bond_index_from_system(
        item._query_view(), skip_digestion=True
    )


@arg_digest(form=form)
def get_component_index_from_component(item, indices="all", skip_digestion=False):
    """Returning validated positions in the selected component inventory.

    Parameters
    ----------
    item : molsysmt.MolSysBuilder
        Collection supplying the active state's component rows.
    indices : str or list of int, default='all'
        Component positions, preserving order and repetitions.
    skip_digestion : bool, default=False
        Skip digestion only for already validated arguments.

    Returns
    -------
    list of int or None
        State-local positions, independent of Topology's stable molecules.

    .. versionadded:: 1.0.0
    """
    from molsysmt.form import molsysmt_MolSys

    return molsysmt_MolSys.get_component_index_from_component(
        item._query_view(), indices=indices, skip_digestion=True
    )


@arg_digest(form=form)
def get_component_index_from_atom(item, indices="all", skip_digestion=False):
    """Projecting stored component membership onto selected atom positions.

    Parameters
    ----------
    item : molsysmt.MolSysBuilder
        Collection supplying the selected state's atom-aligned declarations.
    indices : str or list of int, default='all'
        Atom positions, preserving order and repetitions.
    skip_digestion : bool, default=False
        Skip digestion only for already validated arguments.

    Returns
    -------
    list of int or None
        One component index or missing value per atom; no graph inference runs.

    .. versionadded:: 1.0.0
    """
    from molsysmt.form import molsysmt_MolSys

    return molsysmt_MolSys.get_component_index_from_atom(
        item._query_view(), indices=indices, skip_digestion=True
    )


@arg_digest(form=form)
def get_n_components_from_atom(item, indices="all", skip_digestion=False):
    """Counting distinct declared components represented by selected atoms.

    Parameters
    ----------
    item : molsysmt.MolSysBuilder
        Collection supplying state-local membership and component inventory.
    indices : str or list of int, default='all'
        Atom positions. 'all' counts the full declared component inventory.
    skip_digestion : bool, default=False
        Skip digestion only for already validated arguments.

    Returns
    -------
    int or None
        Distinct known memberships for an explicit selection; missing links do
        not create components. A count does not certify completeness.

    .. versionadded:: 1.0.0
    """
    from molsysmt.form import molsysmt_MolSys

    return molsysmt_MolSys.get_n_components_from_atom(
        item._query_view(), indices=indices, skip_digestion=True
    )


@arg_digest(form=form)
def get_n_components_from_component(item, indices="all", skip_digestion=False):
    """Counting selected component positions without rebuilding their graph.

    Parameters
    ----------
    item : molsysmt.MolSysBuilder
        Collection supplying the active component inventory.
    indices : str or list of int, default='all'
        Component positions; repeated positions retain their multiplicity.
    skip_digestion : bool, default=False
        Skip digestion only for already validated arguments.

    Returns
    -------
    int or None
        Selected length, including zero for an empty selection.

    .. versionadded:: 1.0.0
    """
    from molsysmt.form import molsysmt_MolSys

    return molsysmt_MolSys.get_n_components_from_component(
        item._query_view(), indices=indices, skip_digestion=True
    )


@arg_digest(form=form)
def get_n_bonds_from_atom(item, indices="all", skip_digestion=False):
    """Counting stored incident edges separately for each selected atom.

    Parameters
    ----------
    item : molsysmt.MolSysBuilder
        Collection supplying the active state's stored edges.
    indices : str or list of int, default='all'
        Atom positions, including repetitions and atoms without bonds.
    skip_digestion : bool, default=False
        Skip digestion only for already validated arguments.

    Returns
    -------
    list of int or None
        One incident-edge count per atom, including edges to unselected atoms.

    .. versionadded:: 1.0.0
    """
    from molsysmt.form import molsysmt_MolSys

    return molsysmt_MolSys.get_n_bonds_from_atom(
        item._query_view(), indices=indices, skip_digestion=True
    )


@arg_digest(form=form)
def get_bond_index_from_atom(item, indices="all", skip_digestion=False):
    """Listing stored incident bond positions for each selected atom.

    Parameters
    ----------
    item : molsysmt.MolSysBuilder
        Collection supplying the active state's stored edges.
    indices : str or list of int, default='all'
        Atom positions; external endpoints are retained in incident lists.
    skip_digestion : bool, default=False
        Skip digestion only for already validated arguments.

    Returns
    -------
    list of list of int or None
        One ordered state-local bond list per atom; isolated atoms give [].

    .. versionadded:: 1.0.0
    """
    from molsysmt.form import molsysmt_MolSys

    return molsysmt_MolSys.get_bond_index_from_atom(
        item._query_view(), indices=indices, skip_digestion=True
    )


@arg_digest(form=form)
def get_n_atoms_from_component(item, indices="all", skip_digestion=False):
    """Counting atoms with declared membership in each selected component.

    Parameters
    ----------
    item : molsysmt.MolSysBuilder
        Collection supplying atom-aligned membership in the active state.
    indices : str or list of int, default='all'
        Component positions, including empty declared components.
    skip_digestion : bool, default=False
        Skip digestion only for already validated arguments.

    Returns
    -------
    list of int or None
        Atom count per component; atoms with unknown membership are excluded.

    .. versionadded:: 1.0.0
    """
    from molsysmt.form import molsysmt_MolSys

    return molsysmt_MolSys.get_n_atoms_from_component(
        item._query_view(), indices=indices, skip_digestion=True
    )


@arg_digest(form=form)
def get_atom_index_from_component(item, indices="all", skip_digestion=False):
    """Listing declared atom members of each selected component.

    Parameters
    ----------
    item : molsysmt.MolSysBuilder
        Collection supplying atom-aligned membership in the active state.
    indices : str or list of int, default='all'
        Component positions, preserving repeated and empty components.
    skip_digestion : bool, default=False
        Skip digestion only for already validated arguments.

    Returns
    -------
    list of list of int or None
        Ascending source atom positions per component, without topology context.

    .. versionadded:: 1.0.0
    """
    from molsysmt.form import molsysmt_MolSys

    return molsysmt_MolSys.get_atom_index_from_component(
        item._query_view(), indices=indices, skip_digestion=True
    )


@arg_digest(form=form)
def get_n_bonds_from_component(item, indices="all", skip_digestion=False):
    """Counting distinct stored edges incident on each selected component.

    Parameters
    ----------
    item : molsysmt.MolSysBuilder
        Collection supplying stored edges and declared component memberships.
    indices : str or list of int, default='all'
        Component positions. An internal edge contributes once, not twice.
    skip_digestion : bool, default=False
        Skip digestion only for already validated arguments.

    Returns
    -------
    list of int or None
        Incident counts, including cross-component edges at both known ends.

    .. versionadded:: 1.0.0
    """
    from molsysmt.form import molsysmt_MolSys

    return molsysmt_MolSys.get_n_bonds_from_component(
        item._query_view(), indices=indices, skip_digestion=True
    )


@arg_digest(form=form)
def get_bonded_atom_pairs_from_bond(item, indices="all", skip_digestion=False):
    """Reading stored bond participants from the selected chemical state.

    Parameters
    ----------
    item : molsysmt.MolSysBuilder
        Declared chemical-state provider; no stable hierarchy is required.
    indices : str or list of int, default='all'
        Ordered source positions. Atom selections restrict incident edges or,
        for inner relationships, edges with both endpoints selected.
    skip_digestion : bool, default=False
        Skip digestion only for already validated arguments.

    Returns
    -------
    list
        Source atom-index pairs, or sorted unique atoms for bonded_atoms.
        Empty stored connectivity returns an empty list without inference.

    .. versionadded:: 1.0.0
    """
    from molsysmt.form import molsysmt_MolSys

    return molsysmt_MolSys.get_bonded_atom_pairs_from_bond(
        item._query_view(), indices=indices, skip_digestion=True
    )


@arg_digest(form=form)
def get_bonded_atoms_from_bond(item, indices="all", skip_digestion=False):
    """Reading stored bond participants from the selected chemical state.

    Parameters
    ----------
    item : molsysmt.MolSysBuilder
        Declared chemical-state provider; no stable hierarchy is required.
    indices : str or list of int, default='all'
        Ordered source positions. Atom selections restrict incident edges or,
        for inner relationships, edges with both endpoints selected.
    skip_digestion : bool, default=False
        Skip digestion only for already validated arguments.

    Returns
    -------
    list
        Source atom-index pairs, or sorted unique atoms for bonded_atoms.
        Empty stored connectivity returns an empty list without inference.

    .. versionadded:: 1.0.0
    """
    from molsysmt.form import molsysmt_MolSys

    return molsysmt_MolSys.get_bonded_atoms_from_bond(
        item._query_view(), indices=indices, skip_digestion=True
    )


@arg_digest(form=form)
def get_bonded_atom_pairs_from_atom(item, indices="all", skip_digestion=False):
    """Reading stored bond participants from the selected chemical state.

    Parameters
    ----------
    item : molsysmt.MolSysBuilder
        Declared chemical-state provider; no stable hierarchy is required.
    indices : str or list of int, default='all'
        Ordered source positions. Atom selections restrict incident edges or,
        for inner relationships, edges with both endpoints selected.
    skip_digestion : bool, default=False
        Skip digestion only for already validated arguments.

    Returns
    -------
    list
        Source atom-index pairs, or sorted unique atoms for bonded_atoms.
        Empty stored connectivity returns an empty list without inference.

    .. versionadded:: 1.0.0
    """
    from molsysmt.form import molsysmt_MolSys

    return molsysmt_MolSys.get_bonded_atom_pairs_from_atom(
        item._query_view(), indices=indices, skip_digestion=True
    )


@arg_digest(form=form)
def get_inner_bonded_atom_pairs_from_atom(item, indices="all", skip_digestion=False):
    """Reading stored bond participants from the selected chemical state.

    Parameters
    ----------
    item : molsysmt.MolSysBuilder
        Declared chemical-state provider; no stable hierarchy is required.
    indices : str or list of int, default='all'
        Ordered source positions. Atom selections restrict incident edges or,
        for inner relationships, edges with both endpoints selected.
    skip_digestion : bool, default=False
        Skip digestion only for already validated arguments.

    Returns
    -------
    list
        Source atom-index pairs, or sorted unique atoms for bonded_atoms.
        Empty stored connectivity returns an empty list without inference.

    .. versionadded:: 1.0.0
    """
    from molsysmt.form import molsysmt_MolSys

    return molsysmt_MolSys.get_inner_bonded_atom_pairs_from_atom(
        item._query_view(), indices=indices, skip_digestion=True
    )


@arg_digest(form=form)
def get_inner_bonded_atom_pairs_from_system(item, skip_digestion=False):
    """Reading stored bond participants from the selected chemical state.

    Parameters
    ----------
    item : molsysmt.MolSysBuilder
        Declared chemical-state provider; no stable hierarchy is required.
    skip_digestion : bool, default=False
        Skip digestion only for already validated arguments.

    Returns
    -------
    list
        Source atom-index pairs, or sorted unique atoms for bonded_atoms.
        Empty stored connectivity returns an empty list without inference.

    .. versionadded:: 1.0.0
    """
    from molsysmt.form import molsysmt_MolSys

    return molsysmt_MolSys.get_inner_bonded_atom_pairs_from_system(
        item._query_view(), skip_digestion=True
    )


_mixed_module = importlib.import_module(
    "molsysmt.form.molsysmt_MolSys.get_topological_attributes"
)
for _name, _target in vars(_mixed_module).items():
    if _name.startswith(
        ("get_inner_bond_index_", "get_inner_bonded_atoms_", "get_n_inner_bonds_")
    ) and callable(_target):
        globals()[_name] = make_delegated_getter(_name, _target, "_query_view")


# Parent incidence requires stable membership and state-local edges together.
# Preserve any more specific builder getter already provided above.
for _element in sorted(_BOND_PARENTS):
    for _field in sorted(_BOND_FIELDS):
        _name = f"get_{_field}_from_{_element}"
        if _name not in globals():
            _target = getattr(_mixed_module, _name)
            globals()[_name] = make_delegated_getter(_name, _target, "_query_view")


# Cross-domain queries borrow the current domains without finalizing pending edits.
_parents = ("group", "molecule", "entity", "chain")
_mixed_fields = {
    "atom": ("bonded_atoms",),
    "system": ("bonded_atoms",),
    "component": (
        "atom_id",
        "atom_name",
        "atom_type",
        *(
            f"{parent}_{field}"
            for parent in _parents
            for field in ("index", "id", "name", "type")
        ),
        "n_groups",
        "n_molecules",
        "n_entities",
        "n_chains",
        *(f"n_{kind}" for kind in (*GROUP_TYPES, *MOLECULE_TYPES)),
    ),
}
for _element in _parents:
    _mixed_fields[_element] = (
        "component_index",
        "component_id",
        "component_name",
        "component_type",
        "n_components",
    )
for _element, _fields in _mixed_fields.items():
    for _field in _fields:
        _name = f"get_{_field}_from_{_element}"
        globals()[_name] = make_delegated_getter(
            _name, getattr(_mixed_module, _name), "_query_view"
        )


__all__ = [name for name in globals() if name.startswith("get_")]
