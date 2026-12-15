import types

from molsysmt._private.argdigest import arg_digest

form = "mdtraj.Trajectory"

## From atom


@arg_digest(form=form)
def get_formal_charge_from_atom(item, indices="all", skip_digestion=False):
    """Reading formal charges from the current topology.

    Parameters
    ----------
    item : molecular system
        Source mdtraj.Trajectory object.
    indices : list of int or 'all', default='all'
        Source atom positions in the requested order.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    list
        Integer charges in elementary charge units, with None for unknown atoms.

    .. versionadded:: 1.0.0
    """
    from ..mdtraj_Topology import get_topological_attributes as _topology

    return _topology.get_formal_charge_from_atom(
        item.topology, indices=indices, skip_digestion=True
    )


@arg_digest(form=form)
def get_formal_charge_from_system(item, skip_digestion=False):
    """Reading formal charges from the current topology.

    Parameters
    ----------
    item : molecular system
        Source mdtraj.Trajectory object.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    list
        Integer charges in elementary charge units, with None for unknown atoms.

    .. versionadded:: 1.0.0
    """
    from ..mdtraj_Topology import get_topological_attributes as _topology

    return _topology.get_formal_charge_from_system(item.topology, skip_digestion=True)


@arg_digest(form=form)
def get_bond_is_aromatic_from_bond(item, indices="all", skip_digestion=False):
    """Reading aromatic flags from the stored bond labels.

    Parameters
    ----------
    item : molecular system
        Source mdtraj.Trajectory object.
    indices : list of int or 'all', default='all'
        Source bond positions in the requested order.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    list
        Aromatic flags in source order, with None for unlabelled bonds.

    .. versionadded:: 1.0.0
    """
    from ..mdtraj_Topology import get_topological_attributes as _topology

    return _topology.get_bond_is_aromatic_from_bond(
        item.topology, indices=indices, skip_digestion=True
    )


@arg_digest(form=form)
def get_atom_id_from_atom(item, indices="all", skip_digestion=False):
    """
    Getting atom id from atom in form mdtraj.Trajectory.


    Parameters
    ----------
    item : molecular system
        Argument item.
    indices : object, default='all'
        Argument indices.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    object
        Resulting object in object form.


    .. versionadded:: 1.0.0
    """
    from molsysmt.form.mdtraj_Topology.get_topological_attributes import (
        get_atom_id_from_atom as aux_get,
    )
    from molsysmt.form.mdtraj_Trajectory.to_mdtraj_Topology import to_mdtraj_Topology

    tmp_item = to_mdtraj_Topology(item, skip_digestion=True)
    return aux_get(tmp_item, indices=indices, skip_digestion=True)


@arg_digest(form=form)
def get_atom_name_from_atom(item, indices="all", skip_digestion=False):
    """
    Getting atom name from atom in form mdtraj.Trajectory.


    Parameters
    ----------
    item : molecular system
        Argument item.
    indices : object, default='all'
        Argument indices.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    object
        Resulting object in object form.


    .. versionadded:: 1.0.0
    """
    from molsysmt.form.mdtraj_Topology.get_topological_attributes import (
        get_atom_name_from_atom as aux_get,
    )
    from molsysmt.form.mdtraj_Trajectory.to_mdtraj_Topology import to_mdtraj_Topology

    tmp_item = to_mdtraj_Topology(item, skip_digestion=True)
    return aux_get(tmp_item, indices=indices, skip_digestion=True)


@arg_digest(form=form)
def get_atom_type_from_atom(item, indices="all", skip_digestion=False):
    """
    Getting atom type from atom in form mdtraj.Trajectory.


    Parameters
    ----------
    item : molecular system
        Argument item.
    indices : object, default='all'
        Argument indices.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    object
        Resulting object in object form.


    .. versionadded:: 1.0.0
    """
    from molsysmt.form.mdtraj_Topology.get_topological_attributes import (
        get_atom_type_from_atom as aux_get,
    )
    from molsysmt.form.mdtraj_Trajectory.to_mdtraj_Topology import to_mdtraj_Topology

    tmp_item = to_mdtraj_Topology(item, skip_digestion=True)
    return aux_get(tmp_item, indices=indices, skip_digestion=True)


@arg_digest(form=form)
def get_group_index_from_atom(item, indices="all", skip_digestion=False):
    """
    Getting group index from atom in form mdtraj.Trajectory.


    Parameters
    ----------
    item : molecular system
        Argument item.
    indices : object, default='all'
        Argument indices.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    object
        Resulting object in object form.


    .. versionadded:: 1.0.0
    """
    from molsysmt.form.mdtraj_Topology.get_topological_attributes import (
        get_group_index_from_atom as aux_get,
    )
    from molsysmt.form.mdtraj_Trajectory.to_mdtraj_Topology import to_mdtraj_Topology

    tmp_item = to_mdtraj_Topology(item, skip_digestion=True)
    return aux_get(tmp_item, indices=indices, skip_digestion=True)


@arg_digest(form=form)
def get_component_index_from_atom(item, indices="all", skip_digestion=False):
    """
    Getting component index from atom in form mdtraj.Trajectory.


    Parameters
    ----------
    item : molecular system
        Argument item.
    indices : object, default='all'
        Argument indices.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    object
        Resulting object in object form.


    .. versionadded:: 1.0.0
    """
    from molsysmt.form.mdtraj_Topology.get_topological_attributes import (
        get_component_index_from_atom as aux_get,
    )
    from molsysmt.form.mdtraj_Trajectory.to_mdtraj_Topology import to_mdtraj_Topology

    tmp_item = to_mdtraj_Topology(item, skip_digestion=True)
    return aux_get(tmp_item, indices=indices, skip_digestion=True)


@arg_digest(form=form)
def get_chain_index_from_atom(item, indices="all", skip_digestion=False):
    """
    Getting chain index from atom in form mdtraj.Trajectory.


    Parameters
    ----------
    item : molecular system
        Argument item.
    indices : object, default='all'
        Argument indices.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    object
        Resulting object in object form.


    .. versionadded:: 1.0.0
    """
    from molsysmt.form.mdtraj_Topology.get_topological_attributes import (
        get_chain_index_from_atom as aux_get,
    )
    from molsysmt.form.mdtraj_Trajectory.to_mdtraj_Topology import to_mdtraj_Topology

    tmp_item = to_mdtraj_Topology(item, skip_digestion=True)
    return aux_get(tmp_item, indices=indices, skip_digestion=True)


@arg_digest(form=form)
def get_molecule_index_from_atom(item, indices="all", skip_digestion=False):
    """
    Getting molecule index from atom in form mdtraj.Trajectory.


    Parameters
    ----------
    item : molecular system
        Argument item.
    indices : object, default='all'
        Argument indices.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    object
        Resulting object in object form.


    .. versionadded:: 1.0.0
    """
    from molsysmt.form.mdtraj_Topology.get_topological_attributes import (
        get_molecule_index_from_atom as aux_get,
    )
    from molsysmt.form.mdtraj_Trajectory.to_mdtraj_Topology import to_mdtraj_Topology

    tmp_item = to_mdtraj_Topology(item, skip_digestion=True)
    return aux_get(tmp_item, indices=indices, skip_digestion=True)


@arg_digest(form=form)
def get_entity_index_from_atom(item, indices="all", skip_digestion=False):
    """
    Getting entity index from atom in form mdtraj.Trajectory.


    Parameters
    ----------
    item : molecular system
        Argument item.
    indices : object, default='all'
        Argument indices.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    object
        Resulting object in object form.


    .. versionadded:: 1.0.0
    """
    from molsysmt.form.mdtraj_Topology.get_topological_attributes import (
        get_entity_index_from_atom as aux_get,
    )
    from molsysmt.form.mdtraj_Trajectory.to_mdtraj_Topology import to_mdtraj_Topology

    tmp_item = to_mdtraj_Topology(item, skip_digestion=True)
    return aux_get(tmp_item, indices=indices, skip_digestion=True)


@arg_digest(form=form)
def get_inner_bonded_atoms_from_atom(item, indices="all", skip_digestion=False):
    """
    Getting inner bonded atoms from atom in form mdtraj.Trajectory.


    Parameters
    ----------
    item : molecular system
        Argument item.
    indices : object, default='all'
        Argument indices.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    object
        Resulting object in object form.


    .. versionadded:: 1.0.0
    """
    from molsysmt.form.mdtraj_Topology.get_topological_attributes import (
        get_inner_bonded_atoms_from_atom as aux_get,
    )
    from molsysmt.form.mdtraj_Trajectory.to_mdtraj_Topology import to_mdtraj_Topology

    tmp_item = to_mdtraj_Topology(item, skip_digestion=True)
    return aux_get(tmp_item, indices=indices, skip_digestion=True)


@arg_digest(form=form)
def get_n_inner_bonds_from_atom(item, indices="all", skip_digestion=False):
    """
    Getting n inner bonds from atom in form mdtraj.Trajectory.


    Parameters
    ----------
    item : molecular system
        Argument item.
    indices : object, default='all'
        Argument indices.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    object
        Resulting object in object form.


    .. versionadded:: 1.0.0
    """
    from molsysmt.form.mdtraj_Topology.get_topological_attributes import (
        get_n_inner_bonds_from_atom as aux_get,
    )
    from molsysmt.form.mdtraj_Trajectory.to_mdtraj_Topology import to_mdtraj_Topology

    tmp_item = to_mdtraj_Topology(item, skip_digestion=True)
    return aux_get(tmp_item, indices=indices, skip_digestion=True)


## From system


@arg_digest(form=form)
def get_n_atoms_from_system(item, skip_digestion=False):
    """
    Getting n atoms from system in form mdtraj.Trajectory.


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
    from molsysmt.form.mdtraj_Topology.get_topological_attributes import (
        get_n_atoms_from_system as aux_get,
    )
    from molsysmt.form.mdtraj_Trajectory.to_mdtraj_Topology import to_mdtraj_Topology

    tmp_item = to_mdtraj_Topology(item, skip_digestion=True)
    return aux_get(tmp_item, skip_digestion=True)


@arg_digest(form=form)
def get_n_groups_from_system(item, skip_digestion=False):
    """
    Getting n groups from system in form mdtraj.Trajectory.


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
    from molsysmt.form.mdtraj_Topology.get_topological_attributes import (
        get_n_groups_from_system as aux_get,
    )
    from molsysmt.form.mdtraj_Trajectory.to_mdtraj_Topology import to_mdtraj_Topology

    tmp_item = to_mdtraj_Topology(item, skip_digestion=True)
    return aux_get(tmp_item, skip_digestion=True)


@arg_digest(form=form)
def get_n_components_from_system(item, skip_digestion=False):
    """
    Getting n components from system in form mdtraj.Trajectory.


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
    from molsysmt.form.mdtraj_Topology.get_topological_attributes import (
        get_n_components_from_system as aux_get,
    )
    from molsysmt.form.mdtraj_Trajectory.to_mdtraj_Topology import to_mdtraj_Topology

    tmp_item = to_mdtraj_Topology(item, skip_digestion=True)
    return aux_get(tmp_item, skip_digestion=True)


@arg_digest(form=form)
def get_n_chains_from_system(item, skip_digestion=False):
    """
    Getting n chains from system in form mdtraj.Trajectory.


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
    from molsysmt.form.mdtraj_Topology.get_topological_attributes import (
        get_n_chains_from_system as aux_get,
    )
    from molsysmt.form.mdtraj_Trajectory.to_mdtraj_Topology import to_mdtraj_Topology

    tmp_item = to_mdtraj_Topology(item, skip_digestion=True)
    return aux_get(tmp_item, skip_digestion=True)


@arg_digest(form=form)
def get_n_molecules_from_system(item, skip_digestion=False):
    """
    Getting n molecules from system in form mdtraj.Trajectory.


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
    from molsysmt.form.mdtraj_Topology.get_topological_attributes import (
        get_n_molecules_from_system as aux_get,
    )
    from molsysmt.form.mdtraj_Trajectory.to_mdtraj_Topology import to_mdtraj_Topology

    tmp_item = to_mdtraj_Topology(item, skip_digestion=True)
    return aux_get(tmp_item, skip_digestion=True)


@arg_digest(form=form)
def get_n_entities_from_system(item, skip_digestion=False):
    """
    Getting n entities from system in form mdtraj.Trajectory.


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
    from molsysmt.form.mdtraj_Topology.get_topological_attributes import (
        get_n_entities_from_system as aux_get,
    )
    from molsysmt.form.mdtraj_Trajectory.to_mdtraj_Topology import to_mdtraj_Topology

    tmp_item = to_mdtraj_Topology(item, skip_digestion=True)
    return aux_get(tmp_item, skip_digestion=True)


@arg_digest(form=form)
def get_n_bonds_from_system(item, skip_digestion=False):
    """
    Getting n bonds from system in form mdtraj.Trajectory.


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
    from molsysmt.form.mdtraj_Topology.get_topological_attributes import (
        get_n_bonds_from_system as aux_get,
    )
    from molsysmt.form.mdtraj_Trajectory.to_mdtraj_Topology import to_mdtraj_Topology

    tmp_item = to_mdtraj_Topology(item, skip_digestion=True)
    return aux_get(tmp_item, skip_digestion=True)


# List of functions to be imported
__all__ = [
    name
    for name, obj in globals().items()
    if isinstance(obj, types.FunctionType) and name.startswith("get_")
]
