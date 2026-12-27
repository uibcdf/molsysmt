import types

import numpy as np
import pandas as pd
from networkx import Graph

from molsysmt._private.argdigest import arg_digest
from molsysmt._private.variables import is_all
from molsysmt.form._bond_projection import atom_bond_indices as _atom_bond_indices
from molsysmt.form._bond_projection import atom_neighbors as _atom_neighbors
from molsysmt.form._bond_projection import engine_members as _engine_members
from molsysmt.form._bond_projection import read_one as _read_parent_bond

form = "openmm.Topology"


## From atom


@arg_digest(form=form)
def get_formal_charge_from_atom(item, indices="all", skip_digestion=False):
    """Reading formal charges from the current topology.

    Parameters
    ----------
    item : molecular system
        Source openmm.Topology object.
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
    from .._engine_bonds import formal_charges

    return formal_charges(item, indices)


@arg_digest(form=form)
def get_formal_charge_from_system(item, skip_digestion=False):
    """Reading formal charges from the current topology.

    Parameters
    ----------
    item : molecular system
        Source openmm.Topology object.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    list
        Integer charges in elementary charge units, with None for unknown atoms.

    .. versionadded:: 1.0.0
    """
    return get_formal_charge_from_atom(item, skip_digestion=True)


@arg_digest(form=form)
def get_bond_is_aromatic_from_bond(item, indices="all", skip_digestion=False):
    """Reading aromatic flags from the stored bond labels.

    Parameters
    ----------
    item : molecular system
        Source openmm.Topology object.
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
    from .._engine_bonds import aromatic_label

    labels = get_bond_type_from_bond(item, indices=indices, skip_digestion=True)
    return [aromatic_label(label) for label in labels]


@arg_digest(form=form)
def get_atom_index_from_atom(item, indices="all", skip_digestion=False):
    """
    Getting atom index from atom in form openmm.Topology.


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
    if is_all(indices):
        n_aux = get_n_atoms_from_system(item, skip_digestion=True)
        output = list(range(n_aux))
    else:
        output = indices

    return output


@arg_digest(form=form)
def get_atom_id_from_atom(item, indices="all", skip_digestion=False):
    """
    Getting atom id from atom in form openmm.Topology.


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
    tmp_indices = get_atom_index_from_atom(item, indices=indices, skip_digestion=True)
    atom = list(item.atoms())
    output = [str(atom[ii].id) for ii in tmp_indices]
    del atom

    return output


@arg_digest(form=form)
def get_atom_name_from_atom(item, indices="all", skip_digestion=False):
    """
    Getting atom name from atom in form openmm.Topology.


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
    tmp_indices = get_atom_index_from_atom(item, indices=indices, skip_digestion=True)
    atom = list(item.atoms())
    output = [atom[ii].name for ii in tmp_indices]
    del atom

    return output


@arg_digest(form=form)
def get_atom_type_from_atom(item, indices="all", skip_digestion=False):
    """
    Getting atom type from atom in form openmm.Topology.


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
    tmp_indices = get_atom_index_from_atom(item, indices=indices, skip_digestion=True)
    atom = list(item.atoms())
    output = [atom[ii].element.symbol for ii in tmp_indices]
    del atom

    return output


@arg_digest(form=form)
def get_group_index_from_atom(item, indices="all", skip_digestion=False):
    """
    Getting group index from atom in form openmm.Topology.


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
    tmp_indices = get_atom_index_from_atom(item, indices=indices, skip_digestion=True)
    atom = list(item.atoms())
    output = [atom[ii].residue.index for ii in tmp_indices]
    del atom

    return output


@arg_digest(form=form)
def get_group_id_from_atom(item, indices="all", skip_digestion=False):
    """
    Getting group id from atom in form openmm.Topology.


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
    aux_indices = get_group_index_from_atom(item, indices=indices, skip_digestion=True)
    aux_unique_indices, aux_new_indices = np.unique(aux_indices, return_inverse=True)
    aux_vals = get_group_id_from_group(
        item, indices=aux_unique_indices, skip_digestion=True
    )
    output = np.array(aux_vals)[aux_new_indices]

    del aux_indices, aux_unique_indices, aux_vals, aux_new_indices

    return output.tolist()


@arg_digest(form=form)
def get_group_name_from_atom(item, indices="all", skip_digestion=False):
    """
    Getting group name from atom in form openmm.Topology.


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
    aux_indices = get_group_index_from_atom(item, indices=indices, skip_digestion=True)
    aux_unique_indices, aux_new_indices = np.unique(aux_indices, return_inverse=True)
    aux_vals = get_group_name_from_group(
        item, indices=aux_unique_indices, skip_digestion=True
    )
    output = np.array(aux_vals)[aux_new_indices]

    del aux_indices, aux_unique_indices, aux_vals, aux_new_indices

    return output.tolist()


@arg_digest(form=form)
def get_group_type_from_atom(item, indices="all", skip_digestion=False):
    """
    Getting group type from atom in form openmm.Topology.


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
    aux_indices = get_group_index_from_atom(item, indices=indices, skip_digestion=True)
    aux_unique_indices, aux_new_indices = np.unique(aux_indices, return_inverse=True)
    aux_vals = get_group_type_from_group(
        item, indices=aux_unique_indices, skip_digestion=True
    )
    output = np.array(aux_vals)[aux_new_indices]

    del aux_indices, aux_unique_indices, aux_vals, aux_new_indices

    return output.tolist()


@arg_digest(form=form)
def get_component_index_from_atom(item, indices="all", skip_digestion=False):
    """
    Getting component index from atom in form openmm.Topology.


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
    if get_n_atoms_from_system(item, skip_digestion=True) == 0:
        return []

    from molsysmt.element.component import get_component_index as _get

    output = _get(
        item,
        element="atom",
        selection=indices,
        redefine_indices=True,
        skip_digestion=True,
    )

    return output


@arg_digest(form=form)
def get_component_id_from_atom(item, indices="all", skip_digestion=False):
    """
    Getting component id from atom in form openmm.Topology.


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
    aux_indices = get_component_index_from_atom(
        item, indices=indices, skip_digestion=True
    )
    aux_unique_indices, aux_new_indices = np.unique(aux_indices, return_inverse=True)
    aux_vals = get_component_id_from_component(
        item, indices=aux_unique_indices, skip_digestion=True
    )
    output = np.array(aux_vals)[aux_new_indices]

    del aux_indices, aux_unique_indices, aux_vals, aux_new_indices

    return output.tolist()


@arg_digest(form=form)
def get_component_name_from_atom(item, indices="all", skip_digestion=False):
    """
    Getting component name from atom in form openmm.Topology.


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
    aux_indices = get_component_index_from_atom(
        item, indices=indices, skip_digestion=True
    )
    aux_unique_indices, aux_new_indices = np.unique(aux_indices, return_inverse=True)
    aux_vals = get_component_name_from_component(
        item, indices=aux_unique_indices, skip_digestion=True
    )
    output = np.array(aux_vals)[aux_new_indices]

    del aux_indices, aux_unique_indices, aux_vals, aux_new_indices

    return output.tolist()


@arg_digest(form=form)
def get_component_type_from_atom(item, indices="all", skip_digestion=False):
    """
    Getting component type from atom in form openmm.Topology.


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
    aux_indices = get_component_index_from_atom(
        item, indices=indices, skip_digestion=True
    )
    aux_unique_indices, aux_new_indices = np.unique(aux_indices, return_inverse=True)
    aux_vals = get_component_type_from_component(
        item, indices=aux_unique_indices, skip_digestion=True
    )
    output = np.array(aux_vals)[aux_new_indices]

    del aux_indices, aux_unique_indices, aux_vals, aux_new_indices

    return output.tolist()


@arg_digest(form=form)
def get_molecule_index_from_atom(item, indices="all", skip_digestion=False):
    """
    Getting molecule index from atom in form openmm.Topology.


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
    if get_n_atoms_from_system(item, skip_digestion=True) == 0:
        return []

    output = get_component_index_from_atom(item, indices=indices, skip_digestion=True)

    return output


@arg_digest(form=form)
def get_molecule_id_from_atom(item, indices="all", skip_digestion=False):
    """
    Getting molecule id from atom in form openmm.Topology.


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
    aux_indices = get_molecule_index_from_atom(
        item, indices=indices, skip_digestion=True
    )
    aux_unique_indices, aux_new_indices = np.unique(aux_indices, return_inverse=True)
    aux_vals = get_molecule_id_from_molecule(
        item, indices=aux_unique_indices, skip_digestion=True
    )
    output = np.array(aux_vals)[aux_new_indices]

    del aux_indices, aux_unique_indices, aux_vals, aux_new_indices

    return output.tolist()


@arg_digest(form=form)
def get_molecule_name_from_atom(item, indices="all", skip_digestion=False):
    """
    Getting molecule name from atom in form openmm.Topology.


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
    aux_indices = get_molecule_index_from_atom(
        item, indices=indices, skip_digestion=True
    )
    aux_unique_indices, aux_new_indices = np.unique(aux_indices, return_inverse=True)
    aux_vals = get_molecule_name_from_molecule(
        item, indices=aux_unique_indices, skip_digestion=True
    )
    output = np.array(aux_vals)[aux_new_indices]

    del aux_indices, aux_unique_indices, aux_vals, aux_new_indices

    return output.tolist()


@arg_digest(form=form)
def get_molecule_type_from_atom(item, indices="all", skip_digestion=False):
    """
    Getting molecule type from atom in form openmm.Topology.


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
    aux_indices = get_molecule_index_from_atom(
        item, indices=indices, skip_digestion=True
    )
    aux_unique_indices, aux_new_indices = np.unique(aux_indices, return_inverse=True)
    aux_vals = get_molecule_type_from_molecule(
        item, indices=aux_unique_indices, skip_digestion=True
    )
    output = np.array(aux_vals)[aux_new_indices]

    del aux_indices, aux_unique_indices, aux_vals, aux_new_indices

    return output.tolist()


@arg_digest(form=form)
def get_entity_index_from_atom(item, indices="all", skip_digestion=False):
    """
    Getting entity index from atom in form openmm.Topology.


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
    if get_n_atoms_from_system(item, skip_digestion=True) == 0:
        return []

    from molsysmt.element.entity import get_entity_index as _get

    return _get(
        item,
        element="atom",
        selection=indices,
        redefine_indices=True,
        skip_digestion=True,
    )


@arg_digest(form=form)
def get_entity_id_from_atom(item, indices="all", skip_digestion=False):
    """
    Getting entity id from atom in form openmm.Topology.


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
    aux_indices = get_entity_index_from_atom(item, indices=indices, skip_digestion=True)
    aux_unique_indices, aux_new_indices = np.unique(aux_indices, return_inverse=True)
    aux_vals = get_entity_id_from_entity(
        item, indices=aux_unique_indices, skip_digestion=True
    )
    output = np.array(aux_vals)[aux_new_indices]

    del aux_indices, aux_unique_indices, aux_vals, aux_new_indices

    return output.tolist()


@arg_digest(form=form)
def get_entity_name_from_atom(item, indices="all", skip_digestion=False):
    """
    Getting entity name from atom in form openmm.Topology.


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
    aux_indices = get_entity_index_from_atom(item, indices=indices, skip_digestion=True)
    aux_unique_indices, aux_new_indices = np.unique(aux_indices, return_inverse=True)
    aux_vals = get_entity_name_from_entity(
        item, indices=aux_unique_indices, skip_digestion=True
    )
    output = np.array(aux_vals)[aux_new_indices]

    del aux_indices, aux_unique_indices, aux_vals, aux_new_indices

    return output.tolist()


@arg_digest(form=form)
def get_entity_type_from_atom(item, indices="all", skip_digestion=False):
    """
    Getting entity type from atom in form openmm.Topology.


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
    aux_indices = get_entity_index_from_atom(item, indices=indices, skip_digestion=True)
    aux_unique_indices, aux_new_indices = np.unique(aux_indices, return_inverse=True)
    aux_vals = get_entity_type_from_entity(
        item, indices=aux_unique_indices, skip_digestion=True
    )
    output = np.array(aux_vals)[aux_new_indices]

    del aux_indices, aux_unique_indices, aux_vals, aux_new_indices

    return output.tolist()


@arg_digest(form=form)
def get_chain_index_from_atom(item, indices="all", skip_digestion=False):
    """
    Getting chain index from atom in form openmm.Topology.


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
    tmp_indices = get_atom_index_from_atom(item, indices=indices, skip_digestion=True)
    atom = list(item.atoms())
    output = [atom[ii].residue.chain.index for ii in tmp_indices]
    del atom

    return output


@arg_digest(form=form)
def get_chain_id_from_atom(item, indices="all", skip_digestion=False):
    """
    Getting chain id from atom in form openmm.Topology.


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
    aux_indices = get_chain_index_from_atom(item, indices=indices, skip_digestion=True)
    aux_unique_indices, aux_new_indices = np.unique(aux_indices, return_inverse=True)
    aux_vals = get_chain_id_from_chain(
        item, indices=aux_unique_indices, skip_digestion=True
    )
    output = np.array(aux_vals)[aux_new_indices]

    del aux_indices, aux_unique_indices, aux_vals, aux_new_indices

    return output.tolist()


@arg_digest(form=form)
def get_chain_name_from_atom(item, indices="all", skip_digestion=False):
    """
    Getting chain name from atom in form openmm.Topology.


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
    return None


@arg_digest(form=form)
def get_chain_type_from_atom(item, indices="all", skip_digestion=False):
    """
    Getting chain type from atom in form openmm.Topology.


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
    aux_indices = get_chain_index_from_atom(item, indices=indices, skip_digestion=True)
    aux_unique_indices, aux_new_indices = np.unique(aux_indices, return_inverse=True)
    aux_vals = get_chain_type_from_chain(
        item, indices=aux_unique_indices, skip_digestion=True
    )
    output = np.array(aux_vals)[aux_new_indices]

    del aux_indices, aux_unique_indices, aux_vals, aux_new_indices

    return output.tolist()


@arg_digest(form=form)
def get_bond_index_from_atom(item, indices="all", skip_digestion=False):
    """
    Getting bond index from atom in form openmm.Topology.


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
    selected = get_atom_index_from_atom(item, indices=indices, skip_digestion=True)
    pairs = get_bonded_atom_pairs_from_bond(item, skip_digestion=True)
    return _atom_bond_indices(pairs, selected, internal=False)


@arg_digest(form=form)
def get_bond_type_from_atom(item, indices="all", skip_digestion=False):
    """
    Getting bond type from atom in form openmm.Topology.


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
    rows = get_bond_index_from_atom(item, indices=indices, skip_digestion=True)
    values = get_bond_type_from_bond(item, skip_digestion=True)
    return [[values[i] for i in row] for row in rows]


@arg_digest(form=form)
def get_bond_order_from_atom(item, indices="all", skip_digestion=False):
    """
    Getting bond order from atom in form openmm.Topology.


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
    rows = get_bond_index_from_atom(item, indices=indices, skip_digestion=True)
    values = get_bond_order_from_bond(item, skip_digestion=True)
    return [[values[i] for i in row] for row in rows]


@arg_digest(form=form)
def get_bonded_atoms_from_atom(item, indices="all", skip_digestion=False):
    """
    Getting bonded atoms from atom in form openmm.Topology.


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
    selected = get_atom_index_from_atom(item, indices=indices, skip_digestion=True)
    pairs = get_bonded_atom_pairs_from_bond(item, skip_digestion=True)
    return _atom_neighbors(pairs, selected, internal=False)


@arg_digest(form=form)
def get_bonded_atom_pairs_from_atom(item, indices="all", skip_digestion=False):
    """
    Getting bonded atom pairs from atom in form openmm.Topology.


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
    pairs = get_bonded_atom_pairs_from_bond(item, skip_digestion=True)
    if is_all(indices):
        return pairs
    selected = set(indices)
    return [pair for pair in pairs if pair[0] in selected or pair[1] in selected]


@arg_digest(form=form)
def get_inner_bond_index_from_atom(item, indices="all", skip_digestion=False):
    """
    Getting inner bond index from atom in form openmm.Topology.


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
    selected = get_atom_index_from_atom(item, indices=indices, skip_digestion=True)
    pairs = get_bonded_atom_pairs_from_bond(item, skip_digestion=True)
    return _atom_bond_indices(pairs, selected, internal=True)


@arg_digest(form=form)
def get_inner_bonded_atoms_from_atom(item, indices="all", skip_digestion=False):
    """
    Getting inner bonded atoms from atom in form openmm.Topology.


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
    selected = get_atom_index_from_atom(item, indices=indices, skip_digestion=True)
    pairs = get_bonded_atom_pairs_from_bond(item, skip_digestion=True)
    return _atom_neighbors(pairs, selected, internal=True)


@arg_digest(form=form)
def get_inner_bonded_atom_pairs_from_atom(item, indices="all", skip_digestion=False):
    """
    Getting inner bonded atom pairs from atom in form openmm.Topology.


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
    pairs = get_bonded_atom_pairs_from_bond(item, skip_digestion=True)
    if is_all(indices):
        return pairs
    selected = set(indices)
    return [pair for pair in pairs if pair[0] in selected and pair[1] in selected]


@arg_digest(form=form)
def get_n_atoms_from_atom(item, indices="all", skip_digestion=False):
    """
    Getting n atoms from atom in form openmm.Topology.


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
    if is_all(indices):
        output = get_n_atoms_from_system(item, skip_digestion=True)
    else:
        output = len(indices)

    return output


@arg_digest(form=form)
def get_n_groups_from_atom(item, indices="all", skip_digestion=False):
    """
    Getting n groups from atom in form openmm.Topology.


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
    if is_all(indices):
        output = get_n_groups_from_system(item, skip_digestion=True)
    else:
        output = get_group_index_from_atom(item, indices=indices, skip_digestion=True)
        output = np.unique(output).shape[0]

    return output


@arg_digest(form=form)
def get_n_components_from_atom(item, indices="all", skip_digestion=False):
    """
    Getting n components from atom in form openmm.Topology.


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
    if is_all(indices):
        output = get_n_components_from_system(item, skip_digestion=True)
    else:
        output = get_component_index_from_atom(
            item, indices=indices, skip_digestion=True
        )
        output = np.unique(output).shape[0]

    return output


@arg_digest(form=form)
def get_n_molecules_from_atom(item, indices="all", skip_digestion=False):
    """
    Getting n molecules from atom in form openmm.Topology.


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
    if is_all(indices):
        output = get_n_molecules_from_system(item, skip_digestion=True)
    else:
        output = get_molecule_index_from_atom(
            item, indices=indices, skip_digestion=True
        )
        output = np.unique(output).shape[0]

    return output


@arg_digest(form=form)
def get_n_entities_from_atom(item, indices="all", skip_digestion=False):
    """
    Getting n entities from atom in form openmm.Topology.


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
    if is_all(indices):
        output = get_n_entities_from_system(item, skip_digestion=True)
    else:
        output = get_entity_index_from_atom(item, indices=indices, skip_digestion=True)
        output = np.unique(output).shape[0]

    return output


@arg_digest(form=form)
def get_n_chains_from_atom(item, indices="all", skip_digestion=False):
    """
    Getting n chains from atom in form openmm.Topology.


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
    if is_all(indices):
        output = get_n_chains_from_system(item, skip_digestion=True)
    else:
        output = get_chain_index_from_atom(item, indices=indices, skip_digestion=True)
        output = np.unique(output).shape[0]

    return output


@arg_digest(form=form)
def get_n_bonds_from_atom(item, indices="all", skip_digestion=False):
    """
    Getting n bonds from atom in form openmm.Topology.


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
    if is_all(indices):
        return get_n_bonds_from_system(item, skip_digestion=True)
    return len(
        get_bonded_atom_pairs_from_atom(item, indices=indices, skip_digestion=True)
    )


@arg_digest(form=form)
def get_n_inner_bonds_from_atom(item, indices="all", skip_digestion=False):
    """
    Getting n inner bonds from atom in form openmm.Topology.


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
    if is_all(indices):
        return get_n_bonds_from_system(item, skip_digestion=True)
    return len(
        get_inner_bonded_atom_pairs_from_atom(
            item, indices=indices, skip_digestion=True
        )
    )


@arg_digest(form=form)
def get_n_amino_acids_from_atom(item, indices="all", skip_digestion=False):
    """
    Getting n amino acids from atom in form openmm.Topology.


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
    group_indices = get_group_index_from_atom(
        item, indices=indices, skip_digestion=True
    )
    group_indices = np.unique(group_indices)
    group_types = get_group_type_from_group(
        item, indices=group_indices, skip_digestion=True
    )
    output = (np.array(group_types) == "amino acid").sum()

    return output


@arg_digest(form=form)
def get_n_nucleotides_from_atom(item, indices="all", skip_digestion=False):
    """
    Getting n nucleotides from atom in form openmm.Topology.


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
    group_indices = get_group_index_from_atom(
        item, indices=indices, skip_digestion=True
    )
    group_indices = np.unique(group_indices)
    group_types = get_group_type_from_group(
        item, indices=group_indices, skip_digestion=True
    )
    output = (np.array(group_types) == "nucleotide").sum()

    return output


@arg_digest(form=form)
def get_n_ions_from_atom(item, indices="all", skip_digestion=False):
    """
    Getting n ions from atom in form openmm.Topology.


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
    group_indices = get_group_index_from_atom(
        item, indices=indices, skip_digestion=True
    )
    group_indices = np.unique(group_indices)
    group_types = get_group_type_from_group(
        item, indices=group_indices, skip_digestion=True
    )
    output = (np.array(group_types) == "ion").sum()

    return output


@arg_digest(form=form)
def get_n_waters_from_atom(item, indices="all", skip_digestion=False):
    """
    Getting n waters from atom in form openmm.Topology.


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
    group_indices = get_group_index_from_atom(
        item, indices=indices, skip_digestion=True
    )
    group_indices = np.unique(group_indices)
    group_types = get_group_type_from_group(
        item, indices=group_indices, skip_digestion=True
    )
    output = (np.array(group_types) == "water").sum()

    return output


@arg_digest(form=form)
def get_n_small_molecules_from_atom(item, indices="all", skip_digestion=False):
    """
    Getting n small molecules from atom in form openmm.Topology.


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
    group_indices = get_group_index_from_atom(
        item, indices=indices, skip_digestion=True
    )
    group_indices = np.unique(group_indices)
    group_types = get_group_type_from_group(
        item, indices=group_indices, skip_digestion=True
    )
    output = (np.array(group_types) == "small molecule").sum()

    return output


@arg_digest(form=form)
def get_n_lipids_from_atom(item, indices="all", skip_digestion=False):
    """
    Getting n lipids from atom in form openmm.Topology.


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
    group_indices = get_group_index_from_atom(
        item, indices=indices, skip_digestion=True
    )
    group_indices = np.unique(group_indices)
    group_types = get_group_type_from_group(
        item, indices=group_indices, skip_digestion=True
    )
    output = (np.array(group_types) == "lipid").sum()

    return output


@arg_digest(form=form)
def get_n_polysaccharides_from_atom(item, indices="all", skip_digestion=False):
    """
    Getting n polysaccharides from atom in form openmm.Topology.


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
    group_indices = get_group_index_from_atom(
        item, indices=indices, skip_digestion=True
    )
    group_indices = np.unique(group_indices)
    group_types = get_group_type_from_group(
        item, indices=group_indices, skip_digestion=True
    )
    output = (np.array(group_types) == "olicosaccharide").sum()

    return output


@arg_digest(form=form)
def get_n_saccharides_from_atom(item, indices="all", skip_digestion=False):
    """
    Getting n saccharides from atom in form openmm.Topology.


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
    group_indices = get_group_index_from_atom(
        item, indices=indices, skip_digestion=True
    )
    group_indices = np.unique(group_indices)
    group_types = get_group_type_from_group(
        item, indices=group_indices, skip_digestion=True
    )
    output = (np.array(group_types) == "saccharide").sum()

    return output


@arg_digest(form=form)
def get_n_peptides_from_atom(item, indices="all", skip_digestion=False):
    """
    Getting n peptides from atom in form openmm.Topology.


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
    molecule_indices = get_molecule_index_from_atom(
        item, indices=indices, skip_digestion=True
    )
    molecule_indices = np.unique(molecule_indices)
    molecule_types = get_molecule_type_from_molecule(
        item, indices=molecule_indices, skip_digestion=True
    )
    output = (np.array(molecule_types) == "peptide").sum()

    return output


@arg_digest(form=form)
def get_n_proteins_from_atom(item, indices="all", skip_digestion=False):
    """
    Getting n proteins from atom in form openmm.Topology.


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
    molecule_indices = get_molecule_index_from_atom(
        item, indices=indices, skip_digestion=True
    )
    molecule_indices = np.unique(molecule_indices)
    molecule_types = get_molecule_type_from_molecule(
        item, indices=molecule_indices, skip_digestion=True
    )
    output = (np.array(molecule_types) == "protein").sum()

    return output


@arg_digest(form=form)
def get_n_dnas_from_atom(item, indices="all", skip_digestion=False):
    """
    Getting n dnas from atom in form openmm.Topology.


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
    molecule_indices = get_molecule_index_from_atom(
        item, indices=indices, skip_digestion=True
    )
    molecule_indices = np.unique(molecule_indices)
    molecule_types = get_molecule_type_from_molecule(
        item, indices=molecule_indices, skip_digestion=True
    )
    output = (np.array(molecule_types) == "dna").sum()

    return output


@arg_digest(form=form)
def get_n_rnas_from_atom(item, indices="all", skip_digestion=False):
    """
    Getting n rnas from atom in form openmm.Topology.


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
    molecule_indices = get_molecule_index_from_atom(
        item, indices=indices, skip_digestion=True
    )
    molecule_indices = np.unique(molecule_indices)
    molecule_types = get_molecule_type_from_molecule(
        item, indices=molecule_indices, skip_digestion=True
    )
    output = (np.array(molecule_types) == "rna").sum()

    return output


## From group


@arg_digest(form=form)
def get_atom_index_from_group(item, indices="all", skip_digestion=False):
    """
    Getting atom index from group in form openmm.Topology.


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
    return _engine_members(item.residues(), indices)


@arg_digest(form=form)
def get_atom_id_from_group(item, indices="all", skip_digestion=False):
    """
    Getting atom id from group in form openmm.Topology.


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
    target_indices = get_atom_index_from_group(
        item, indices=indices, skip_digestion=True
    )
    aux_unique_indices, aux_indices = np.unique(
        np.concatenate(target_indices), return_inverse=True
    )
    aux_vals = get_atom_id_from_atom(
        item, indices=aux_unique_indices, skip_digestion=True
    )
    aux_output = np.array(aux_vals)[aux_indices]
    output = []
    ii = 0
    for aux in target_indices:
        jj = ii + len(aux)
        output.append(aux_output[ii:jj].tolist())
        ii = jj

    del aux_unique_indices, aux_vals, aux_output, target_indices

    return output


@arg_digest(form=form)
def get_atom_name_from_group(item, indices="all", skip_digestion=False):
    """
    Getting atom name from group in form openmm.Topology.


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
    target_indices = get_atom_index_from_group(
        item, indices=indices, skip_digestion=True
    )
    aux_unique_indices, aux_indices = np.unique(
        np.concatenate(target_indices), return_inverse=True
    )
    aux_vals = get_atom_name_from_atom(
        item, indices=aux_unique_indices, skip_digestion=True
    )
    aux_output = np.array(aux_vals)[aux_indices]
    output = []
    ii = 0
    for aux in target_indices:
        jj = ii + len(aux)
        output.append(aux_output[ii:jj].tolist())
        ii = jj

    del aux_unique_indices, aux_vals, aux_output, target_indices

    return output


@arg_digest(form=form)
def get_atom_type_from_group(item, indices="all", skip_digestion=False):
    """
    Getting atom type from group in form openmm.Topology.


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
    target_indices = get_atom_index_from_group(
        item, indices=indices, skip_digestion=True
    )
    aux_unique_indices, aux_indices = np.unique(
        np.concatenate(target_indices), return_inverse=True
    )
    aux_vals = get_atom_type_from_atom(
        item, indices=aux_unique_indices, skip_digestion=True
    )
    aux_output = np.array(aux_vals)[aux_indices]
    output = []
    ii = 0
    for aux in target_indices:
        jj = ii + len(aux)
        output.append(aux_output[ii:jj].tolist())
        ii = jj

    del aux_unique_indices, aux_vals, aux_output, target_indices

    return output


@arg_digest(form=form)
def get_group_index_from_group(item, indices="all", skip_digestion=False):
    """
    Getting group index from group in form openmm.Topology.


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
    if is_all(indices):
        n_aux = get_n_groups_from_system(item, skip_digestion=True)
        output = list(range(n_aux))
    else:
        output = indices

    return output


@arg_digest(form=form)
def get_group_id_from_group(item, indices="all", skip_digestion=False):
    """
    Getting group id from group in form openmm.Topology.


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
    if is_all(indices):
        n_indices = get_n_groups_from_system(item, skip_digestion=True)
        indices = range(n_indices)

    group = list(item.residues())
    output = [str(group[ii].id) for ii in indices]
    del group

    return output


@arg_digest(form=form)
def get_group_name_from_group(item, indices="all", skip_digestion=False):
    """
    Getting group name from group in form openmm.Topology.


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
    if is_all(indices):
        n_indices = get_n_groups_from_system(item, skip_digestion=True)
        indices = range(n_indices)

    group = list(item.residues())
    output = [group[ii].name for ii in indices]
    del group

    return output


@arg_digest(form=form)
def get_group_type_from_group(item, indices="all", skip_digestion=False):
    """
    Getting group type from group in form openmm.Topology.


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
    from ._read_native import _group_type, _isolated_charmm_ions

    groups = list(item.residues())
    if not is_all(indices):
        groups = [groups[i] for i in indices]
    ions = _isolated_charmm_ions(item, groups)
    return [_group_type(group, ions) for group in groups]


@arg_digest(form=form)
def get_component_index_from_group(item, indices="all", skip_digestion=False):
    """
    Getting component index from group in form openmm.Topology.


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
    atom_index_from_target = get_atom_index_from_group(
        item, indices=indices, skip_digestion=True
    )
    first_atom_index_from_target = np.array([ii[0] for ii in atom_index_from_target])
    output = get_component_index_from_atom(
        item, indices=first_atom_index_from_target, skip_digestion=True
    )

    del atom_index_from_target, first_atom_index_from_target

    return output


@arg_digest(form=form)
def get_component_id_from_group(item, indices="all", skip_digestion=False):
    """
    Getting component id from group in form openmm.Topology.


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
    aux_indices = get_component_index_from_group(
        item, indices=indices, skip_digestion=True
    )
    aux_unique_indices, aux_new_indices = np.unique(aux_indices, return_inverse=True)
    aux_vals = get_component_id_from_component(
        item, indices=aux_unique_indices, skip_digestion=True
    )
    output = np.array(aux_vals)[aux_new_indices]

    del aux_indices, aux_unique_indices, aux_vals, aux_new_indices

    return output.tolist()


@arg_digest(form=form)
def get_component_name_from_group(item, indices="all", skip_digestion=False):
    """
    Getting component name from group in form openmm.Topology.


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
    aux_indices = get_component_index_from_group(
        item, indices=indices, skip_digestion=True
    )
    aux_unique_indices, aux_new_indices = np.unique(aux_indices, return_inverse=True)
    aux_vals = get_component_name_from_component(
        item, indices=aux_unique_indices, skip_digestion=True
    )
    output = np.array(aux_vals)[aux_new_indices]

    del aux_indices, aux_unique_indices, aux_vals, aux_new_indices

    return output.tolist()


@arg_digest(form=form)
def get_component_type_from_group(item, indices="all", skip_digestion=False):
    """
    Getting component type from group in form openmm.Topology.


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
    aux_indices = get_component_index_from_group(
        item, indices=indices, skip_digestion=True
    )
    aux_unique_indices, aux_new_indices = np.unique(aux_indices, return_inverse=True)
    aux_vals = get_component_type_from_component(
        item, indices=aux_unique_indices, skip_digestion=True
    )
    output = np.array(aux_vals)[aux_new_indices]

    del aux_indices, aux_unique_indices, aux_vals, aux_new_indices

    return output.tolist()


@arg_digest(form=form)
def get_molecule_index_from_group(item, indices="all", skip_digestion=False):
    """
    Getting molecule index from group in form openmm.Topology.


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
    atom_index_from_target = get_atom_index_from_group(
        item, indices=indices, skip_digestion=True
    )
    first_atom_index_from_target = np.array([ii[0] for ii in atom_index_from_target])
    output = get_molecule_index_from_atom(
        item, indices=first_atom_index_from_target, skip_digestion=True
    )

    del atom_index_from_target, first_atom_index_from_target

    return output


@arg_digest(form=form)
def get_molecule_id_from_group(item, indices="all", skip_digestion=False):
    """
    Getting molecule id from group in form openmm.Topology.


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
    aux_indices = get_molecule_index_from_group(
        item, indices=indices, skip_digestion=True
    )
    aux_unique_indices, aux_new_indices = np.unique(aux_indices, return_inverse=True)
    aux_vals = get_molecule_id_from_molecule(
        item, indices=aux_unique_indices, skip_digestion=True
    )
    output = np.array(aux_vals)[aux_new_indices]

    del aux_indices, aux_unique_indices, aux_vals, aux_new_indices

    return output.tolist()


@arg_digest(form=form)
def get_molecule_name_from_group(item, indices="all", skip_digestion=False):
    """
    Getting molecule name from group in form openmm.Topology.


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
    aux_indices = get_molecule_index_from_group(
        item, indices=indices, skip_digestion=True
    )
    aux_unique_indices, aux_new_indices = np.unique(aux_indices, return_inverse=True)
    aux_vals = get_molecule_name_from_molecule(
        item, indices=aux_unique_indices, skip_digestion=True
    )
    output = np.array(aux_vals)[aux_new_indices]

    del aux_indices, aux_unique_indices, aux_vals, aux_new_indices

    return output.tolist()


@arg_digest(form=form)
def get_molecule_type_from_group(item, indices="all", skip_digestion=False):
    """
    Getting molecule type from group in form openmm.Topology.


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
    aux_indices = get_molecule_index_from_group(
        item, indices=indices, skip_digestion=True
    )
    aux_unique_indices, aux_new_indices = np.unique(aux_indices, return_inverse=True)
    aux_vals = get_molecule_type_from_molecule(
        item, indices=aux_unique_indices, skip_digestion=True
    )
    output = np.array(aux_vals)[aux_new_indices]

    del aux_indices, aux_unique_indices, aux_vals, aux_new_indices

    return output.tolist()


@arg_digest(form=form)
def get_entity_index_from_group(item, indices="all", skip_digestion=False):
    """
    Getting entity index from group in form openmm.Topology.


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
    atom_index_from_target = get_atom_index_from_group(
        item, indices=indices, skip_digestion=True
    )
    first_atom_index_from_target = np.array([ii[0] for ii in atom_index_from_target])
    output = get_entity_index_from_atom(
        item, indices=first_atom_index_from_target, skip_digestion=True
    )

    del atom_index_from_target, first_atom_index_from_target

    return output


@arg_digest(form=form)
def get_entity_id_from_group(item, indices="all", skip_digestion=False):
    """
    Getting entity id from group in form openmm.Topology.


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
    aux_indices = get_entity_index_from_group(
        item, indices=indices, skip_digestion=True
    )
    aux_unique_indices, aux_new_indices = np.unique(aux_indices, return_inverse=True)
    aux_vals = get_entity_id_from_entity(
        item, indices=aux_unique_indices, skip_digestion=True
    )
    output = np.array(aux_vals)[aux_new_indices]

    del aux_indices, aux_unique_indices, aux_vals, aux_new_indices

    return output.tolist()


@arg_digest(form=form)
def get_entity_name_from_group(item, indices="all", skip_digestion=False):
    """
    Getting entity name from group in form openmm.Topology.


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
    aux_indices = get_entity_index_from_group(
        item, indices=indices, skip_digestion=True
    )
    aux_unique_indices, aux_new_indices = np.unique(aux_indices, return_inverse=True)
    aux_vals = get_entity_name_from_entity(
        item, indices=aux_unique_indices, skip_digestion=True
    )
    output = np.array(aux_vals)[aux_new_indices]

    del aux_indices, aux_unique_indices, aux_vals, aux_new_indices

    return output.tolist()


@arg_digest(form=form)
def get_entity_type_from_group(item, indices="all", skip_digestion=False):
    """
    Getting entity type from group in form openmm.Topology.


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
    aux_indices = get_entity_index_from_group(
        item, indices=indices, skip_digestion=True
    )
    aux_unique_indices, aux_new_indices = np.unique(aux_indices, return_inverse=True)
    aux_vals = get_entity_type_from_entity(
        item, indices=aux_unique_indices, skip_digestion=True
    )
    output = np.array(aux_vals)[aux_new_indices]

    del aux_indices, aux_unique_indices, aux_vals, aux_new_indices

    return output.tolist()


@arg_digest(form=form)
def get_chain_index_from_group(item, indices="all", skip_digestion=False):
    """
    Getting chain index from group in form openmm.Topology.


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
    atom_index_from_target = get_atom_index_from_group(
        item, indices=indices, skip_digestion=True
    )
    first_atom_index_from_target = np.array([ii[0] for ii in atom_index_from_target])
    output = get_chain_index_from_atom(
        item, indices=first_atom_index_from_target, skip_digestion=True
    )

    del atom_index_from_target, first_atom_index_from_target

    return output


@arg_digest(form=form)
def get_chain_id_from_group(item, indices="all", skip_digestion=False):
    """
    Getting chain id from group in form openmm.Topology.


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
    aux_indices = get_chain_index_from_group(item, indices=indices, skip_digestion=True)
    aux_unique_indices, aux_new_indices = np.unique(aux_indices, return_inverse=True)
    aux_vals = get_chain_id_from_chain(
        item, indices=aux_unique_indices, skip_digestion=True
    )
    output = np.array(aux_vals)[aux_new_indices]

    del aux_indices, aux_unique_indices, aux_vals, aux_new_indices

    return output.tolist()


@arg_digest(form=form)
def get_chain_name_from_group(item, indices="all", skip_digestion=False):
    """
    Getting chain name from group in form openmm.Topology.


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
    return None


@arg_digest(form=form)
def get_chain_type_from_group(item, indices="all", skip_digestion=False):
    """
    Getting chain type from group in form openmm.Topology.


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
    aux_indices = get_chain_index_from_group(item, indices=indices, skip_digestion=True)
    aux_unique_indices, aux_new_indices = np.unique(aux_indices, return_inverse=True)
    aux_vals = get_chain_type_from_chain(
        item, indices=aux_unique_indices, skip_digestion=True
    )
    output = np.array(aux_vals)[aux_new_indices]

    del aux_indices, aux_unique_indices, aux_vals, aux_new_indices

    return output.tolist()


@arg_digest(form=form)
def get_bond_index_from_group(item, indices="all", skip_digestion=False):
    """Getting incident bond indices for selected groups.

    Parameters
    ----------
    item : openmm.Topology
        Source of atom membership and connectivity.
    indices : list of int or 'all', default='all'
        Source group positions in output order, including repetitions.
    skip_digestion : bool, default=False
        Skip digestion only for validated arguments.

    Returns
    -------
    list of lists of int
        Source bond positions touching each parent, in source order.

    .. versionadded:: 1.0.0
    """
    return _read_parent_bond(form, item, "group", indices, "bond_index")


@arg_digest(form=form)
def get_bond_type_from_group(item, indices="all", skip_digestion=False):
    """Getting incident bond types for selected groups.

    Parameters
    ----------
    item : openmm.Topology
        Source of atom membership and connectivity.
    indices : list of int or 'all', default='all'
        Source group positions in output order, including repetitions.
    skip_digestion : bool, default=False
        Skip digestion only for validated arguments.

    Returns
    -------
    list of lists
        Types follow the bond-axis getter, in source order.

    .. versionadded:: 1.0.0
    """
    return _read_parent_bond(form, item, "group", indices, "bond_type")


@arg_digest(form=form)
def get_bond_order_from_group(item, indices="all", skip_digestion=False):
    """Getting incident bond orders for selected groups.

    Parameters
    ----------
    item : openmm.Topology
        Source of atom membership and connectivity.
    indices : list of int or 'all', default='all'
        Source group positions in output order, including repetitions.
    skip_digestion : bool, default=False
        Skip digestion only for validated arguments.

    Returns
    -------
    list of lists
        Orders follow the bond-axis getter, including missing entries.

    .. versionadded:: 1.0.0
    """
    return _read_parent_bond(form, item, "group", indices, "bond_order")


@arg_digest(form=form)
def get_bonded_atoms_from_group(item, indices="all", skip_digestion=False):
    """Getting atoms in incident bonds for selected groups.

    Parameters
    ----------
    item : openmm.Topology
        Source of atom membership and connectivity.
    indices : list of int or 'all', default='all'
        Source group positions in output order, including repetitions.
    skip_digestion : bool, default=False
        Skip digestion only for validated arguments.

    Returns
    -------
    list of lists of int
        Sorted unique endpoints, including neighbors outside the parent.

    .. versionadded:: 1.0.0
    """
    return _read_parent_bond(form, item, "group", indices, "bonded_atoms")


@arg_digest(form=form)
def get_bonded_atom_pairs_from_group(item, indices="all", skip_digestion=False):
    """Getting incident bond endpoints for selected groups.

    Parameters
    ----------
    item : openmm.Topology
        Source of atom membership and connectivity.
    indices : list of int or 'all', default='all'
        Source group positions in output order, including repetitions.
    skip_digestion : bool, default=False
        Skip digestion only for validated arguments.

    Returns
    -------
    list of lists of pairs
        Atom index pairs follow the original bond axis, including crossing edges.

    .. versionadded:: 1.0.0
    """
    return _read_parent_bond(form, item, "group", indices, "bonded_atom_pairs")


@arg_digest(form=form)
def get_inner_bond_index_from_group(item, indices="all", skip_digestion=False):
    """Getting internal bond indices for selected groups.

    Parameters
    ----------
    item : openmm.Topology
        Source of atom membership and connectivity.
    indices : list of int or 'all', default='all'
        Source group positions in output order, including repetitions.
    skip_digestion : bool, default=False
        Skip digestion only for validated arguments.

    Returns
    -------
    list of lists of int
        Source positions of bonds with both endpoints in the parent.

    .. versionadded:: 1.0.0
    """
    return _read_parent_bond(form, item, "group", indices, "inner_bond_index")


@arg_digest(form=form)
def get_inner_bonded_atoms_from_group(item, indices="all", skip_digestion=False):
    """Getting atoms in internal bonds for selected groups.

    Parameters
    ----------
    item : openmm.Topology
        Source of atom membership and connectivity.
    indices : list of int or 'all', default='all'
        Source group positions in output order, including repetitions.
    skip_digestion : bool, default=False
        Skip digestion only for validated arguments.

    Returns
    -------
    list of lists of int
        Sorted unique endpoints of bonds entirely within each parent.

    .. versionadded:: 1.0.0
    """
    return _read_parent_bond(form, item, "group", indices, "inner_bonded_atoms")


@arg_digest(form=form)
def get_inner_bonded_atom_pairs_from_group(item, indices="all", skip_digestion=False):
    """Getting internal bond endpoints for selected groups.

    Parameters
    ----------
    item : openmm.Topology
        Source of atom membership and connectivity.
    indices : list of int or 'all', default='all'
        Source group positions in output order, including repetitions.
    skip_digestion : bool, default=False
        Skip digestion only for validated arguments.

    Returns
    -------
    list of lists of pairs
        Each pair has both atoms in the same parent. Pairs follow source order.

    .. versionadded:: 1.0.0
    """
    return _read_parent_bond(form, item, "group", indices, "inner_bonded_atom_pairs")


@arg_digest(form=form)
def get_n_atoms_from_group(item, indices="all", skip_digestion=False):
    """
    Getting n atoms from group in form openmm.Topology.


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
    output = get_atom_index_from_group(item, indices, skip_digestion=True)
    output = [len(ii) for ii in output]

    return output


@arg_digest(form=form)
def get_n_groups_from_group(item, indices="all", skip_digestion=False):
    """
    Getting n groups from group in form openmm.Topology.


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
    if is_all(indices):
        output = get_n_groups_from_system(item, skip_digestion=True)
    else:
        output = len(indices)

    return output


@arg_digest(form=form)
def get_n_components_from_group(item, indices="all", skip_digestion=False):
    """
    Getting n components from group in form openmm.Topology.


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
    if is_all(indices):
        output = get_n_components_from_system(item, skip_digestion=True)
    else:
        output = get_component_index_from_group(
            item, indices=indices, skip_digestion=True
        )
        output = np.unique(output).shape[0]

    return output


@arg_digest(form=form)
def get_n_molecules_from_group(item, indices="all", skip_digestion=False):
    """
    Getting n molecules from group in form openmm.Topology.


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
    if is_all(indices):
        output = get_n_molecules_from_system(item, skip_digestion=True)
    else:
        output = get_molecule_index_from_group(
            item, indices=indices, skip_digestion=True
        )
        output = np.unique(output).shape[0]

    return output


@arg_digest(form=form)
def get_n_entities_from_group(item, indices="all", skip_digestion=False):
    """
    Getting n entities from group in form openmm.Topology.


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
    if is_all(indices):
        output = get_n_entities_from_system(item, skip_digestion=True)
    else:
        output = get_entity_index_from_group(item, indices=indices, skip_digestion=True)
        output = np.unique(output).shape[0]

    return output


@arg_digest(form=form)
def get_n_chains_from_group(item, indices="all", skip_digestion=False):
    """
    Getting n chains from group in form openmm.Topology.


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
    if is_all(indices):
        output = get_n_chains_from_system(item, skip_digestion=True)
    else:
        output = get_chain_index_from_group(item, indices=indices, skip_digestion=True)
        output = np.unique(output).shape[0]

    return output


@arg_digest(form=form)
def get_n_bonds_from_group(item, indices="all", skip_digestion=False):
    """Counting distinct incident bonds for selected groups.

    Parameters
    ----------
    item : openmm.Topology
        Source of atom membership and connectivity.
    indices : list of int or 'all', default='all'
        Source group positions in output order, including repetitions.
    skip_digestion : bool, default=False
        Skip digestion only for validated arguments.

    Returns
    -------
    list of int
        Each edge counts once per parent containing either endpoint.

    .. versionadded:: 1.0.0
    """
    return _read_parent_bond(form, item, "group", indices, "n_bonds")


@arg_digest(form=form)
def get_n_inner_bonds_from_group(item, indices="all", skip_digestion=False):
    """Counting internal bonds for selected groups.

    Parameters
    ----------
    item : openmm.Topology
        Source of atom membership and connectivity.
    indices : list of int or 'all', default='all'
        Source group positions in output order, including repetitions.
    skip_digestion : bool, default=False
        Skip digestion only for validated arguments.

    Returns
    -------
    list of int
        Both endpoints must belong to the same parent.

    .. versionadded:: 1.0.0
    """
    return _read_parent_bond(form, item, "group", indices, "n_inner_bonds")


@arg_digest(form=form)
def get_n_amino_acids_from_group(item, indices="all", skip_digestion=False):
    """
    Getting n amino acids from group in form openmm.Topology.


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
    group_types = get_group_type_from_group(item, indices=indices, skip_digestion=True)
    output = (np.array(group_types) == "amino acid").sum()

    return output


@arg_digest(form=form)
def get_n_nucleotides_from_group(item, indices="all", skip_digestion=False):
    """
    Getting n nucleotides from group in form openmm.Topology.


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
    group_types = get_group_type_from_group(item, indices=indices, skip_digestion=True)
    output = (np.array(group_types) == "nucleotide").sum()

    return output


@arg_digest(form=form)
def get_n_ions_from_group(item, indices="all", skip_digestion=False):
    """
    Getting n ions from group in form openmm.Topology.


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
    group_types = get_group_type_from_group(item, indices=indices, skip_digestion=True)
    output = (np.array(group_types) == "ion").sum()

    return output


@arg_digest(form=form)
def get_n_waters_from_group(item, indices="all", skip_digestion=False):
    """
    Getting n waters from group in form openmm.Topology.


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
    group_types = get_group_type_from_group(item, indices=indices, skip_digestion=True)
    output = (np.array(group_types) == "water").sum()

    return output


@arg_digest(form=form)
def get_n_small_molecules_from_group(item, indices="all", skip_digestion=False):
    """
    Getting n small molecules from group in form openmm.Topology.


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
    group_types = get_group_type_from_group(item, indices=indices, skip_digestion=True)
    output = (np.array(group_types) == "small molecule").sum()

    return output


@arg_digest(form=form)
def get_n_lipids_from_group(item, indices="all", skip_digestion=False):
    """
    Getting n lipids from group in form openmm.Topology.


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
    group_types = get_group_type_from_group(item, indices=indices, skip_digestion=True)
    output = (np.array(group_types) == "lipid").sum()

    return output


@arg_digest(form=form)
def get_n_polysaccharides_from_group(item, indices="all", skip_digestion=False):
    """
    Getting n polysaccharides from group in form openmm.Topology.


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
    group_types = get_group_type_from_group(item, indices=indices, skip_digestion=True)
    output = (np.array(group_types) == "polysaccharide").sum()

    return output


@arg_digest(form=form)
def get_n_saccharides_from_group(item, indices="all", skip_digestion=False):
    """
    Getting n saccharides from group in form openmm.Topology.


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
    group_types = get_group_type_from_group(item, indices=indices, skip_digestion=True)
    output = (np.array(group_types) == "saccharide").sum()

    return output


@arg_digest(form=form)
def get_n_peptides_from_group(item, indices="all", skip_digestion=False):
    """
    Getting n peptides from group in form openmm.Topology.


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
    molecule_indices = get_molecule_index_from_group(
        item, indices=indices, skip_digestion=True
    )
    molecule_indices = np.unique(molecule_indices)
    molecule_types = get_molecule_type_from_molecule(
        item, indices=molecule_indices, skip_digestion=True
    )
    output = (np.array(molecule_types) == "peptide").sum()

    return output


@arg_digest(form=form)
def get_n_proteins_from_group(item, indices="all", skip_digestion=False):
    """
    Getting n proteins from group in form openmm.Topology.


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
    molecule_indices = get_molecule_index_from_group(
        item, indices=indices, skip_digestion=True
    )
    molecule_indices = np.unique(molecule_indices)
    molecule_types = get_molecule_type_from_molecule(
        item, indices=molecule_indices, skip_digestion=True
    )
    output = (np.array(molecule_types) == "protein").sum()

    return output


@arg_digest(form=form)
def get_n_dnas_from_group(item, indices="all", skip_digestion=False):
    """
    Getting n dnas from group in form openmm.Topology.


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
    molecule_indices = get_molecule_index_from_group(
        item, indices=indices, skip_digestion=True
    )
    molecule_indices = np.unique(molecule_indices)
    molecule_types = get_molecule_type_from_molecule(
        item, indices=molecule_indices, skip_digestion=True
    )
    output = (np.array(molecule_types) == "dna").sum()

    return output


@arg_digest(form=form)
def get_n_rnas_from_group(item, indices="all", skip_digestion=False):
    """
    Getting n rnas from group in form openmm.Topology.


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
    molecule_indices = get_molecule_index_from_group(
        item, indices=indices, skip_digestion=True
    )
    molecule_indices = np.unique(molecule_indices)
    molecule_types = get_molecule_type_from_molecule(
        item, indices=molecule_indices, skip_digestion=True
    )
    output = (np.array(molecule_types) == "rna").sum()

    return output


## From component


@arg_digest(form=form)
def get_atom_index_from_component(item, indices="all", skip_digestion=False):
    """
    Getting atom index from component in form openmm.Topology.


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
    target_index = get_component_index_from_atom(item)

    serie = pd.Series(target_index)
    groups_serie = serie.groupby(serie).apply(lambda x: x.index.tolist())
    if is_all(indices):
        output = [ii for ii in groups_serie]
    else:
        output = [groups_serie[ii] for ii in indices]

    return output


@arg_digest(form=form)
def get_atom_id_from_component(item, indices="all", skip_digestion=False):
    """
    Getting atom id from component in form openmm.Topology.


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
    target_indices = get_atom_index_from_component(
        item, indices=indices, skip_digestion=True
    )
    aux_unique_indices, aux_indices = np.unique(
        np.concatenate(target_indices), return_inverse=True
    )
    aux_vals = get_atom_id_from_atom(
        item, indices=aux_unique_indices, skip_digestion=True
    )
    aux_output = np.array(aux_vals)[aux_indices]
    output = []
    ii = 0
    for aux in target_indices:
        jj = ii + len(aux)
        output.append(aux_output[ii:jj].tolist())
        ii = jj

    del aux_unique_indices, aux_vals, aux_output, target_indices

    return output


@arg_digest(form=form)
def get_atom_name_from_component(item, indices="all", skip_digestion=False):
    """
    Getting atom name from component in form openmm.Topology.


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
    target_indices = get_atom_index_from_component(
        item, indices=indices, skip_digestion=True
    )
    aux_unique_indices, aux_indices = np.unique(
        np.concatenate(target_indices), return_inverse=True
    )
    aux_vals = get_atom_name_from_atom(
        item, indices=aux_unique_indices, skip_digestion=True
    )
    aux_output = np.array(aux_vals)[aux_indices]
    output = []
    ii = 0
    for aux in target_indices:
        jj = ii + len(aux)
        output.append(aux_output[ii:jj].tolist())
        ii = jj

    del aux_unique_indices, aux_vals, aux_output, target_indices

    return output


@arg_digest(form=form)
def get_atom_type_from_component(item, indices="all", skip_digestion=False):
    """
    Getting atom type from component in form openmm.Topology.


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
    target_indices = get_atom_index_from_component(
        item, indices=indices, skip_digestion=True
    )
    aux_unique_indices, aux_indices = np.unique(
        np.concatenate(target_indices), return_inverse=True
    )
    aux_vals = get_atom_type_from_atom(
        item, indices=aux_unique_indices, skip_digestion=True
    )
    aux_output = np.array(aux_vals)[aux_indices]
    output = []
    ii = 0
    for aux in target_indices:
        jj = ii + len(aux)
        output.append(aux_output[ii:jj].tolist())
        ii = jj

    del aux_unique_indices, aux_vals, aux_output, target_indices

    return output


@arg_digest(form=form)
def get_group_index_from_component(item, indices="all", skip_digestion=False):
    """
    Getting group index from component in form openmm.Topology.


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
    target_index = get_component_index_from_group(item, skip_digestion=True)

    serie = pd.Series(target_index)
    groups_serie = serie.groupby(serie).apply(lambda x: x.index.tolist())
    if is_all(indices):
        output = [ii for ii in groups_serie]
    else:
        output = [groups_serie[ii] for ii in indices]

    return output


@arg_digest(form=form)
def get_group_id_from_component(item, indices="all", skip_digestion=False):
    """
    Getting group id from component in form openmm.Topology.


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
    target_indices = get_group_index_from_component(
        item, indices=indices, skip_digestion=True
    )
    aux_unique_indices, aux_indices = np.unique(
        np.concatenate(target_indices), return_inverse=True
    )
    aux_vals = get_group_id_from_group(
        item, indices=aux_unique_indices, skip_digestion=True
    )
    aux_output = np.array(aux_vals)[aux_indices]
    output = []
    ii = 0
    for aux in target_indices:
        jj = ii + len(aux)
        output.append(aux_output[ii:jj].tolist())
        ii = jj

    del aux_unique_indices, aux_vals, aux_output, target_indices

    return output


@arg_digest(form=form)
def get_group_name_from_component(item, indices="all", skip_digestion=False):
    """
    Getting group name from component in form openmm.Topology.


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
    target_indices = get_group_index_from_component(
        item, indices=indices, skip_digestion=True
    )
    aux_unique_indices, aux_indices = np.unique(
        np.concatenate(target_indices), return_inverse=True
    )
    aux_vals = get_group_name_from_group(
        item, indices=aux_unique_indices, skip_digestion=True
    )
    aux_output = np.array(aux_vals)[aux_indices]
    output = []
    ii = 0
    for aux in target_indices:
        jj = ii + len(aux)
        output.append(aux_output[ii:jj].tolist())
        ii = jj

    del aux_unique_indices, aux_vals, aux_output, target_indices

    return output


@arg_digest(form=form)
def get_group_type_from_component(item, indices="all", skip_digestion=False):
    """
    Getting group type from component in form openmm.Topology.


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
    target_indices = get_group_index_from_component(
        item, indices=indices, skip_digestion=True
    )
    aux_unique_indices, aux_indices = np.unique(
        np.concatenate(target_indices), return_inverse=True
    )
    aux_vals = get_group_type_from_group(
        item, indices=aux_unique_indices, skip_digestion=True
    )
    aux_output = np.array(aux_vals)[aux_indices]
    output = []
    ii = 0
    for aux in target_indices:
        jj = ii + len(aux)
        output.append(aux_output[ii:jj].tolist())
        ii = jj

    del aux_unique_indices, aux_vals, aux_output, target_indices

    return output


@arg_digest(form=form)
def get_component_index_from_component(item, indices="all", skip_digestion=False):
    """
    Getting component index from component in form openmm.Topology.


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
    if is_all(indices):
        n_aux = get_n_components_from_system(item, skip_digestion=True)
        output = list(range(n_aux))
    else:
        output = indices

    return output


@arg_digest(form=form)
def get_component_id_from_component(item, indices="all", skip_digestion=False):
    """
    Getting component id from component in form openmm.Topology.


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
    output = get_component_index_from_component(
        item, indices=indices, skip_digestion=True
    )

    return output


@arg_digest(form=form)
def get_component_name_from_component(item, indices="all", skip_digestion=False):
    """
    Getting component name from component in form openmm.Topology.


    Parameters
    ----------
    item : molecular system
        Source topology used to reconstruct component membership.
    indices : object, default='all'
        Component positions in output order, including repetitions.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    list of str
        Names assigned by the native component reconstruction.


    .. versionadded:: 1.0.0
    """
    from molsysmt.element.component import get_component_name

    return get_component_name(
        item, element="component", selection=indices, skip_digestion=True
    )


@arg_digest(form=form)
def get_component_type_from_component(item, indices="all", skip_digestion=False):
    """
    Getting component type from component in form openmm.Topology.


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
    from molsysmt.element.component import get_component_type as _get

    return _get(
        item,
        element="component",
        selection=indices,
        redefine_indices=True,
        skip_digestion=True,
    )


@arg_digest(form=form)
def get_molecule_index_from_component(item, indices="all", skip_digestion=False):
    """
    Getting molecule index from component in form openmm.Topology.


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
    atom_index_from_target = get_atom_index_from_component(
        item, indices=indices, skip_digestion=True
    )
    first_atom_index_from_target = np.array([ii[0] for ii in atom_index_from_target])
    output = get_molecule_index_from_atom(
        item, indices=first_atom_index_from_target, skip_digestion=True
    )

    del atom_index_from_target, first_atom_index_from_target

    return output


@arg_digest(form=form)
def get_molecule_id_from_component(item, indices="all", skip_digestion=False):
    """
    Getting molecule id from component in form openmm.Topology.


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
    aux_indices = get_molecule_index_from_component(
        item, indices=indices, skip_digestion=True
    )
    aux_unique_indices, aux_new_indices = np.unique(aux_indices, return_inverse=True)
    aux_vals = get_molecule_id_from_molecule(
        item, indices=aux_unique_indices, skip_digestion=True
    )
    output = np.array(aux_vals)[aux_new_indices]

    del aux_indices, aux_unique_indices, aux_vals, aux_new_indices

    return output.tolist()


@arg_digest(form=form)
def get_molecule_name_from_component(item, indices="all", skip_digestion=False):
    """
    Getting molecule name from component in form openmm.Topology.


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
    aux_indices = get_molecule_index_from_component(
        item, indices=indices, skip_digestion=True
    )
    aux_unique_indices, aux_new_indices = np.unique(aux_indices, return_inverse=True)
    aux_vals = get_molecule_name_from_molecule(
        item, indices=aux_unique_indices, skip_digestion=True
    )
    output = np.array(aux_vals)[aux_new_indices]

    del aux_indices, aux_unique_indices, aux_vals, aux_new_indices

    return output.tolist()


@arg_digest(form=form)
def get_molecule_type_from_component(item, indices="all", skip_digestion=False):
    """
    Getting molecule type from component in form openmm.Topology.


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
    aux_indices = get_molecule_index_from_component(
        item, indices=indices, skip_digestion=True
    )
    aux_unique_indices, aux_new_indices = np.unique(aux_indices, return_inverse=True)
    aux_vals = get_molecule_type_from_molecule(
        item, indices=aux_unique_indices, skip_digestion=True
    )
    output = np.array(aux_vals)[aux_new_indices]

    del aux_indices, aux_unique_indices, aux_vals, aux_new_indices

    return output.tolist()


@arg_digest(form=form)
def get_entity_index_from_component(item, indices="all", skip_digestion=False):
    """
    Getting entity index from component in form openmm.Topology.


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
    atom_index_from_target = get_atom_index_from_component(
        item, indices=indices, skip_digestion=True
    )
    first_atom_index_from_target = np.array([ii[0] for ii in atom_index_from_target])
    output = get_entity_index_from_atom(
        item, indices=first_atom_index_from_target, skip_digestion=True
    )

    del atom_index_from_target, first_atom_index_from_target

    return output


@arg_digest(form=form)
def get_entity_id_from_component(item, indices="all", skip_digestion=False):
    """
    Getting entity id from component in form openmm.Topology.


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
    aux_indices = get_entity_index_from_component(
        item, indices=indices, skip_digestion=True
    )
    aux_unique_indices, aux_new_indices = np.unique(aux_indices, return_inverse=True)
    aux_vals = get_entity_id_from_entity(
        item, indices=aux_unique_indices, skip_digestion=True
    )
    output = np.array(aux_vals)[aux_new_indices]

    del aux_indices, aux_unique_indices, aux_vals, aux_new_indices

    return output.tolist()


@arg_digest(form=form)
def get_entity_name_from_component(item, indices="all", skip_digestion=False):
    """
    Getting entity name from component in form openmm.Topology.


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
    aux_indices = get_entity_index_from_component(
        item, indices=indices, skip_digestion=True
    )
    aux_unique_indices, aux_new_indices = np.unique(aux_indices, return_inverse=True)
    aux_vals = get_entity_name_from_entity(
        item, indices=aux_unique_indices, skip_digestion=True
    )
    output = np.array(aux_vals)[aux_new_indices]

    del aux_indices, aux_unique_indices, aux_vals, aux_new_indices

    return output.tolist()


@arg_digest(form=form)
def get_entity_type_from_component(item, indices="all", skip_digestion=False):
    """
    Getting entity type from component in form openmm.Topology.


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
    aux_indices = get_entity_index_from_component(
        item, indices=indices, skip_digestion=True
    )
    aux_unique_indices, aux_new_indices = np.unique(aux_indices, return_inverse=True)
    aux_vals = get_entity_type_from_entity(
        item, indices=aux_unique_indices, skip_digestion=True
    )
    output = np.array(aux_vals)[aux_new_indices]

    del aux_indices, aux_unique_indices, aux_vals, aux_new_indices

    return output.tolist()


@arg_digest(form=form)
def get_chain_index_from_component(item, indices="all", skip_digestion=False):
    """
    Getting chain index from component in form openmm.Topology.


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
    atom_index_from_target = get_atom_index_from_component(
        item, indices=indices, skip_digestion=True
    )
    first_atom_index_from_target = np.array([ii[0] for ii in atom_index_from_target])
    output = get_chain_index_from_atom(
        item, indices=first_atom_index_from_target, skip_digestion=True
    )

    del atom_index_from_target, first_atom_index_from_target

    return output


@arg_digest(form=form)
def get_chain_id_from_component(item, indices="all", skip_digestion=False):
    """
    Getting chain id from component in form openmm.Topology.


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
    aux_indices = get_chain_index_from_component(
        item, indices=indices, skip_digestion=True
    )
    aux_unique_indices, aux_new_indices = np.unique(aux_indices, return_inverse=True)
    aux_vals = get_chain_id_from_chain(
        item, indices=aux_unique_indices, skip_digestion=True
    )
    output = np.array(aux_vals)[aux_new_indices]

    del aux_indices, aux_unique_indices, aux_vals, aux_new_indices

    return output.tolist()


@arg_digest(form=form)
def get_chain_name_from_component(item, indices="all", skip_digestion=False):
    """
    Getting chain name from component in form openmm.Topology.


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
    return None


@arg_digest(form=form)
def get_chain_type_from_component(item, indices="all", skip_digestion=False):
    """
    Getting chain type from component in form openmm.Topology.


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
    aux_indices = get_chain_index_from_component(
        item, indices=indices, skip_digestion=True
    )
    aux_unique_indices, aux_new_indices = np.unique(aux_indices, return_inverse=True)
    aux_vals = get_chain_type_from_chain(
        item, indices=aux_unique_indices, skip_digestion=True
    )
    output = np.array(aux_vals)[aux_new_indices]

    del aux_indices, aux_unique_indices, aux_vals, aux_new_indices

    return output.tolist()


@arg_digest(form=form)
def get_bond_index_from_component(item, indices="all", skip_digestion=False):
    """Getting incident bond indices for selected components.

    Parameters
    ----------
    item : openmm.Topology
        Source of atom membership and connectivity.
    indices : list of int or 'all', default='all'
        Source component positions in output order, including repetitions.
    skip_digestion : bool, default=False
        Skip digestion only for validated arguments.

    Returns
    -------
    list of lists of int
        Source bond positions touching each parent, in source order.

    .. versionadded:: 1.0.0
    """
    return _read_parent_bond(form, item, "component", indices, "bond_index")


@arg_digest(form=form)
def get_bond_type_from_component(item, indices="all", skip_digestion=False):
    """Getting incident bond types for selected components.

    Parameters
    ----------
    item : openmm.Topology
        Source of atom membership and connectivity.
    indices : list of int or 'all', default='all'
        Source component positions in output order, including repetitions.
    skip_digestion : bool, default=False
        Skip digestion only for validated arguments.

    Returns
    -------
    list of lists
        Types follow the bond-axis getter, in source order.

    .. versionadded:: 1.0.0
    """
    return _read_parent_bond(form, item, "component", indices, "bond_type")


@arg_digest(form=form)
def get_bond_order_from_component(item, indices="all", skip_digestion=False):
    """Getting incident bond orders for selected components.

    Parameters
    ----------
    item : openmm.Topology
        Source of atom membership and connectivity.
    indices : list of int or 'all', default='all'
        Source component positions in output order, including repetitions.
    skip_digestion : bool, default=False
        Skip digestion only for validated arguments.

    Returns
    -------
    list of lists
        Orders follow the bond-axis getter, including missing entries.

    .. versionadded:: 1.0.0
    """
    return _read_parent_bond(form, item, "component", indices, "bond_order")


@arg_digest(form=form)
def get_bonded_atoms_from_component(item, indices="all", skip_digestion=False):
    """Getting atoms in incident bonds for selected components.

    Parameters
    ----------
    item : openmm.Topology
        Source of atom membership and connectivity.
    indices : list of int or 'all', default='all'
        Source component positions in output order, including repetitions.
    skip_digestion : bool, default=False
        Skip digestion only for validated arguments.

    Returns
    -------
    list of lists of int
        Sorted unique endpoints, including neighbors outside the parent.

    .. versionadded:: 1.0.0
    """
    return _read_parent_bond(form, item, "component", indices, "bonded_atoms")


@arg_digest(form=form)
def get_bonded_atom_pairs_from_component(item, indices="all", skip_digestion=False):
    """Getting incident bond endpoints for selected components.

    Parameters
    ----------
    item : openmm.Topology
        Source of atom membership and connectivity.
    indices : list of int or 'all', default='all'
        Source component positions in output order, including repetitions.
    skip_digestion : bool, default=False
        Skip digestion only for validated arguments.

    Returns
    -------
    list of lists of pairs
        Atom index pairs follow the original bond axis, including crossing edges.

    .. versionadded:: 1.0.0
    """
    return _read_parent_bond(form, item, "component", indices, "bonded_atom_pairs")


@arg_digest(form=form)
def get_inner_bond_index_from_component(item, indices="all", skip_digestion=False):
    """Getting internal bond indices for selected components.

    Parameters
    ----------
    item : openmm.Topology
        Source of atom membership and connectivity.
    indices : list of int or 'all', default='all'
        Source component positions in output order, including repetitions.
    skip_digestion : bool, default=False
        Skip digestion only for validated arguments.

    Returns
    -------
    list of lists of int
        Source positions of bonds with both endpoints in the parent.

    .. versionadded:: 1.0.0
    """
    return _read_parent_bond(form, item, "component", indices, "inner_bond_index")


@arg_digest(form=form)
def get_inner_bonded_atoms_from_component(item, indices="all", skip_digestion=False):
    """Getting atoms in internal bonds for selected components.

    Parameters
    ----------
    item : openmm.Topology
        Source of atom membership and connectivity.
    indices : list of int or 'all', default='all'
        Source component positions in output order, including repetitions.
    skip_digestion : bool, default=False
        Skip digestion only for validated arguments.

    Returns
    -------
    list of lists of int
        Sorted unique endpoints of bonds entirely within each parent.

    .. versionadded:: 1.0.0
    """
    return _read_parent_bond(form, item, "component", indices, "inner_bonded_atoms")


@arg_digest(form=form)
def get_inner_bonded_atom_pairs_from_component(
    item, indices="all", skip_digestion=False
):
    """Getting internal bond endpoints for selected components.

    Parameters
    ----------
    item : openmm.Topology
        Source of atom membership and connectivity.
    indices : list of int or 'all', default='all'
        Source component positions in output order, including repetitions.
    skip_digestion : bool, default=False
        Skip digestion only for validated arguments.

    Returns
    -------
    list of lists of pairs
        Each pair has both atoms in the same parent. Pairs follow source order.

    .. versionadded:: 1.0.0
    """
    return _read_parent_bond(
        form, item, "component", indices, "inner_bonded_atom_pairs"
    )


@arg_digest(form=form)
def get_n_atoms_from_component(item, indices="all", skip_digestion=False):
    """
    Getting n atoms from component in form openmm.Topology.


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
    output = get_atom_index_from_component(item, indices, skip_digestion=True)
    output = [len(ii) for ii in output]

    return output


@arg_digest(form=form)
def get_n_groups_from_component(item, indices="all", skip_digestion=False):
    """
    Getting n groups from component in form openmm.Topology.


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
    output = get_group_index_from_component(item, indices, skip_digestion=True)
    output = [len(ii) for ii in output]

    return output


@arg_digest(form=form)
def get_n_components_from_component(item, indices="all", skip_digestion=False):
    """
    Getting n components from component in form openmm.Topology.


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
    if is_all(indices):
        output = get_n_components_from_system(item, skip_digestion=True)
    else:
        output = len(indices)

    return output


@arg_digest(form=form)
def get_n_molecules_from_component(item, indices="all", skip_digestion=False):
    """
    Getting n molecules from component in form openmm.Topology.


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
    if is_all(indices):
        output = get_n_molecules_from_system(item, skip_digestion=True)
    else:
        output = get_molecule_index_from_component(
            item, indices=indices, skip_digestion=True
        )
        output = np.unique(output).shape[0]

    return output


@arg_digest(form=form)
def get_n_chains_from_component(item, indices="all", skip_digestion=False):
    """
    Getting n chains from component in form openmm.Topology.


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
    if is_all(indices):
        output = get_n_chains_from_system(item, skip_digestion=True)
    else:
        output = get_chain_index_from_component(
            item, indices=indices, skip_digestion=True
        )
        output = np.unique(output).shape[0]

    return output


@arg_digest(form=form)
def get_n_entities_from_component(item, indices="all", skip_digestion=False):
    """
    Getting n entities from component in form openmm.Topology.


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
    if is_all(indices):
        output = get_n_entities_from_system(item, skip_digestion=True)
    else:
        output = get_entity_index_from_component(
            item, indices=indices, skip_digestion=True
        )
        output = np.unique(output).shape[0]

    return output


@arg_digest(form=form)
def get_n_bonds_from_component(item, indices="all", skip_digestion=False):
    """Counting distinct incident bonds for selected components.

    Parameters
    ----------
    item : openmm.Topology
        Source of atom membership and connectivity.
    indices : list of int or 'all', default='all'
        Source component positions in output order, including repetitions.
    skip_digestion : bool, default=False
        Skip digestion only for validated arguments.

    Returns
    -------
    list of int
        Each edge counts once per parent containing either endpoint.

    .. versionadded:: 1.0.0
    """
    return _read_parent_bond(form, item, "component", indices, "n_bonds")


@arg_digest(form=form)
def get_n_inner_bonds_from_component(item, indices="all", skip_digestion=False):
    """Counting internal bonds for selected components.

    Parameters
    ----------
    item : openmm.Topology
        Source of atom membership and connectivity.
    indices : list of int or 'all', default='all'
        Source component positions in output order, including repetitions.
    skip_digestion : bool, default=False
        Skip digestion only for validated arguments.

    Returns
    -------
    list of int
        Both endpoints must belong to the same parent.

    .. versionadded:: 1.0.0
    """
    return _read_parent_bond(form, item, "component", indices, "n_inner_bonds")


@arg_digest(form=form)
def get_n_amino_acids_from_component(item, indices="all", skip_digestion=False):
    """
    Getting n amino acids from component in form openmm.Topology.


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
    group_indices = get_group_index_from_component(
        item, indices=indices, skip_digestion=True
    )
    group_indices = np.concatenate([np.array(ii) for ii in group_indices])
    group_indices = np.unique(group_indices)
    group_types = get_group_type_from_group(
        item, indices=group_indices, skip_digestion=True
    )
    output = (np.array(group_types) == "amino acid").sum()

    return output


@arg_digest(form=form)
def get_n_nucleotides_from_component(item, indices="all", skip_digestion=False):
    """
    Getting n nucleotides from component in form openmm.Topology.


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
    group_indices = get_group_index_from_component(
        item, indices=indices, skip_digestion=True
    )
    group_indices = np.concatenate([np.array(ii) for ii in group_indices])
    group_indices = np.unique(group_indices)
    group_types = get_group_type_from_group(
        item, indices=group_indices, skip_digestion=True
    )
    output = (np.array(group_types) == "nucleotide").sum()

    return output


@arg_digest(form=form)
def get_n_ions_from_component(item, indices="all", skip_digestion=False):
    """
    Getting n ions from component in form openmm.Topology.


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
    group_indices = get_group_index_from_component(
        item, indices=indices, skip_digestion=True
    )
    group_indices = np.concatenate([np.array(ii) for ii in group_indices])
    group_indices = np.unique(group_indices)
    group_types = get_group_type_from_group(
        item, indices=group_indices, skip_digestion=True
    )
    output = (np.array(group_types) == "ion").sum()

    return output


@arg_digest(form=form)
def get_n_waters_from_component(item, indices="all", skip_digestion=False):
    """
    Getting n waters from component in form openmm.Topology.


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
    group_indices = get_group_index_from_component(
        item, indices=indices, skip_digestion=True
    )
    group_indices = np.concatenate([np.array(ii) for ii in group_indices])
    group_indices = np.unique(group_indices)
    group_types = get_group_type_from_group(
        item, indices=group_indices, skip_digestion=True
    )
    output = (np.array(group_types) == "water").sum()

    return output


@arg_digest(form=form)
def get_n_small_molecules_from_component(item, indices="all", skip_digestion=False):
    """
    Getting n small molecules from component in form openmm.Topology.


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
    group_indices = get_group_index_from_component(
        item, indices=indices, skip_digestion=True
    )
    group_indices = np.concatenate([np.array(ii) for ii in group_indices])
    group_indices = np.unique(group_indices)
    group_types = get_group_type_from_group(
        item, indices=group_indices, skip_digestion=True
    )
    output = (np.array(group_types) == "small molecule").sum()

    return output


@arg_digest(form=form)
def get_n_lipids_from_component(item, indices="all", skip_digestion=False):
    """
    Getting n lipids from component in form openmm.Topology.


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
    group_indices = get_group_index_from_component(
        item, indices=indices, skip_digestion=True
    )
    group_indices = np.concatenate([np.array(ii) for ii in group_indices])
    group_indices = np.unique(group_indices)
    group_types = get_group_type_from_group(
        item, indices=group_indices, skip_digestion=True
    )
    output = (np.array(group_types) == "lipid").sum()

    return output


@arg_digest(form=form)
def get_n_polysaccharides_from_component(item, indices="all", skip_digestion=False):
    """
    Getting n polysaccharides from component in form openmm.Topology.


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
    group_indices = get_group_index_from_component(
        item, indices=indices, skip_digestion=True
    )
    group_indices = np.concatenate([np.array(ii) for ii in group_indices])
    group_indices = np.unique(group_indices)
    group_types = get_group_type_from_group(
        item, indices=group_indices, skip_digestion=True
    )
    output = (np.array(group_types) == "polysaccharide").sum()

    return output


@arg_digest(form=form)
def get_n_saccharides_from_component(item, indices="all", skip_digestion=False):
    """
    Getting n saccharides from component in form openmm.Topology.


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
    group_indices = get_group_index_from_component(
        item, indices=indices, skip_digestion=True
    )
    group_indices = np.concatenate([np.array(ii) for ii in group_indices])
    group_indices = np.unique(group_indices)
    group_types = get_group_type_from_group(
        item, indices=group_indices, skip_digestion=True
    )
    output = (np.array(group_types) == "saccharide").sum()

    return output


@arg_digest(form=form)
def get_n_peptides_from_component(item, indices="all", skip_digestion=False):
    """
    Getting n peptides from component in form openmm.Topology.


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
    molecule_indices = get_molecule_index_from_component(
        item, indices=indices, skip_digestion=True
    )
    molecule_indices = np.unique(molecule_indices)
    molecule_types = get_molecule_type_from_molecule(
        item, indices=molecule_indices, skip_digestion=True
    )
    output = (np.array(molecule_types) == "peptide").sum()

    return output


@arg_digest(form=form)
def get_n_proteins_from_component(item, indices="all", skip_digestion=False):
    """
    Getting n proteins from component in form openmm.Topology.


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
    molecule_indices = get_molecule_index_from_component(
        item, indices=indices, skip_digestion=True
    )
    molecule_indices = np.unique(molecule_indices)
    molecule_types = get_molecule_type_from_molecule(
        item, indices=molecule_indices, skip_digestion=True
    )
    output = (np.array(molecule_types) == "protein").sum()

    return output


@arg_digest(form=form)
def get_n_dnas_from_component(item, indices="all", skip_digestion=False):
    """
    Getting n dnas from component in form openmm.Topology.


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
    molecule_indices = get_molecule_index_from_component(
        item, indices=indices, skip_digestion=True
    )
    molecule_indices = np.unique(molecule_indices)
    molecule_types = get_molecule_type_from_molecule(
        item, indices=molecule_indices, skip_digestion=True
    )
    output = (np.array(molecule_types) == "dna").sum()

    return output


@arg_digest(form=form)
def get_n_rnas_from_component(item, indices="all", skip_digestion=False):
    """
    Getting n rnas from component in form openmm.Topology.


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
    molecule_indices = get_molecule_index_from_component(
        item, indices=indices, skip_digestion=True
    )
    molecule_indices = np.unique(molecule_indices)
    molecule_types = get_molecule_type_from_molecule(
        item, indices=molecule_indices, skip_digestion=True
    )
    output = (np.array(molecule_types) == "rna").sum()

    return output


## From molecule


@arg_digest(form=form)
def get_atom_index_from_molecule(item, indices="all", skip_digestion=False):
    """
    Getting atom index from molecule in form openmm.Topology.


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
    target_index = get_molecule_index_from_atom(item, skip_digestion=True)

    serie = pd.Series(target_index)
    groups_serie = serie.groupby(serie).apply(lambda x: x.index.tolist())
    if is_all(indices):
        output = [ii for ii in groups_serie]
    else:
        output = [groups_serie[ii] for ii in indices]

    return output


@arg_digest(form=form)
def get_atom_id_from_molecule(item, indices="all", skip_digestion=False):
    """
    Getting atom id from molecule in form openmm.Topology.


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
    target_indices = get_atom_index_from_molecule(
        item, indices=indices, skip_digestion=True
    )
    aux_unique_indices, aux_indices = np.unique(
        np.concatenate(target_indices), return_inverse=True
    )
    aux_vals = get_atom_id_from_atom(
        item, indices=aux_unique_indices, skip_digestion=True
    )
    aux_output = np.array(aux_vals)[aux_indices]
    output = []
    ii = 0
    for aux in target_indices:
        jj = ii + len(aux)
        output.append(aux_output[ii:jj].tolist())
        ii = jj

    del aux_unique_indices, aux_vals, aux_output, target_indices

    return output


@arg_digest(form=form)
def get_atom_name_from_molecule(item, indices="all", skip_digestion=False):
    """
    Getting atom name from molecule in form openmm.Topology.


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
    target_indices = get_atom_index_from_molecule(
        item, indices=indices, skip_digestion=True
    )
    aux_unique_indices, aux_indices = np.unique(
        np.concatenate(target_indices), return_inverse=True
    )
    aux_vals = get_atom_name_from_atom(
        item, indices=aux_unique_indices, skip_digestion=True
    )
    aux_output = np.array(aux_vals)[aux_indices]
    output = []
    ii = 0
    for aux in target_indices:
        jj = ii + len(aux)
        output.append(aux_output[ii:jj].tolist())
        ii = jj

    del aux_unique_indices, aux_vals, aux_output, target_indices

    return output


@arg_digest(form=form)
def get_atom_type_from_molecule(item, indices="all", skip_digestion=False):
    """
    Getting atom type from molecule in form openmm.Topology.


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
    target_indices = get_atom_index_from_molecule(
        item, indices=indices, skip_digestion=True
    )
    aux_unique_indices, aux_indices = np.unique(
        np.concatenate(target_indices), return_inverse=True
    )
    aux_vals = get_atom_type_from_atom(
        item, indices=aux_unique_indices, skip_digestion=True
    )
    aux_output = np.array(aux_vals)[aux_indices]
    output = []
    ii = 0
    for aux in target_indices:
        jj = ii + len(aux)
        output.append(aux_output[ii:jj].tolist())
        ii = jj

    del aux_unique_indices, aux_vals, aux_output, target_indices

    return output


@arg_digest(form=form)
def get_group_index_from_molecule(item, indices="all", skip_digestion=False):
    """
    Getting group index from molecule in form openmm.Topology.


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
    target_index = get_molecule_index_from_group(item, skip_digestion=True)

    serie = pd.Series(target_index)
    groups_serie = serie.groupby(serie).apply(lambda x: x.index.tolist())
    if is_all(indices):
        output = [ii for ii in groups_serie]
    else:
        output = [groups_serie[ii] for ii in indices]

    return output


@arg_digest(form=form)
def get_group_id_from_molecule(item, indices="all", skip_digestion=False):
    """
    Getting group id from molecule in form openmm.Topology.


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
    target_indices = get_group_index_from_molecule(
        item, indices=indices, skip_digestion=True
    )
    aux_unique_indices, aux_indices = np.unique(
        np.concatenate(target_indices), return_inverse=True
    )
    aux_vals = get_group_id_from_group(
        item, indices=aux_unique_indices, skip_digestion=True
    )
    aux_output = np.array(aux_vals)[aux_indices]
    output = []
    ii = 0
    for aux in target_indices:
        jj = ii + len(aux)
        output.append(aux_output[ii:jj].tolist())
        ii = jj

    del aux_unique_indices, aux_vals, aux_output, target_indices

    return output


@arg_digest(form=form)
def get_group_name_from_molecule(item, indices="all", skip_digestion=False):
    """
    Getting group name from molecule in form openmm.Topology.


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
    target_indices = get_group_index_from_molecule(
        item, indices=indices, skip_digestion=True
    )
    aux_unique_indices, aux_indices = np.unique(
        np.concatenate(target_indices), return_inverse=True
    )
    aux_vals = get_group_name_from_group(
        item, indices=aux_unique_indices, skip_digestion=True
    )
    aux_output = np.array(aux_vals)[aux_indices]
    output = []
    ii = 0
    for aux in target_indices:
        jj = ii + len(aux)
        output.append(aux_output[ii:jj].tolist())
        ii = jj

    del aux_unique_indices, aux_vals, aux_output, target_indices

    return output


@arg_digest(form=form)
def get_group_type_from_molecule(item, indices="all", skip_digestion=False):
    """
    Getting group type from molecule in form openmm.Topology.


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
    target_indices = get_group_index_from_molecule(
        item, indices=indices, skip_digestion=True
    )
    aux_unique_indices, aux_indices = np.unique(
        np.concatenate(target_indices), return_inverse=True
    )
    aux_vals = get_group_type_from_group(
        item, indices=aux_unique_indices, skip_digestion=True
    )
    aux_output = np.array(aux_vals)[aux_indices]
    output = []
    ii = 0
    for aux in target_indices:
        jj = ii + len(aux)
        output.append(aux_output[ii:jj].tolist())
        ii = jj

    del aux_unique_indices, aux_vals, aux_output, target_indices

    return output


@arg_digest(form=form)
def get_component_index_from_molecule(item, indices="all", skip_digestion=False):
    """
    Getting component index from molecule in form openmm.Topology.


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
    target_index = get_molecule_index_from_component(item, skip_digestion=True)

    serie = pd.Series(target_index)
    groups_serie = serie.groupby(serie).apply(lambda x: x.index.tolist())
    if is_all(indices):
        output = [ii for ii in groups_serie]
    else:
        output = [groups_serie[ii] for ii in indices]

    return output


@arg_digest(form=form)
def get_component_id_from_molecule(item, indices="all", skip_digestion=False):
    """
    Getting component id from molecule in form openmm.Topology.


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
    target_indices = get_component_index_from_molecule(
        item, indices=indices, skip_digestion=True
    )
    aux_unique_indices, aux_indices = np.unique(
        np.concatenate(target_indices), return_inverse=True
    )
    aux_vals = get_component_id_from_component(
        item, indices=aux_unique_indices, skip_digestion=True
    )
    aux_output = np.array(aux_vals)[aux_indices]
    output = []
    ii = 0
    for aux in target_indices:
        jj = ii + len(aux)
        output.append(aux_output[ii:jj].tolist())
        ii = jj

    del aux_unique_indices, aux_vals, aux_output, target_indices

    return output


@arg_digest(form=form)
def get_component_name_from_molecule(item, indices="all", skip_digestion=False):
    """
    Getting component name from molecule in form openmm.Topology.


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
    target_indices = get_component_index_from_molecule(
        item, indices=indices, skip_digestion=True
    )
    aux_unique_indices, aux_indices = np.unique(
        np.concatenate(target_indices), return_inverse=True
    )
    aux_vals = get_component_name_from_component(
        item, indices=aux_unique_indices, skip_digestion=True
    )
    aux_output = np.array(aux_vals)[aux_indices]
    output = []
    ii = 0
    for aux in target_indices:
        jj = ii + len(aux)
        output.append(aux_output[ii:jj].tolist())
        ii = jj

    del aux_unique_indices, aux_vals, aux_output, target_indices

    return output


@arg_digest(form=form)
def get_component_type_from_molecule(item, indices="all", skip_digestion=False):
    """
    Getting component type from molecule in form openmm.Topology.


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
    target_indices = get_component_index_from_molecule(
        item, indices=indices, skip_digestion=True
    )
    aux_unique_indices, aux_indices = np.unique(
        np.concatenate(target_indices), return_inverse=True
    )
    aux_vals = get_component_type_from_component(
        item, indices=aux_unique_indices, skip_digestion=True
    )
    aux_output = np.array(aux_vals)[aux_indices]
    output = []
    ii = 0
    for aux in target_indices:
        jj = ii + len(aux)
        output.append(aux_output[ii:jj].tolist())
        ii = jj

    del aux_unique_indices, aux_vals, aux_output, target_indices

    return output


@arg_digest(form=form)
def get_molecule_index_from_molecule(item, indices="all", skip_digestion=False):
    """
    Getting molecule index from molecule in form openmm.Topology.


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
    if is_all(indices):
        n_aux = get_n_molecules_from_system(item, skip_digestion=True)
        output = list(range(n_aux))
    else:
        output = indices

    return output


@arg_digest(form=form)
def get_molecule_id_from_molecule(item, indices="all", skip_digestion=False):
    """
    Getting molecule id from molecule in form openmm.Topology.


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
    from molsysmt.element.molecule import get_molecule_id as _get

    return _get(
        item,
        element="molecule",
        selection=indices,
        redefine_indices=True,
        skip_digestion=True,
    )


@arg_digest(form=form)
def get_molecule_name_from_molecule(item, indices="all", skip_digestion=False):
    """
    Getting molecule name from molecule in form openmm.Topology.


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
    from molsysmt.element.molecule import get_molecule_name as _get

    return _get(
        item,
        element="molecule",
        selection=indices,
        redefine_indices=True,
        skip_digestion=True,
    )


@arg_digest(form=form)
def get_molecule_type_from_molecule(item, indices="all", skip_digestion=False):
    """
    Getting molecule type from molecule in form openmm.Topology.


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
    from molsysmt.element.molecule import get_molecule_type as _get

    return _get(
        item,
        element="molecule",
        selection=indices,
        redefine_indices=True,
        skip_digestion=True,
    )


@arg_digest(form=form)
def get_entity_index_from_molecule(item, indices="all", skip_digestion=False):
    """
    Getting entity index from molecule in form openmm.Topology.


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
    atom_index_from_target = get_atom_index_from_molecule(
        item, indices=indices, skip_digestion=True
    )
    first_atom_index_from_target = np.array([ii[0] for ii in atom_index_from_target])
    output = get_entity_index_from_atom(
        item, indices=first_atom_index_from_target, skip_digestion=True
    )

    del atom_index_from_target, first_atom_index_from_target

    return output


@arg_digest(form=form)
def get_entity_id_from_molecule(item, indices="all", skip_digestion=False):
    """
    Getting entity id from molecule in form openmm.Topology.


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
    aux_indices = get_entity_index_from_molecule(
        item, indices=indices, skip_digestion=True
    )
    aux_unique_indices, aux_new_indices = np.unique(aux_indices, return_inverse=True)
    aux_vals = get_entity_id_from_entity(
        item, indices=aux_unique_indices, skip_digestion=True
    )
    output = np.array(aux_vals)[aux_new_indices]

    del aux_indices, aux_unique_indices, aux_vals, aux_new_indices

    return output.tolist()


@arg_digest(form=form)
def get_entity_name_from_molecule(item, indices="all", skip_digestion=False):
    """
    Getting entity name from molecule in form openmm.Topology.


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
    aux_indices = get_entity_index_from_molecule(
        item, indices=indices, skip_digestion=True
    )
    aux_unique_indices, aux_new_indices = np.unique(aux_indices, return_inverse=True)
    aux_vals = get_entity_name_from_entity(
        item, indices=aux_unique_indices, skip_digestion=True
    )
    output = np.array(aux_vals)[aux_new_indices]

    del aux_indices, aux_unique_indices, aux_vals, aux_new_indices

    return output.tolist()


@arg_digest(form=form)
def get_entity_type_from_molecule(item, indices="all", skip_digestion=False):
    """
    Getting entity type from molecule in form openmm.Topology.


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
    aux_indices = get_entity_index_from_molecule(
        item, indices=indices, skip_digestion=True
    )
    aux_unique_indices, aux_new_indices = np.unique(aux_indices, return_inverse=True)
    aux_vals = get_entity_type_from_entity(
        item, indices=aux_unique_indices, skip_digestion=True
    )
    output = np.array(aux_vals)[aux_new_indices]

    del aux_indices, aux_unique_indices, aux_vals, aux_new_indices

    return output.tolist()


@arg_digest(form=form)
def get_chain_index_from_molecule(item, indices="all", skip_digestion=False):
    """
    Getting chain index from molecule in form openmm.Topology.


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
    atom_index_from_target = get_atom_index_from_molecule(
        item, indices=indices, skip_digestion=True
    )
    first_atom_index_from_target = np.array([ii[0] for ii in atom_index_from_target])
    output = get_chain_index_from_atom(
        item, indices=first_atom_index_from_target, skip_digestion=True
    )

    del atom_index_from_target, first_atom_index_from_target

    return output


@arg_digest(form=form)
def get_chain_id_from_molecule(item, indices="all", skip_digestion=False):
    """
    Getting chain id from molecule in form openmm.Topology.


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
    aux_indices = get_chain_index_from_molecule(
        item, indices=indices, skip_digestion=True
    )
    aux_unique_indices, aux_new_indices = np.unique(aux_indices, return_inverse=True)
    aux_vals = get_chain_id_from_chain(
        item, indices=aux_unique_indices, skip_digestion=True
    )
    output = np.array(aux_vals)[aux_new_indices]

    del aux_indices, aux_unique_indices, aux_vals, aux_new_indices

    return output.tolist()


@arg_digest(form=form)
def get_chain_name_from_molecule(item, indices="all", skip_digestion=False):
    """
    Getting chain name from molecule in form openmm.Topology.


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
    return None


@arg_digest(form=form)
def get_chain_type_from_molecule(item, indices="all", skip_digestion=False):
    """
    Getting chain type from molecule in form openmm.Topology.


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
    aux_indices = get_chain_index_from_molecule(
        item, indices=indices, skip_digestion=True
    )
    aux_unique_indices, aux_new_indices = np.unique(aux_indices, return_inverse=True)
    aux_vals = get_chain_type_from_chain(
        item, indices=aux_unique_indices, skip_digestion=True
    )
    output = np.array(aux_vals)[aux_new_indices]

    del aux_indices, aux_unique_indices, aux_vals, aux_new_indices

    return output.tolist()


@arg_digest(form=form)
def get_bond_index_from_molecule(item, indices="all", skip_digestion=False):
    """Getting incident bond indices for selected molecules.

    Parameters
    ----------
    item : openmm.Topology
        Source of atom membership and connectivity.
    indices : list of int or 'all', default='all'
        Source molecule positions in output order, including repetitions.
    skip_digestion : bool, default=False
        Skip digestion only for validated arguments.

    Returns
    -------
    list of lists of int
        Source bond positions touching each parent, in source order.

    .. versionadded:: 1.0.0
    """
    return _read_parent_bond(form, item, "molecule", indices, "bond_index")


@arg_digest(form=form)
def get_bond_type_from_molecule(item, indices="all", skip_digestion=False):
    """Getting incident bond types for selected molecules.

    Parameters
    ----------
    item : openmm.Topology
        Source of atom membership and connectivity.
    indices : list of int or 'all', default='all'
        Source molecule positions in output order, including repetitions.
    skip_digestion : bool, default=False
        Skip digestion only for validated arguments.

    Returns
    -------
    list of lists
        Types follow the bond-axis getter, in source order.

    .. versionadded:: 1.0.0
    """
    return _read_parent_bond(form, item, "molecule", indices, "bond_type")


@arg_digest(form=form)
def get_bond_order_from_molecule(item, indices="all", skip_digestion=False):
    """Getting incident bond orders for selected molecules.

    Parameters
    ----------
    item : openmm.Topology
        Source of atom membership and connectivity.
    indices : list of int or 'all', default='all'
        Source molecule positions in output order, including repetitions.
    skip_digestion : bool, default=False
        Skip digestion only for validated arguments.

    Returns
    -------
    list of lists
        Orders follow the bond-axis getter, including missing entries.

    .. versionadded:: 1.0.0
    """
    return _read_parent_bond(form, item, "molecule", indices, "bond_order")


@arg_digest(form=form)
def get_bonded_atoms_from_molecule(item, indices="all", skip_digestion=False):
    """Getting atoms in incident bonds for selected molecules.

    Parameters
    ----------
    item : openmm.Topology
        Source of atom membership and connectivity.
    indices : list of int or 'all', default='all'
        Source molecule positions in output order, including repetitions.
    skip_digestion : bool, default=False
        Skip digestion only for validated arguments.

    Returns
    -------
    list of lists of int
        Sorted unique endpoints, including neighbors outside the parent.

    .. versionadded:: 1.0.0
    """
    return _read_parent_bond(form, item, "molecule", indices, "bonded_atoms")


@arg_digest(form=form)
def get_bonded_atom_pairs_from_molecule(item, indices="all", skip_digestion=False):
    """Getting incident bond endpoints for selected molecules.

    Parameters
    ----------
    item : openmm.Topology
        Source of atom membership and connectivity.
    indices : list of int or 'all', default='all'
        Source molecule positions in output order, including repetitions.
    skip_digestion : bool, default=False
        Skip digestion only for validated arguments.

    Returns
    -------
    list of lists of pairs
        Atom index pairs follow the original bond axis, including crossing edges.

    .. versionadded:: 1.0.0
    """
    return _read_parent_bond(form, item, "molecule", indices, "bonded_atom_pairs")


@arg_digest(form=form)
def get_inner_bond_index_from_molecule(item, indices="all", skip_digestion=False):
    """Getting internal bond indices for selected molecules.

    Parameters
    ----------
    item : openmm.Topology
        Source of atom membership and connectivity.
    indices : list of int or 'all', default='all'
        Source molecule positions in output order, including repetitions.
    skip_digestion : bool, default=False
        Skip digestion only for validated arguments.

    Returns
    -------
    list of lists of int
        Source positions of bonds with both endpoints in the parent.

    .. versionadded:: 1.0.0
    """
    return _read_parent_bond(form, item, "molecule", indices, "inner_bond_index")


@arg_digest(form=form)
def get_inner_bonded_atoms_from_molecule(item, indices="all", skip_digestion=False):
    """Getting atoms in internal bonds for selected molecules.

    Parameters
    ----------
    item : openmm.Topology
        Source of atom membership and connectivity.
    indices : list of int or 'all', default='all'
        Source molecule positions in output order, including repetitions.
    skip_digestion : bool, default=False
        Skip digestion only for validated arguments.

    Returns
    -------
    list of lists of int
        Sorted unique endpoints of bonds entirely within each parent.

    .. versionadded:: 1.0.0
    """
    return _read_parent_bond(form, item, "molecule", indices, "inner_bonded_atoms")


@arg_digest(form=form)
def get_inner_bonded_atom_pairs_from_molecule(
    item, indices="all", skip_digestion=False
):
    """Getting internal bond endpoints for selected molecules.

    Parameters
    ----------
    item : openmm.Topology
        Source of atom membership and connectivity.
    indices : list of int or 'all', default='all'
        Source molecule positions in output order, including repetitions.
    skip_digestion : bool, default=False
        Skip digestion only for validated arguments.

    Returns
    -------
    list of lists of pairs
        Each pair has both atoms in the same parent. Pairs follow source order.

    .. versionadded:: 1.0.0
    """
    return _read_parent_bond(form, item, "molecule", indices, "inner_bonded_atom_pairs")


@arg_digest(form=form)
def get_n_atoms_from_molecule(item, indices="all", skip_digestion=False):
    """
    Getting n atoms from molecule in form openmm.Topology.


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
    output = get_atom_index_from_molecule(item, indices, skip_digestion=True)
    output = [len(ii) for ii in output]

    return output


@arg_digest(form=form)
def get_n_groups_from_molecule(item, indices="all", skip_digestion=False):
    """
    Getting n groups from molecule in form openmm.Topology.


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
    output = get_group_index_from_molecule(item, indices, skip_digestion=True)
    output = [len(ii) for ii in output]

    return output


@arg_digest(form=form)
def get_n_components_from_molecule(item, indices="all", skip_digestion=False):
    """
    Getting n components from molecule in form openmm.Topology.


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
    output = get_component_index_from_molecule(item, indices, skip_digestion=True)
    output = [len(ii) for ii in output]

    return output


@arg_digest(form=form)
def get_n_molecules_from_molecule(item, indices="all", skip_digestion=False):
    """
    Getting n molecules from molecule in form openmm.Topology.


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
    if is_all(indices):
        output = get_n_molecules_from_system(item)
    else:
        output = len(indices)

    return output


@arg_digest(form=form)
def get_n_entities_from_molecule(item, indices="all", skip_digestion=False):
    """
    Getting n entities from molecule in form openmm.Topology.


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
    if is_all(indices):
        output = get_n_entities_from_system(item, skip_digestion=True)
    else:
        output = get_entity_index_from_molecule(
            item, indices=indices, skip_digestion=True
        )
        output = np.unique(output).shape[0]

    return output


@arg_digest(form=form)
def get_n_chains_from_molecule(item, indices="all", skip_digestion=False):
    """
    Getting n chains from molecule in form openmm.Topology.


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
    if is_all(indices):
        output = get_n_chains_from_system(item, skip_digestion=True)
    else:
        output = get_chain_index_from_molecule(
            item, indices=indices, skip_digestion=True
        )
        output = np.unique(output).shape[0]

    return output


@arg_digest(form=form)
def get_n_bonds_from_molecule(item, indices="all", skip_digestion=False):
    """Counting distinct incident bonds for selected molecules.

    Parameters
    ----------
    item : openmm.Topology
        Source of atom membership and connectivity.
    indices : list of int or 'all', default='all'
        Source molecule positions in output order, including repetitions.
    skip_digestion : bool, default=False
        Skip digestion only for validated arguments.

    Returns
    -------
    list of int
        Each edge counts once per parent containing either endpoint.

    .. versionadded:: 1.0.0
    """
    return _read_parent_bond(form, item, "molecule", indices, "n_bonds")


@arg_digest(form=form)
def get_n_inner_bonds_from_molecule(item, indices="all", skip_digestion=False):
    """Counting internal bonds for selected molecules.

    Parameters
    ----------
    item : openmm.Topology
        Source of atom membership and connectivity.
    indices : list of int or 'all', default='all'
        Source molecule positions in output order, including repetitions.
    skip_digestion : bool, default=False
        Skip digestion only for validated arguments.

    Returns
    -------
    list of int
        Both endpoints must belong to the same parent.

    .. versionadded:: 1.0.0
    """
    return _read_parent_bond(form, item, "molecule", indices, "n_inner_bonds")


@arg_digest(form=form)
def get_n_amino_acids_from_molecule(item, indices="all", skip_digestion=False):
    """
    Getting n amino acids from molecule in form openmm.Topology.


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
    group_indices = get_group_index_from_molecule(
        item, indices=indices, skip_digestion=True
    )
    group_indices = np.concatenate([np.array(ii) for ii in group_indices])
    group_indices = np.unique(group_indices)
    group_types = get_group_type_from_group(
        item, indices=group_indices, skip_digestion=True
    )
    output = (np.array(group_types) == "amino acid").sum()

    return output


@arg_digest(form=form)
def get_n_nucleotides_from_molecule(item, indices="all", skip_digestion=False):
    """
    Getting n nucleotides from molecule in form openmm.Topology.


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
    group_indices = get_group_index_from_molecule(
        item, indices=indices, skip_digestion=True
    )
    group_indices = np.concatenate([np.array(ii) for ii in group_indices])
    group_indices = np.unique(group_indices)
    group_types = get_group_type_from_group(
        item, indices=group_indices, skip_digestion=True
    )
    output = (np.array(group_types) == "nucleotide").sum()

    return output


@arg_digest(form=form)
def get_n_ions_from_molecule(item, indices="all", skip_digestion=False):
    """
    Getting n ions from molecule in form openmm.Topology.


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
    group_indices = get_group_index_from_molecule(
        item, indices=indices, skip_digestion=True
    )
    group_indices = np.concatenate([np.array(ii) for ii in group_indices])
    group_indices = np.unique(group_indices)
    group_types = get_group_type_from_group(
        item, indices=group_indices, skip_digestion=True
    )
    output = (np.array(group_types) == "ion").sum()

    return output


@arg_digest(form=form)
def get_n_waters_from_molecule(item, indices="all", skip_digestion=False):
    """
    Getting n waters from molecule in form openmm.Topology.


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
    group_indices = get_group_index_from_molecule(
        item, indices=indices, skip_digestion=True
    )
    group_indices = np.concatenate([np.array(ii) for ii in group_indices])
    group_indices = np.unique(group_indices)
    group_types = get_group_type_from_group(
        item, indices=group_indices, skip_digestion=True
    )
    output = (np.array(group_types) == "water").sum()

    return output


@arg_digest(form=form)
def get_n_small_molecules_from_molecule(item, indices="all", skip_digestion=False):
    """
    Getting n small molecules from molecule in form openmm.Topology.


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
    group_indices = get_group_index_from_molecule(
        item, indices=indices, skip_digestion=True
    )
    group_indices = np.concatenate([np.array(ii) for ii in group_indices])
    group_indices = np.unique(group_indices)
    group_types = get_group_type_from_group(
        item, indices=group_indices, skip_digestion=True
    )
    output = (np.array(group_types) == "small molecule").sum()

    return output


@arg_digest(form=form)
def get_n_lipids_from_molecule(item, indices="all", skip_digestion=False):
    """
    Getting n lipids from molecule in form openmm.Topology.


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
    group_indices = get_group_index_from_molecule(
        item, indices=indices, skip_digestion=True
    )
    group_indices = np.concatenate([np.array(ii) for ii in group_indices])
    group_indices = np.unique(group_indices)
    group_types = get_group_type_from_group(
        item, indices=group_indices, skip_digestion=True
    )
    output = (np.array(group_types) == "lipid").sum()

    return output


@arg_digest(form=form)
def get_n_polysaccharides_from_molecule(item, indices="all", skip_digestion=False):
    """
    Getting n polysaccharides from molecule in form openmm.Topology.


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
    group_indices = get_group_index_from_molecule(
        item, indices=indices, skip_digestion=True
    )
    group_indices = np.concatenate([np.array(ii) for ii in group_indices])
    group_indices = np.unique(group_indices)
    group_types = get_group_type_from_group(
        item, indices=group_indices, skip_digestion=True
    )
    output = (np.array(group_types) == "polysaccharide").sum()

    return output


@arg_digest(form=form)
def get_n_saccharides_from_molecule(item, indices="all", skip_digestion=False):
    """
    Getting n saccharides from molecule in form openmm.Topology.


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
    group_indices = get_group_index_from_molecule(
        item, indices=indices, skip_digestion=True
    )
    group_indices = np.concatenate([np.array(ii) for ii in group_indices])
    group_indices = np.unique(group_indices)
    group_types = get_group_type_from_group(
        item, indices=group_indices, skip_digestion=True
    )
    output = (np.array(group_types) == "saccharide").sum()

    return output


@arg_digest(form=form)
def get_n_peptides_from_molecule(item, indices="all", skip_digestion=False):
    """
    Getting n peptides from molecule in form openmm.Topology.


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
    group_types = get_molecule_type_from_molecule(
        item, indices=indices, skip_digestion=True
    )
    output = (np.array(group_types) == "peptide").sum()

    return output


@arg_digest(form=form)
def get_n_proteins_from_molecule(item, indices="all", skip_digestion=False):
    """
    Getting n proteins from molecule in form openmm.Topology.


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
    group_types = get_molecule_type_from_molecule(
        item, indices=indices, skip_digestion=True
    )
    output = (np.array(group_types) == "protein").sum()

    return output


@arg_digest(form=form)
def get_n_dnas_from_molecule(item, indices="all", skip_digestion=False):
    """
    Getting n dnas from molecule in form openmm.Topology.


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
    group_types = get_molecule_type_from_molecule(
        item, indices=indices, skip_digestion=True
    )
    output = (np.array(group_types) == "dna").sum()

    return output


@arg_digest(form=form)
def get_n_rnas_from_molecule(item, indices="all", skip_digestion=False):
    """
    Getting n rnas from molecule in form openmm.Topology.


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
    group_types = get_molecule_type_from_molecule(
        item, indices=indices, skip_digestion=True
    )
    output = (np.array(group_types) == "dna").sum()

    return output


## From entity


@arg_digest(form=form)
def get_atom_index_from_entity(item, indices="all", skip_digestion=False):
    """
    Getting atom index from entity in form openmm.Topology.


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
    target_index = get_entity_index_from_atom(item, skip_digestion=True)

    serie = pd.Series(target_index)
    groups_serie = serie.groupby(serie).apply(lambda x: x.index.tolist())
    if is_all(indices):
        output = [ii for ii in groups_serie]
    else:
        output = [groups_serie[ii] for ii in indices]

    return output


@arg_digest(form=form)
def get_atom_id_from_entity(item, indices="all", skip_digestion=False):
    """
    Getting atom id from entity in form openmm.Topology.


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
    target_indices = get_atom_index_from_entity(
        item, indices=indices, skip_digestion=True
    )
    aux_unique_indices, aux_indices = np.unique(
        np.concatenate(target_indices), return_inverse=True
    )
    aux_vals = get_atom_id_from_atom(
        item, indices=aux_unique_indices, skip_digestion=True
    )
    aux_output = np.array(aux_vals)[aux_indices]
    output = []
    ii = 0
    for aux in target_indices:
        jj = ii + len(aux)
        output.append(aux_output[ii:jj].tolist())
        ii = jj

    del aux_unique_indices, aux_vals, aux_output, target_indices

    return output


@arg_digest(form=form)
def get_atom_name_from_entity(item, indices="all", skip_digestion=False):
    """
    Getting atom name from entity in form openmm.Topology.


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
    target_indices = get_atom_index_from_entity(
        item, indices=indices, skip_digestion=True
    )
    aux_unique_indices, aux_indices = np.unique(
        np.concatenate(target_indices), return_inverse=True
    )
    aux_vals = get_atom_name_from_atom(
        item, indices=aux_unique_indices, skip_digestion=True
    )
    aux_output = np.array(aux_vals)[aux_indices]
    output = []
    ii = 0
    for aux in target_indices:
        jj = ii + len(aux)
        output.append(aux_output[ii:jj].tolist())
        ii = jj

    del aux_unique_indices, aux_vals, aux_output, target_indices

    return output


@arg_digest(form=form)
def get_atom_type_from_entity(item, indices="all", skip_digestion=False):
    """
    Getting atom type from entity in form openmm.Topology.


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
    target_indices = get_atom_index_from_entity(
        item, indices=indices, skip_digestion=True
    )
    aux_unique_indices, aux_indices = np.unique(
        np.concatenate(target_indices), return_inverse=True
    )
    aux_vals = get_atom_type_from_atom(
        item, indices=aux_unique_indices, skip_digestion=True
    )
    aux_output = np.array(aux_vals)[aux_indices]
    output = []
    ii = 0
    for aux in target_indices:
        jj = ii + len(aux)
        output.append(aux_output[ii:jj].tolist())
        ii = jj

    del aux_unique_indices, aux_vals, aux_output, target_indices

    return output


@arg_digest(form=form)
def get_group_index_from_entity(item, indices="all", skip_digestion=False):
    """
    Getting group index from entity in form openmm.Topology.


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
    target_index = get_entity_index_from_group(item, skip_digestion=True)

    serie = pd.Series(target_index)
    groups_serie = serie.groupby(serie).apply(lambda x: x.index.tolist())
    if is_all(indices):
        output = [ii for ii in groups_serie]
    else:
        output = [groups_serie[ii] for ii in indices]

    return output


@arg_digest(form=form)
def get_group_id_from_entity(item, indices="all", skip_digestion=False):
    """
    Getting group id from entity in form openmm.Topology.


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
    target_indices = get_group_index_from_entity(
        item, indices=indices, skip_digestion=True
    )
    aux_unique_indices, aux_indices = np.unique(
        np.concatenate(target_indices), return_inverse=True
    )
    aux_vals = get_group_id_from_group(
        item, indices=aux_unique_indices, skip_digestion=True
    )
    aux_output = np.array(aux_vals)[aux_indices]
    output = []
    ii = 0
    for aux in target_indices:
        jj = ii + len(aux)
        output.append(aux_output[ii:jj].tolist())
        ii = jj

    del aux_unique_indices, aux_vals, aux_output, target_indices

    return output


@arg_digest(form=form)
def get_group_name_from_entity(item, indices="all", skip_digestion=False):
    """
    Getting group name from entity in form openmm.Topology.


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
    target_indices = get_group_index_from_entity(
        item, indices=indices, skip_digestion=True
    )
    aux_unique_indices, aux_indices = np.unique(
        np.concatenate(target_indices), return_inverse=True
    )
    aux_vals = get_group_name_from_group(
        item, indices=aux_unique_indices, skip_digestion=True
    )
    aux_output = np.array(aux_vals)[aux_indices]
    output = []
    ii = 0
    for aux in target_indices:
        jj = ii + len(aux)
        output.append(aux_output[ii:jj].tolist())
        ii = jj

    del aux_unique_indices, aux_vals, aux_output, target_indices

    return output


@arg_digest(form=form)
def get_group_type_from_entity(item, indices="all", skip_digestion=False):
    """
    Getting group type from entity in form openmm.Topology.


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
    target_indices = get_group_index_from_entity(
        item, indices=indices, skip_digestion=True
    )
    aux_unique_indices, aux_indices = np.unique(
        np.concatenate(target_indices), return_inverse=True
    )
    aux_vals = get_group_type_from_group(
        item, indices=aux_unique_indices, skip_digestion=True
    )
    aux_output = np.array(aux_vals)[aux_indices]
    output = []
    ii = 0
    for aux in target_indices:
        jj = ii + len(aux)
        output.append(aux_output[ii:jj].tolist())
        ii = jj

    del aux_unique_indices, aux_vals, aux_output, target_indices

    return output


@arg_digest(form=form)
def get_component_index_from_entity(item, indices="all", skip_digestion=False):
    """
    Getting component index from entity in form openmm.Topology.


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
    target_index = get_entity_index_from_component(item, skip_digestion=True)

    serie = pd.Series(target_index)
    groups_serie = serie.groupby(serie).apply(lambda x: x.index.tolist())
    if is_all(indices):
        output = [ii for ii in groups_serie]
    else:
        output = [groups_serie[ii] for ii in indices]

    return output


@arg_digest(form=form)
def get_component_id_from_entity(item, indices="all", skip_digestion=False):
    """
    Getting component id from entity in form openmm.Topology.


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
    target_indices = get_component_index_from_entity(
        item, indices=indices, skip_digestion=True
    )
    aux_unique_indices, aux_indices = np.unique(
        np.concatenate(target_indices), return_inverse=True
    )
    aux_vals = get_component_id_from_component(
        item, indices=aux_unique_indices, skip_digestion=True
    )
    aux_output = np.array(aux_vals)[aux_indices]
    output = []
    ii = 0
    for aux in target_indices:
        jj = ii + len(aux)
        output.append(aux_output[ii:jj].tolist())
        ii = jj

    del aux_unique_indices, aux_vals, aux_output, target_indices

    return output


@arg_digest(form=form)
def get_component_name_from_entity(item, indices="all", skip_digestion=False):
    """
    Getting component name from entity in form openmm.Topology.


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
    target_indices = get_component_index_from_entity(
        item, indices=indices, skip_digestion=True
    )
    aux_unique_indices, aux_indices = np.unique(
        np.concatenate(target_indices), return_inverse=True
    )
    aux_vals = get_component_name_from_component(
        item, indices=aux_unique_indices, skip_digestion=True
    )
    aux_output = np.array(aux_vals)[aux_indices]
    output = []
    ii = 0
    for aux in target_indices:
        jj = ii + len(aux)
        output.append(aux_output[ii:jj].tolist())
        ii = jj

    del aux_unique_indices, aux_vals, aux_output, target_indices

    return output


@arg_digest(form=form)
def get_component_type_from_entity(item, indices="all", skip_digestion=False):
    """
    Getting component type from entity in form openmm.Topology.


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
    target_indices = get_component_index_from_entity(
        item, indices=indices, skip_digestion=True
    )
    aux_unique_indices, aux_indices = np.unique(
        np.concatenate(target_indices), return_inverse=True
    )
    aux_vals = get_component_type_from_component(
        item, indices=aux_unique_indices, skip_digestion=True
    )
    aux_output = np.array(aux_vals)[aux_indices]
    output = []
    ii = 0
    for aux in target_indices:
        jj = ii + len(aux)
        output.append(aux_output[ii:jj].tolist())
        ii = jj

    del aux_unique_indices, aux_vals, aux_output, target_indices

    return output


@arg_digest(form=form)
def get_molecule_index_from_entity(item, indices="all", skip_digestion=False):
    """
    Getting molecule index from entity in form openmm.Topology.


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
    target_index = get_entity_index_from_molecule(item, skip_digestion=True)

    serie = pd.Series(target_index)
    groups_serie = serie.groupby(serie).apply(lambda x: x.index.tolist())
    if is_all(indices):
        output = [ii for ii in groups_serie]
    else:
        output = [groups_serie[ii] for ii in indices]

    return output


@arg_digest(form=form)
def get_molecule_id_from_entity(item, indices="all", skip_digestion=False):
    """
    Getting molecule id from entity in form openmm.Topology.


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
    target_indices = get_molecule_index_from_entity(
        item, indices=indices, skip_digestion=True
    )
    aux_unique_indices, aux_indices = np.unique(
        np.concatenate(target_indices), return_inverse=True
    )
    aux_vals = get_molecule_id_from_molecule(
        item, indices=aux_unique_indices, skip_digestion=True
    )
    aux_output = np.array(aux_vals)[aux_indices]
    output = []
    ii = 0
    for aux in target_indices:
        jj = ii + len(aux)
        output.append(aux_output[ii:jj].tolist())
        ii = jj

    del aux_unique_indices, aux_vals, aux_output, target_indices

    return output


@arg_digest(form=form)
def get_molecule_name_from_entity(item, indices="all", skip_digestion=False):
    """
    Getting molecule name from entity in form openmm.Topology.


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
    target_indices = get_molecule_index_from_entity(
        item, indices=indices, skip_digestion=True
    )
    aux_unique_indices, aux_indices = np.unique(
        np.concatenate(target_indices), return_inverse=True
    )
    aux_vals = get_molecule_name_from_molecule(
        item, indices=aux_unique_indices, skip_digestion=True
    )
    aux_output = np.array(aux_vals)[aux_indices]
    output = []
    ii = 0
    for aux in target_indices:
        jj = ii + len(aux)
        output.append(aux_output[ii:jj].tolist())
        ii = jj

    del aux_unique_indices, aux_vals, aux_output, target_indices

    return output


@arg_digest(form=form)
def get_molecule_type_from_entity(item, indices="all", skip_digestion=False):
    """
    Getting molecule type from entity in form openmm.Topology.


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
    target_indices = get_molecule_index_from_entity(
        item, indices=indices, skip_digestion=True
    )
    aux_unique_indices, aux_indices = np.unique(
        np.concatenate(target_indices), return_inverse=True
    )
    aux_vals = get_molecule_type_from_molecule(
        item, indices=aux_unique_indices, skip_digestion=True
    )
    aux_output = np.array(aux_vals)[aux_indices]
    output = []
    ii = 0
    for aux in target_indices:
        jj = ii + len(aux)
        output.append(aux_output[ii:jj].tolist())
        ii = jj

    del aux_unique_indices, aux_vals, aux_output, target_indices

    return output


@arg_digest(form=form)
def get_entity_index_from_entity(item, indices="all", skip_digestion=False):
    """
    Getting entity index from entity in form openmm.Topology.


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
    if is_all(indices):
        n_aux = get_n_entities_from_system(item, skip_digestion=True)
        output = list(range(n_aux))
    else:
        output = indices

    return output


@arg_digest(form=form)
def get_entity_id_from_entity(item, indices="all", skip_digestion=False):
    """
    Getting entity id from entity in form openmm.Topology.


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
    from molsysmt.element.entity import get_entity_id as _get

    return _get(
        item,
        element="entity",
        selection=indices,
        redefine_indices=True,
        skip_digestion=True,
    )


@arg_digest(form=form)
def get_entity_name_from_entity(item, indices="all", skip_digestion=False):
    """
    Getting entity name from entity in form openmm.Topology.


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
    from molsysmt.element.entity import get_entity_name as _get

    return _get(
        item,
        element="entity",
        selection=indices,
        redefine_indices=True,
        skip_digestion=True,
    )


@arg_digest(form=form)
def get_entity_type_from_entity(item, indices="all", skip_digestion=False):
    """
    Getting entity type from entity in form openmm.Topology.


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
    from molsysmt.element.entity import get_entity_type as _get

    return _get(
        item,
        element="entity",
        selection=indices,
        redefine_types=True,
        skip_digestion=True,
    )


@arg_digest(form=form)
def get_chain_index_from_entity(item, indices="all", skip_digestion=False):
    """
    Getting chain index from entity in form openmm.Topology.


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
    atom_index_from_target = get_atom_index_from_entity(
        item, indices=indices, skip_digestion=True
    )
    first_atom_index_from_target = np.array([ii[0] for ii in atom_index_from_target])
    output = get_chain_index_from_atom(
        item, indices=first_atom_index_from_target, skip_digestion=True
    )

    del atom_index_from_target, first_atom_index_from_target

    return output


@arg_digest(form=form)
def get_chain_id_from_entity(item, indices="all", skip_digestion=False):
    """
    Getting chain id from entity in form openmm.Topology.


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
    aux_indices = get_chain_index_from_entity(
        item, indices=indices, skip_digestion=True
    )
    aux_unique_indices, aux_new_indices = np.unique(aux_indices, return_inverse=True)
    aux_vals = get_chain_id_from_chain(
        item, indices=aux_unique_indices, skip_digestion=True
    )
    output = np.array(aux_vals)[aux_new_indices]

    del aux_indices, aux_unique_indices, aux_vals, aux_new_indices

    return output.tolist()


@arg_digest(form=form)
def get_chain_name_from_entity(item, indices="all", skip_digestion=False):
    """
    Getting chain name from entity in form openmm.Topology.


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
    return None


@arg_digest(form=form)
def get_chain_type_from_entity(item, indices="all", skip_digestion=False):
    """
    Getting chain type from entity in form openmm.Topology.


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
    aux_indices = get_chain_index_from_entity(
        item, indices=indices, skip_digestion=True
    )
    aux_unique_indices, aux_new_indices = np.unique(aux_indices, return_inverse=True)
    aux_vals = get_chain_type_from_chain(
        item, indices=aux_unique_indices, skip_digestion=True
    )
    output = np.array(aux_vals)[aux_new_indices]

    del aux_indices, aux_unique_indices, aux_vals, aux_new_indices

    return output.tolist()


@arg_digest(form=form)
def get_bond_index_from_entity(item, indices="all", skip_digestion=False):
    """Getting incident bond indices for selected entities.

    Parameters
    ----------
    item : openmm.Topology
        Source of atom membership and connectivity.
    indices : list of int or 'all', default='all'
        Source entity positions in output order, including repetitions.
    skip_digestion : bool, default=False
        Skip digestion only for validated arguments.

    Returns
    -------
    list of lists of int
        Source bond positions touching each parent, in source order.

    .. versionadded:: 1.0.0
    """
    return _read_parent_bond(form, item, "entity", indices, "bond_index")


@arg_digest(form=form)
def get_bond_type_from_entity(item, indices="all", skip_digestion=False):
    """Getting incident bond types for selected entities.

    Parameters
    ----------
    item : openmm.Topology
        Source of atom membership and connectivity.
    indices : list of int or 'all', default='all'
        Source entity positions in output order, including repetitions.
    skip_digestion : bool, default=False
        Skip digestion only for validated arguments.

    Returns
    -------
    list of lists
        Types follow the bond-axis getter, in source order.

    .. versionadded:: 1.0.0
    """
    return _read_parent_bond(form, item, "entity", indices, "bond_type")


@arg_digest(form=form)
def get_bond_order_from_entity(item, indices="all", skip_digestion=False):
    """Getting incident bond orders for selected entities.

    Parameters
    ----------
    item : openmm.Topology
        Source of atom membership and connectivity.
    indices : list of int or 'all', default='all'
        Source entity positions in output order, including repetitions.
    skip_digestion : bool, default=False
        Skip digestion only for validated arguments.

    Returns
    -------
    list of lists
        Orders follow the bond-axis getter, including missing entries.

    .. versionadded:: 1.0.0
    """
    return _read_parent_bond(form, item, "entity", indices, "bond_order")


@arg_digest(form=form)
def get_bonded_atoms_from_entity(item, indices="all", skip_digestion=False):
    """Getting atoms in incident bonds for selected entities.

    Parameters
    ----------
    item : openmm.Topology
        Source of atom membership and connectivity.
    indices : list of int or 'all', default='all'
        Source entity positions in output order, including repetitions.
    skip_digestion : bool, default=False
        Skip digestion only for validated arguments.

    Returns
    -------
    list of lists of int
        Sorted unique endpoints, including neighbors outside the parent.

    .. versionadded:: 1.0.0
    """
    return _read_parent_bond(form, item, "entity", indices, "bonded_atoms")


@arg_digest(form=form)
def get_bonded_atom_pairs_from_entity(item, indices="all", skip_digestion=False):
    """Getting incident bond endpoints for selected entities.

    Parameters
    ----------
    item : openmm.Topology
        Source of atom membership and connectivity.
    indices : list of int or 'all', default='all'
        Source entity positions in output order, including repetitions.
    skip_digestion : bool, default=False
        Skip digestion only for validated arguments.

    Returns
    -------
    list of lists of pairs
        Atom index pairs follow the original bond axis, including crossing edges.

    .. versionadded:: 1.0.0
    """
    return _read_parent_bond(form, item, "entity", indices, "bonded_atom_pairs")


@arg_digest(form=form)
def get_inner_bond_index_from_entity(item, indices="all", skip_digestion=False):
    """Getting internal bond indices for selected entities.

    Parameters
    ----------
    item : openmm.Topology
        Source of atom membership and connectivity.
    indices : list of int or 'all', default='all'
        Source entity positions in output order, including repetitions.
    skip_digestion : bool, default=False
        Skip digestion only for validated arguments.

    Returns
    -------
    list of lists of int
        Source positions of bonds with both endpoints in the parent.

    .. versionadded:: 1.0.0
    """
    return _read_parent_bond(form, item, "entity", indices, "inner_bond_index")


@arg_digest(form=form)
def get_inner_bonded_atoms_from_entity(item, indices="all", skip_digestion=False):
    """Getting atoms in internal bonds for selected entities.

    Parameters
    ----------
    item : openmm.Topology
        Source of atom membership and connectivity.
    indices : list of int or 'all', default='all'
        Source entity positions in output order, including repetitions.
    skip_digestion : bool, default=False
        Skip digestion only for validated arguments.

    Returns
    -------
    list of lists of int
        Sorted unique endpoints of bonds entirely within each parent.

    .. versionadded:: 1.0.0
    """
    return _read_parent_bond(form, item, "entity", indices, "inner_bonded_atoms")


@arg_digest(form=form)
def get_inner_bonded_atom_pairs_from_entity(item, indices="all", skip_digestion=False):
    """Getting internal bond endpoints for selected entities.

    Parameters
    ----------
    item : openmm.Topology
        Source of atom membership and connectivity.
    indices : list of int or 'all', default='all'
        Source entity positions in output order, including repetitions.
    skip_digestion : bool, default=False
        Skip digestion only for validated arguments.

    Returns
    -------
    list of lists of pairs
        Each pair has both atoms in the same parent. Pairs follow source order.

    .. versionadded:: 1.0.0
    """
    return _read_parent_bond(form, item, "entity", indices, "inner_bonded_atom_pairs")


@arg_digest(form=form)
def get_n_atoms_from_entity(item, indices="all", skip_digestion=False):
    """
    Getting n atoms from entity in form openmm.Topology.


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
    output = get_atom_index_from_entity(item, indices, skip_digestion=True)
    output = [len(ii) for ii in output]

    return output


@arg_digest(form=form)
def get_n_groups_from_entity(item, indices="all", skip_digestion=False):
    """
    Getting n groups from entity in form openmm.Topology.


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
    output = get_group_index_from_entity(item, indices, skip_digestion=True)
    output = [len(ii) for ii in output]

    return output


@arg_digest(form=form)
def get_n_components_from_entity(item, indices="all", skip_digestion=False):
    """
    Getting n components from entity in form openmm.Topology.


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
    output = get_component_index_from_entity(item, indices, skip_digestion=True)
    output = [len(ii) for ii in output]

    return output


@arg_digest(form=form)
def get_n_molecules_from_entity(item, indices="all", skip_digestion=False):
    """
    Getting n molecules from entity in form openmm.Topology.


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
    output = get_molecule_index_from_entity(item, indices, skip_digestion=True)
    output = [len(ii) for ii in output]

    return output


@arg_digest(form=form)
def get_n_entities_from_entity(item, indices="all", skip_digestion=False):
    """
    Getting n entities from entity in form openmm.Topology.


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
    if is_all(indices):
        output = get_n_entities_from_system(item)
    else:
        output = len(indices)

    return output


@arg_digest(form=form)
def get_n_chains_from_entity(item, indices="all", skip_digestion=False):
    """
    Getting n chains from entity in form openmm.Topology.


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
    if is_all(indices):
        output = get_n_chains_from_system(item, skip_digestion=True)
    else:
        output = get_chain_index_from_entity(item, indices=indices, skip_digestion=True)
        output = np.unique(output).shape[0]

    return output


@arg_digest(form=form)
def get_n_bonds_from_entity(item, indices="all", skip_digestion=False):
    """Counting distinct incident bonds for selected entities.

    Parameters
    ----------
    item : openmm.Topology
        Source of atom membership and connectivity.
    indices : list of int or 'all', default='all'
        Source entity positions in output order, including repetitions.
    skip_digestion : bool, default=False
        Skip digestion only for validated arguments.

    Returns
    -------
    list of int
        Each edge counts once per parent containing either endpoint.

    .. versionadded:: 1.0.0
    """
    return _read_parent_bond(form, item, "entity", indices, "n_bonds")


@arg_digest(form=form)
def get_n_inner_bonds_from_entity(item, indices="all", skip_digestion=False):
    """Counting internal bonds for selected entities.

    Parameters
    ----------
    item : openmm.Topology
        Source of atom membership and connectivity.
    indices : list of int or 'all', default='all'
        Source entity positions in output order, including repetitions.
    skip_digestion : bool, default=False
        Skip digestion only for validated arguments.

    Returns
    -------
    list of int
        Both endpoints must belong to the same parent.

    .. versionadded:: 1.0.0
    """
    return _read_parent_bond(form, item, "entity", indices, "n_inner_bonds")


@arg_digest(form=form)
def get_n_amino_acids_from_entity(item, indices="all", skip_digestion=False):
    """
    Getting n amino acids from entity in form openmm.Topology.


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
    group_indices = get_group_index_from_entity(
        item, indices=indices, skip_digestion=True
    )
    group_indices = np.concatenate([np.array(ii) for ii in group_indices])
    group_indices = np.unique(group_indices)
    group_types = get_group_type_from_group(
        item, indices=group_indices, skip_digestion=True
    )
    output = (np.array(group_types) == "amino acid").sum()

    return output


@arg_digest(form=form)
def get_n_nucleotides_from_entity(item, indices="all", skip_digestion=False):
    """
    Getting n nucleotides from entity in form openmm.Topology.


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
    group_indices = get_group_index_from_entity(
        item, indices=indices, skip_digestion=True
    )
    group_indices = np.concatenate([np.array(ii) for ii in group_indices])
    group_indices = np.unique(group_indices)
    group_types = get_group_type_from_group(
        item, indices=group_indices, skip_digestion=True
    )
    output = (np.array(group_types) == "nucleotide").sum()

    return output


@arg_digest(form=form)
def get_n_ions_from_entity(item, indices="all", skip_digestion=False):
    """
    Getting n ions from entity in form openmm.Topology.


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
    group_indices = get_group_index_from_entity(
        item, indices=indices, skip_digestion=True
    )
    group_indices = np.concatenate([np.array(ii) for ii in group_indices])
    group_indices = np.unique(group_indices)
    group_types = get_group_type_from_group(
        item, indices=group_indices, skip_digestion=True
    )
    output = (np.array(group_types) == "ion").sum()

    return output


@arg_digest(form=form)
def get_n_waters_from_entity(item, indices="all", skip_digestion=False):
    """
    Getting n waters from entity in form openmm.Topology.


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
    group_indices = get_group_index_from_entity(
        item, indices=indices, skip_digestion=True
    )
    group_indices = np.concatenate([np.array(ii) for ii in group_indices])
    group_indices = np.unique(group_indices)
    group_types = get_group_type_from_group(
        item, indices=group_indices, skip_digestion=True
    )
    output = (np.array(group_types) == "water").sum()

    return output


@arg_digest(form=form)
def get_n_small_molecules_from_entity(item, indices="all", skip_digestion=False):
    """
    Getting n small molecules from entity in form openmm.Topology.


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
    group_indices = get_group_index_from_entity(
        item, indices=indices, skip_digestion=True
    )
    group_indices = np.concatenate([np.array(ii) for ii in group_indices])
    group_indices = np.unique(group_indices)
    group_types = get_group_type_from_group(
        item, indices=group_indices, skip_digestion=True
    )
    output = (np.array(group_types) == "small molecule").sum()

    return output


@arg_digest(form=form)
def get_n_lipids_from_entity(item, indices="all", skip_digestion=False):
    """
    Getting n lipids from entity in form openmm.Topology.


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
    group_indices = get_group_index_from_entity(
        item, indices=indices, skip_digestion=True
    )
    group_indices = np.concatenate([np.array(ii) for ii in group_indices])
    group_indices = np.unique(group_indices)
    group_types = get_group_type_from_group(
        item, indices=group_indices, skip_digestion=True
    )
    output = (np.array(group_types) == "lipid").sum()

    return output


@arg_digest(form=form)
def get_n_polysaccharides_from_entity(item, indices="all", skip_digestion=False):
    """
    Getting n polysaccharides from entity in form openmm.Topology.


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
    group_indices = get_group_index_from_entity(
        item, indices=indices, skip_digestion=True
    )
    group_indices = np.concatenate([np.array(ii) for ii in group_indices])
    group_indices = np.unique(group_indices)
    group_types = get_group_type_from_group(
        item, indices=group_indices, skip_digestion=True
    )
    output = (np.array(group_types) == "polysaccharide").sum()

    return output


@arg_digest(form=form)
def get_n_saccharides_from_entity(item, indices="all", skip_digestion=False):
    """
    Getting n saccharides from entity in form openmm.Topology.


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
    group_indices = get_group_index_from_entity(
        item, indices=indices, skip_digestion=True
    )
    group_indices = np.concatenate([np.array(ii) for ii in group_indices])
    group_indices = np.unique(group_indices)
    group_types = get_group_type_from_group(
        item, indices=group_indices, skip_digestion=True
    )
    output = (np.array(group_types) == "saccharide").sum()

    return output


@arg_digest(form=form)
def get_n_peptides_from_entity(item, indices="all", skip_digestion=False):
    """
    Getting n peptides from entity in form openmm.Topology.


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
    molecule_indices = get_molecule_index_from_entity(
        item, indices=indices, skip_digestion=True
    )
    molecule_indices = np.unique(
        np.concatenate([np.array(ii) for ii in molecule_indices])
    )
    molecule_types = get_molecule_type_from_molecule(
        item, indices=molecule_indices, skip_digestion=True
    )
    output = int((np.array(molecule_types) == "peptide").sum())

    return output


@arg_digest(form=form)
def get_n_proteins_from_entity(item, indices="all", skip_digestion=False):
    """
    Getting n proteins from entity in form openmm.Topology.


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
    molecule_indices = get_molecule_index_from_entity(
        item, indices=indices, skip_digestion=True
    )
    molecule_indices = np.unique(
        np.concatenate([np.array(ii) for ii in molecule_indices])
    )
    molecule_types = get_molecule_type_from_molecule(
        item, indices=molecule_indices, skip_digestion=True
    )
    output = int((np.array(molecule_types) == "protein").sum())

    return output


@arg_digest(form=form)
def get_n_dnas_from_entity(item, indices="all", skip_digestion=False):
    """
    Getting n dnas from entity in form openmm.Topology.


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
    molecule_indices = get_molecule_index_from_entity(
        item, indices=indices, skip_digestion=True
    )
    molecule_indices = np.unique(
        np.concatenate([np.array(ii) for ii in molecule_indices])
    )
    molecule_types = get_molecule_type_from_molecule(
        item, indices=molecule_indices, skip_digestion=True
    )
    output = int((np.array(molecule_types) == "dna").sum())

    return output


@arg_digest(form=form)
def get_n_rnas_from_entity(item, indices="all", skip_digestion=False):
    """
    Getting n rnas from entity in form openmm.Topology.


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
    molecule_indices = get_molecule_index_from_entity(
        item, indices=indices, skip_digestion=True
    )
    molecule_indices = np.unique(
        np.concatenate([np.array(ii) for ii in molecule_indices])
    )
    molecule_types = get_molecule_type_from_molecule(
        item, indices=molecule_indices, skip_digestion=True
    )
    output = int((np.array(molecule_types) == "rna").sum())

    return output


## From chain


@arg_digest(form=form)
def get_atom_index_from_chain(item, indices="all", skip_digestion=False):
    """
    Getting atom index from chain in form openmm.Topology.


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
    return _engine_members(item.chains(), indices)


@arg_digest(form=form)
def get_atom_id_from_chain(item, indices="all", skip_digestion=False):
    """
    Getting atom id from chain in form openmm.Topology.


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
    target_indices = get_atom_index_from_chain(
        item, indices=indices, skip_digestion=True
    )
    aux_unique_indices, aux_indices = np.unique(
        np.concatenate(target_indices), return_inverse=True
    )
    aux_vals = get_atom_id_from_atom(
        item, indices=aux_unique_indices, skip_digestion=True
    )
    aux_output = np.array(aux_vals)[aux_indices]
    output = []
    ii = 0
    for aux in target_indices:
        jj = ii + len(aux)
        output.append(aux_output[ii:jj].tolist())
        ii = jj

    del aux_unique_indices, aux_vals, aux_output, target_indices

    return output


@arg_digest(form=form)
def get_atom_name_from_chain(item, indices="all", skip_digestion=False):
    """
    Getting atom name from chain in form openmm.Topology.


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
    target_indices = get_atom_index_from_chain(
        item, indices=indices, skip_digestion=True
    )
    aux_unique_indices, aux_indices = np.unique(
        np.concatenate(target_indices), return_inverse=True
    )
    aux_vals = get_atom_name_from_atom(
        item, indices=aux_unique_indices, skip_digestion=True
    )
    aux_output = np.array(aux_vals)[aux_indices]
    output = []
    ii = 0
    for aux in target_indices:
        jj = ii + len(aux)
        output.append(aux_output[ii:jj].tolist())
        ii = jj

    del aux_unique_indices, aux_vals, aux_output, target_indices

    return output


@arg_digest(form=form)
def get_atom_type_from_chain(item, indices="all", skip_digestion=False):
    """
    Getting atom type from chain in form openmm.Topology.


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
    target_indices = get_atom_index_from_chain(
        item, indices=indices, skip_digestion=True
    )
    aux_unique_indices, aux_indices = np.unique(
        np.concatenate(target_indices), return_inverse=True
    )
    aux_vals = get_atom_type_from_atom(
        item, indices=aux_unique_indices, skip_digestion=True
    )
    aux_output = np.array(aux_vals)[aux_indices]
    output = []
    ii = 0
    for aux in target_indices:
        jj = ii + len(aux)
        output.append(aux_output[ii:jj].tolist())
        ii = jj

    del aux_unique_indices, aux_vals, aux_output, target_indices

    return output


@arg_digest(form=form)
def get_group_index_from_chain(item, indices="all", skip_digestion=False):
    """
    Getting group index from chain in form openmm.Topology.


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
    target_index = get_chain_index_from_group(item, skip_digestion=True)

    serie = pd.Series(target_index)
    groups_serie = serie.groupby(serie).apply(lambda x: x.index.tolist())
    if is_all(indices):
        output = [ii for ii in groups_serie]
    else:
        output = [groups_serie[ii] for ii in indices]

    return output


@arg_digest(form=form)
def get_group_id_from_chain(item, indices="all", skip_digestion=False):
    """
    Getting group id from chain in form openmm.Topology.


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
    target_indices = get_group_index_from_chain(
        item, indices=indices, skip_digestion=True
    )
    aux_unique_indices, aux_indices = np.unique(
        np.concatenate(target_indices), return_inverse=True
    )
    aux_vals = get_group_id_from_group(
        item, indices=aux_unique_indices, skip_digestion=True
    )
    aux_output = np.array(aux_vals)[aux_indices]
    output = []
    ii = 0
    for aux in target_indices:
        jj = ii + len(aux)
        output.append(aux_output[ii:jj].tolist())
        ii = jj

    del aux_unique_indices, aux_vals, aux_output, target_indices

    return output


@arg_digest(form=form)
def get_group_name_from_chain(item, indices="all", skip_digestion=False):
    """
    Getting group name from chain in form openmm.Topology.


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
    target_indices = get_group_index_from_chain(
        item, indices=indices, skip_digestion=True
    )
    aux_unique_indices, aux_indices = np.unique(
        np.concatenate(target_indices), return_inverse=True
    )
    aux_vals = get_group_name_from_group(
        item, indices=aux_unique_indices, skip_digestion=True
    )
    aux_output = np.array(aux_vals)[aux_indices]
    output = []
    ii = 0
    for aux in target_indices:
        jj = ii + len(aux)
        output.append(aux_output[ii:jj].tolist())
        ii = jj

    del aux_unique_indices, aux_vals, aux_output, target_indices

    return output


@arg_digest(form=form)
def get_group_type_from_chain(item, indices="all", skip_digestion=False):
    """
    Getting group type from chain in form openmm.Topology.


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
    target_indices = get_group_index_from_chain(
        item, indices=indices, skip_digestion=True
    )
    aux_unique_indices, aux_indices = np.unique(
        np.concatenate(target_indices), return_inverse=True
    )
    aux_vals = get_group_type_from_group(
        item, indices=aux_unique_indices, skip_digestion=True
    )
    aux_output = np.array(aux_vals)[aux_indices]
    output = []
    ii = 0
    for aux in target_indices:
        jj = ii + len(aux)
        output.append(aux_output[ii:jj].tolist())
        ii = jj

    del aux_unique_indices, aux_vals, aux_output, target_indices

    return output


@arg_digest(form=form)
def get_component_index_from_chain(item, indices="all", skip_digestion=False):
    """
    Getting component index from chain in form openmm.Topology.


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
    target_index = get_chain_index_from_component(item, skip_digestion=True)

    serie = pd.Series(target_index)
    groups_serie = serie.groupby(serie).apply(lambda x: x.index.tolist())
    if is_all(indices):
        output = [ii for ii in groups_serie]
    else:
        output = [groups_serie[ii] for ii in indices]

    return output


@arg_digest(form=form)
def get_component_id_from_chain(item, indices="all", skip_digestion=False):
    """
    Getting component id from chain in form openmm.Topology.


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
    target_indices = get_component_index_from_chain(
        item, indices=indices, skip_digestion=True
    )
    aux_unique_indices, aux_indices = np.unique(
        np.concatenate(target_indices), return_inverse=True
    )
    aux_vals = get_component_id_from_component(
        item, indices=aux_unique_indices, skip_digestion=True
    )
    aux_output = np.array(aux_vals)[aux_indices]
    output = []
    ii = 0
    for aux in target_indices:
        jj = ii + len(aux)
        output.append(aux_output[ii:jj].tolist())
        ii = jj

    del aux_unique_indices, aux_vals, aux_output, target_indices

    return output


@arg_digest(form=form)
def get_component_name_from_chain(item, indices="all", skip_digestion=False):
    """
    Getting component name from chain in form openmm.Topology.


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
    target_indices = get_component_index_from_chain(
        item, indices=indices, skip_digestion=True
    )
    aux_unique_indices, aux_indices = np.unique(
        np.concatenate(target_indices), return_inverse=True
    )
    aux_vals = get_component_name_from_component(
        item, indices=aux_unique_indices, skip_digestion=True
    )
    aux_output = np.array(aux_vals)[aux_indices]
    output = []
    ii = 0
    for aux in target_indices:
        jj = ii + len(aux)
        output.append(aux_output[ii:jj].tolist())
        ii = jj

    del aux_unique_indices, aux_vals, aux_output, target_indices

    return output


@arg_digest(form=form)
def get_component_type_from_chain(item, indices="all", skip_digestion=False):
    """
    Getting component type from chain in form openmm.Topology.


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
    target_indices = get_component_index_from_chain(
        item, indices=indices, skip_digestion=True
    )
    aux_unique_indices, aux_indices = np.unique(
        np.concatenate(target_indices), return_inverse=True
    )
    aux_vals = get_component_type_from_component(
        item, indices=aux_unique_indices, skip_digestion=True
    )
    aux_output = np.array(aux_vals)[aux_indices]
    output = []
    ii = 0
    for aux in target_indices:
        jj = ii + len(aux)
        output.append(aux_output[ii:jj].tolist())
        ii = jj

    del aux_unique_indices, aux_vals, aux_output, target_indices

    return output


@arg_digest(form=form)
def get_molecule_index_from_chain(item, indices="all", skip_digestion=False):
    """
    Getting molecule index from chain in form openmm.Topology.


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
    target_index = get_chain_index_from_molecule(item, skip_digestion=True)

    serie = pd.Series(target_index)
    groups_serie = serie.groupby(serie).apply(lambda x: x.index.tolist())
    if is_all(indices):
        output = [ii for ii in groups_serie]
    else:
        output = [groups_serie[ii] for ii in indices]

    return output


@arg_digest(form=form)
def get_molecule_id_from_chain(item, indices="all", skip_digestion=False):
    """
    Getting molecule id from chain in form openmm.Topology.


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
    target_indices = get_molecule_index_from_chain(
        item, indices=indices, skip_digestion=True
    )
    aux_unique_indices, aux_indices = np.unique(
        np.concatenate(target_indices), return_inverse=True
    )
    aux_vals = get_molecule_id_from_molecule(
        item, indices=aux_unique_indices, skip_digestion=True
    )
    aux_output = np.array(aux_vals)[aux_indices]
    output = []
    ii = 0
    for aux in target_indices:
        jj = ii + len(aux)
        output.append(aux_output[ii:jj].tolist())
        ii = jj

    del aux_unique_indices, aux_vals, aux_output, target_indices

    return output


@arg_digest(form=form)
def get_molecule_name_from_chain(item, indices="all", skip_digestion=False):
    """
    Getting molecule name from chain in form openmm.Topology.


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
    target_indices = get_molecule_index_from_chain(
        item, indices=indices, skip_digestion=True
    )
    aux_unique_indices, aux_indices = np.unique(
        np.concatenate(target_indices), return_inverse=True
    )
    aux_vals = get_molecule_name_from_molecule(
        item, indices=aux_unique_indices, skip_digestion=True
    )
    aux_output = np.array(aux_vals)[aux_indices]
    output = []
    ii = 0
    for aux in target_indices:
        jj = ii + len(aux)
        output.append(aux_output[ii:jj].tolist())
        ii = jj

    del aux_unique_indices, aux_vals, aux_output, target_indices

    return output


@arg_digest(form=form)
def get_molecule_type_from_chain(item, indices="all", skip_digestion=False):
    """
    Getting molecule type from chain in form openmm.Topology.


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
    target_indices = get_molecule_index_from_chain(
        item, indices=indices, skip_digestion=True
    )
    aux_unique_indices, aux_indices = np.unique(
        np.concatenate(target_indices), return_inverse=True
    )
    aux_vals = get_molecule_type_from_molecule(
        item, indices=aux_unique_indices, skip_digestion=True
    )
    aux_output = np.array(aux_vals)[aux_indices]
    output = []
    ii = 0
    for aux in target_indices:
        jj = ii + len(aux)
        output.append(aux_output[ii:jj].tolist())
        ii = jj

    del aux_unique_indices, aux_vals, aux_output, target_indices

    return output


@arg_digest(form=form)
def get_entity_index_from_chain(item, indices="all", skip_digestion=False):
    """
    Getting entity index from chain in form openmm.Topology.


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
    target_index = get_chain_index_from_entity(item, skip_digestion=True)

    serie = pd.Series(target_index)
    groups_serie = serie.groupby(serie).apply(lambda x: x.index.tolist())
    if is_all(indices):
        output = [ii for ii in groups_serie]
    else:
        output = [groups_serie[ii] for ii in indices]

    return output


@arg_digest(form=form)
def get_entity_id_from_chain(item, indices="all", skip_digestion=False):
    """
    Getting entity id from chain in form openmm.Topology.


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
    target_indices = get_entity_index_from_chain(
        item, indices=indices, skip_digestion=True
    )
    aux_unique_indices, aux_indices = np.unique(
        np.concatenate(target_indices), return_inverse=True
    )
    aux_vals = get_entity_id_from_entity(
        item, indices=aux_unique_indices, skip_digestion=True
    )
    aux_output = np.array(aux_vals)[aux_indices]
    output = []
    ii = 0
    for aux in target_indices:
        jj = ii + len(aux)
        output.append(aux_output[ii:jj].tolist())
        ii = jj

    del aux_unique_indices, aux_vals, aux_output, target_indices

    return output


@arg_digest(form=form)
def get_entity_name_from_chain(item, indices="all", skip_digestion=False):
    """
    Getting entity name from chain in form openmm.Topology.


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
    target_indices = get_entity_index_from_chain(
        item, indices=indices, skip_digestion=True
    )
    aux_unique_indices, aux_indices = np.unique(
        np.concatenate(target_indices), return_inverse=True
    )
    aux_vals = get_entity_name_from_entity(
        item, indices=aux_unique_indices, skip_digestion=True
    )
    aux_output = np.array(aux_vals)[aux_indices]
    output = []
    ii = 0
    for aux in target_indices:
        jj = ii + len(aux)
        output.append(aux_output[ii:jj].tolist())
        ii = jj

    del aux_unique_indices, aux_vals, aux_output, target_indices

    return output


@arg_digest(form=form)
def get_entity_type_from_chain(item, indices="all", skip_digestion=False):
    """
    Getting entity type from chain in form openmm.Topology.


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
    target_indices = get_entity_index_from_chain(
        item, indices=indices, skip_digestion=True
    )
    aux_unique_indices, aux_indices = np.unique(
        np.concatenate(target_indices), return_inverse=True
    )
    aux_vals = get_entity_type_from_entity(
        item, indices=aux_unique_indices, skip_digestion=True
    )
    aux_output = np.array(aux_vals)[aux_indices]
    output = []
    ii = 0
    for aux in target_indices:
        jj = ii + len(aux)
        output.append(aux_output[ii:jj].tolist())
        ii = jj

    del aux_unique_indices, aux_vals, aux_output, target_indices

    return output


@arg_digest(form=form)
def get_chain_index_from_chain(item, indices="all", skip_digestion=False):
    """
    Getting chain index from chain in form openmm.Topology.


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
    if is_all(indices):
        n_aux = get_n_chains_from_system(item, skip_digestion=True)
        output = list(range(n_aux))
    else:
        output = indices

    return output


@arg_digest(form=form)
def get_chain_id_from_chain(item, indices="all", skip_digestion=False):
    """
    Getting chain id from chain in form openmm.Topology.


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
    chains = list(item.chains())
    if is_all(indices):
        output = [chain.id for chain in chains]
    else:
        output = [chains[ii].id for ii in indices]
    del chains

    return output


@arg_digest(form=form)
def get_chain_name_from_chain(item, indices="all", skip_digestion=False):
    """
    Getting chain name from chain in form openmm.Topology.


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
    return None


@arg_digest(form=form)
def get_chain_type_from_chain(item, indices="all", skip_digestion=False):
    """
    Getting chain type from chain in form openmm.Topology.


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
    from molsysmt.element.chain import get_chain_type

    output = get_chain_type(
        item, element="chain", selection=indices, redefine_types=True
    )

    return output


@arg_digest(form=form)
def get_bond_index_from_chain(item, indices="all", skip_digestion=False):
    """Getting incident bond indices for selected chains.

    Parameters
    ----------
    item : openmm.Topology
        Source of atom membership and connectivity.
    indices : list of int or 'all', default='all'
        Source chain positions in output order, including repetitions.
    skip_digestion : bool, default=False
        Skip digestion only for validated arguments.

    Returns
    -------
    list of lists of int
        Source bond positions touching each parent, in source order.

    .. versionadded:: 1.0.0
    """
    return _read_parent_bond(form, item, "chain", indices, "bond_index")


@arg_digest(form=form)
def get_bond_type_from_chain(item, indices="all", skip_digestion=False):
    """Getting incident bond types for selected chains.

    Parameters
    ----------
    item : openmm.Topology
        Source of atom membership and connectivity.
    indices : list of int or 'all', default='all'
        Source chain positions in output order, including repetitions.
    skip_digestion : bool, default=False
        Skip digestion only for validated arguments.

    Returns
    -------
    list of lists
        Types follow the bond-axis getter, in source order.

    .. versionadded:: 1.0.0
    """
    return _read_parent_bond(form, item, "chain", indices, "bond_type")


@arg_digest(form=form)
def get_bond_order_from_chain(item, indices="all", skip_digestion=False):
    """Getting incident bond orders for selected chains.

    Parameters
    ----------
    item : openmm.Topology
        Source of atom membership and connectivity.
    indices : list of int or 'all', default='all'
        Source chain positions in output order, including repetitions.
    skip_digestion : bool, default=False
        Skip digestion only for validated arguments.

    Returns
    -------
    list of lists
        Orders follow the bond-axis getter, including missing entries.

    .. versionadded:: 1.0.0
    """
    return _read_parent_bond(form, item, "chain", indices, "bond_order")


@arg_digest(form=form)
def get_bonded_atoms_from_chain(item, indices="all", skip_digestion=False):
    """Getting atoms in incident bonds for selected chains.

    Parameters
    ----------
    item : openmm.Topology
        Source of atom membership and connectivity.
    indices : list of int or 'all', default='all'
        Source chain positions in output order, including repetitions.
    skip_digestion : bool, default=False
        Skip digestion only for validated arguments.

    Returns
    -------
    list of lists of int
        Sorted unique endpoints, including neighbors outside the parent.

    .. versionadded:: 1.0.0
    """
    return _read_parent_bond(form, item, "chain", indices, "bonded_atoms")


@arg_digest(form=form)
def get_bonded_atom_pairs_from_chain(item, indices="all", skip_digestion=False):
    """Getting incident bond endpoints for selected chains.

    Parameters
    ----------
    item : openmm.Topology
        Source of atom membership and connectivity.
    indices : list of int or 'all', default='all'
        Source chain positions in output order, including repetitions.
    skip_digestion : bool, default=False
        Skip digestion only for validated arguments.

    Returns
    -------
    list of lists of pairs
        Atom index pairs follow the original bond axis, including crossing edges.

    .. versionadded:: 1.0.0
    """
    return _read_parent_bond(form, item, "chain", indices, "bonded_atom_pairs")


@arg_digest(form=form)
def get_inner_bond_index_from_chain(item, indices="all", skip_digestion=False):
    """Getting internal bond indices for selected chains.

    Parameters
    ----------
    item : openmm.Topology
        Source of atom membership and connectivity.
    indices : list of int or 'all', default='all'
        Source chain positions in output order, including repetitions.
    skip_digestion : bool, default=False
        Skip digestion only for validated arguments.

    Returns
    -------
    list of lists of int
        Source positions of bonds with both endpoints in the parent.

    .. versionadded:: 1.0.0
    """
    return _read_parent_bond(form, item, "chain", indices, "inner_bond_index")


@arg_digest(form=form)
def get_inner_bonded_atoms_from_chain(item, indices="all", skip_digestion=False):
    """Getting atoms in internal bonds for selected chains.

    Parameters
    ----------
    item : openmm.Topology
        Source of atom membership and connectivity.
    indices : list of int or 'all', default='all'
        Source chain positions in output order, including repetitions.
    skip_digestion : bool, default=False
        Skip digestion only for validated arguments.

    Returns
    -------
    list of lists of int
        Sorted unique endpoints of bonds entirely within each parent.

    .. versionadded:: 1.0.0
    """
    return _read_parent_bond(form, item, "chain", indices, "inner_bonded_atoms")


@arg_digest(form=form)
def get_inner_bonded_atom_pairs_from_chain(item, indices="all", skip_digestion=False):
    """Getting internal bond endpoints for selected chains.

    Parameters
    ----------
    item : openmm.Topology
        Source of atom membership and connectivity.
    indices : list of int or 'all', default='all'
        Source chain positions in output order, including repetitions.
    skip_digestion : bool, default=False
        Skip digestion only for validated arguments.

    Returns
    -------
    list of lists of pairs
        Each pair has both atoms in the same parent. Pairs follow source order.

    .. versionadded:: 1.0.0
    """
    return _read_parent_bond(form, item, "chain", indices, "inner_bonded_atom_pairs")


@arg_digest(form=form)
def get_n_atoms_from_chain(item, indices="all", skip_digestion=False):
    """
    Getting n atoms from chain in form openmm.Topology.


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
    output = get_atom_index_from_chain(item, indices, skip_digestion=True)
    output = [len(ii) for ii in output]

    return output


@arg_digest(form=form)
def get_n_groups_from_chain(item, indices="all", skip_digestion=False):
    """
    Getting n groups from chain in form openmm.Topology.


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
    output = get_group_index_from_chain(item, indices, skip_digestion=True)
    output = [len(ii) for ii in output]

    return output


@arg_digest(form=form)
def get_n_components_from_chain(item, indices="all", skip_digestion=False):
    """
    Getting n components from chain in form openmm.Topology.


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
    output = get_component_index_from_chain(item, indices, skip_digestion=True)
    output = [len(ii) for ii in output]

    return output


@arg_digest(form=form)
def get_n_molecules_from_chain(item, indices="all", skip_digestion=False):
    """
    Getting n molecules from chain in form openmm.Topology.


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
    output = get_molecule_index_from_chain(item, indices, skip_digestion=True)
    output = [len(ii) for ii in output]

    return output


@arg_digest(form=form)
def get_n_entities_from_chain(item, indices="all", skip_digestion=False):
    """
    Getting n entities from chain in form openmm.Topology.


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
    output = get_entity_index_from_chain(item, indices, skip_digestion=True)
    output = [len(ii) for ii in output]

    return output


@arg_digest(form=form)
def get_n_chains_from_chain(item, indices="all", skip_digestion=False):
    """
    Getting n chains from chain in form openmm.Topology.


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
    if is_all(indices):
        output = get_n_chains_from_system(item)
    else:
        output = len(indices)

    return output


@arg_digest(form=form)
def get_n_bonds_from_chain(item, indices="all", skip_digestion=False):
    """Counting distinct incident bonds for selected chains.

    Parameters
    ----------
    item : openmm.Topology
        Source of atom membership and connectivity.
    indices : list of int or 'all', default='all'
        Source chain positions in output order, including repetitions.
    skip_digestion : bool, default=False
        Skip digestion only for validated arguments.

    Returns
    -------
    list of int
        Each edge counts once per parent containing either endpoint.

    .. versionadded:: 1.0.0
    """
    return _read_parent_bond(form, item, "chain", indices, "n_bonds")


@arg_digest(form=form)
def get_n_inner_bonds_from_chain(item, indices="all", skip_digestion=False):
    """Counting internal bonds for selected chains.

    Parameters
    ----------
    item : openmm.Topology
        Source of atom membership and connectivity.
    indices : list of int or 'all', default='all'
        Source chain positions in output order, including repetitions.
    skip_digestion : bool, default=False
        Skip digestion only for validated arguments.

    Returns
    -------
    list of int
        Both endpoints must belong to the same parent.

    .. versionadded:: 1.0.0
    """
    return _read_parent_bond(form, item, "chain", indices, "n_inner_bonds")


@arg_digest(form=form)
def get_n_amino_acids_from_chain(item, indices="all", skip_digestion=False):
    """
    Getting n amino acids from chain in form openmm.Topology.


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
    group_indices = get_group_index_from_chain(
        item, indices=indices, skip_digestion=True
    )
    group_indices = np.concatenate([np.array(ii) for ii in group_indices])
    group_indices = np.unique(group_indices)
    group_types = get_group_type_from_group(
        item, indices=group_indices, skip_digestion=True
    )
    output = (np.array(group_types) == "amino acid").sum()

    return output


@arg_digest(form=form)
def get_n_nucleotides_from_chain(item, indices="all", skip_digestion=False):
    """
    Getting n nucleotides from chain in form openmm.Topology.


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
    group_indices = get_group_index_from_chain(
        item, indices=indices, skip_digestion=True
    )
    group_indices = np.concatenate([np.array(ii) for ii in group_indices])
    group_indices = np.unique(group_indices)
    group_types = get_group_type_from_group(
        item, indices=group_indices, skip_digestion=True
    )
    output = (np.array(group_types) == "nucleotide").sum()

    return output


@arg_digest(form=form)
def get_n_ions_from_chain(item, indices="all", skip_digestion=False):
    """
    Getting n ions from chain in form openmm.Topology.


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
    group_indices = get_group_index_from_chain(
        item, indices=indices, skip_digestion=True
    )
    group_indices = np.concatenate([np.array(ii) for ii in group_indices])
    group_indices = np.unique(group_indices)
    group_types = get_group_type_from_group(
        item, indices=group_indices, skip_digestion=True
    )
    output = (np.array(group_types) == "ion").sum()

    return output


@arg_digest(form=form)
def get_n_waters_from_chain(item, indices="all", skip_digestion=False):
    """
    Getting n waters from chain in form openmm.Topology.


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
    group_indices = get_group_index_from_chain(
        item, indices=indices, skip_digestion=True
    )
    group_indices = np.concatenate([np.array(ii) for ii in group_indices])
    group_indices = np.unique(group_indices)
    group_types = get_group_type_from_group(
        item, indices=group_indices, skip_digestion=True
    )
    output = (np.array(group_types) == "water").sum()

    return output


@arg_digest(form=form)
def get_n_small_molecules_from_chain(item, indices="all", skip_digestion=False):
    """
    Getting n small molecules from chain in form openmm.Topology.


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
    group_indices = get_group_index_from_chain(
        item, indices=indices, skip_digestion=True
    )
    group_indices = np.concatenate([np.array(ii) for ii in group_indices])
    group_indices = np.unique(group_indices)
    group_types = get_group_type_from_group(
        item, indices=group_indices, skip_digestion=True
    )
    output = (np.array(group_types) == "small molecule").sum()

    return output


@arg_digest(form=form)
def get_n_lipids_from_chain(item, indices="all", skip_digestion=False):
    """
    Getting n lipids from chain in form openmm.Topology.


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
    group_indices = get_group_index_from_chain(
        item, indices=indices, skip_digestion=True
    )
    group_indices = np.concatenate([np.array(ii) for ii in group_indices])
    group_indices = np.unique(group_indices)
    group_types = get_group_type_from_group(
        item, indices=group_indices, skip_digestion=True
    )
    output = (np.array(group_types) == "lipid").sum()

    return output


@arg_digest(form=form)
def get_n_polysaccharides_from_chain(item, indices="all", skip_digestion=False):
    """
    Getting n polysaccharides from chain in form openmm.Topology.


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
    group_indices = get_group_index_from_chain(
        item, indices=indices, skip_digestion=True
    )
    group_indices = np.concatenate([np.array(ii) for ii in group_indices])
    group_indices = np.unique(group_indices)
    group_types = get_group_type_from_group(
        item, indices=group_indices, skip_digestion=True
    )
    output = (np.array(group_types) == "polysaccharide").sum()

    return output


@arg_digest(form=form)
def get_n_saccharides_from_chain(item, indices="all", skip_digestion=False):
    """
    Getting n saccharides from chain in form openmm.Topology.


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
    group_indices = get_group_index_from_chain(
        item, indices=indices, skip_digestion=True
    )
    group_indices = np.concatenate([np.array(ii) for ii in group_indices])
    group_indices = np.unique(group_indices)
    group_types = get_group_type_from_group(
        item, indices=group_indices, skip_digestion=True
    )
    output = (np.array(group_types) == "saccharide").sum()

    return output


@arg_digest(form=form)
def get_n_peptides_from_chain(item, indices="all", skip_digestion=False):
    """
    Getting n peptides from chain in form openmm.Topology.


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
    molecule_indices = get_molecule_index_from_chain(
        item, indices=indices, skip_digestion=True
    )
    molecule_indices = np.unique(
        np.concatenate([np.array(ii) for ii in molecule_indices])
    )
    molecule_types = get_molecule_type_from_molecule(
        item, indices=molecule_indices, skip_digestion=True
    )
    output = int((np.array(molecule_types) == "peptide").sum())

    return output


@arg_digest(form=form)
def get_n_proteins_from_chain(item, indices="all", skip_digestion=False):
    """
    Getting n proteins from chain in form openmm.Topology.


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
    molecule_indices = get_molecule_index_from_chain(
        item, indices=indices, skip_digestion=True
    )
    molecule_indices = np.unique(
        np.concatenate([np.array(ii) for ii in molecule_indices])
    )
    molecule_types = get_molecule_type_from_molecule(
        item, indices=molecule_indices, skip_digestion=True
    )
    output = int((np.array(molecule_types) == "protein").sum())

    return output


@arg_digest(form=form)
def get_n_dnas_from_chain(item, indices="all", skip_digestion=False):
    """
    Getting n dnas from chain in form openmm.Topology.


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
    molecule_indices = get_molecule_index_from_chain(
        item, indices=indices, skip_digestion=True
    )
    molecule_indices = np.unique(
        np.concatenate([np.array(ii) for ii in molecule_indices])
    )
    molecule_types = get_molecule_type_from_molecule(
        item, indices=molecule_indices, skip_digestion=True
    )
    output = int((np.array(molecule_types) == "dna").sum())

    return output


@arg_digest(form=form)
def get_n_rnas_from_chain(item, indices="all", skip_digestion=False):
    """
    Getting n rnas from chain in form openmm.Topology.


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
    molecule_indices = get_molecule_index_from_chain(
        item, indices=indices, skip_digestion=True
    )
    molecule_indices = np.unique(
        np.concatenate([np.array(ii) for ii in molecule_indices])
    )
    molecule_types = get_molecule_type_from_molecule(
        item, indices=molecule_indices, skip_digestion=True
    )
    output = int((np.array(molecule_types) == "rna").sum())

    return output


## From bond


@arg_digest(form=form)
def get_bond_index_from_bond(item, indices="all", skip_digestion=False):
    """
    Getting bond index from bond in form openmm.Topology.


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
    if is_all(indices):
        n_aux = get_n_bonds_from_system(item, skip_digestion=True)
        output = np.arange(n_aux, dtype=int).tolist()
    else:
        output = list(indices)

    return output


## From bond


@arg_digest(form=form)
def get_bond_order_from_bond(item, indices="all", skip_digestion=False):
    """
    Getting bond order from bond in form openmm.Topology.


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
    tmp_indices = get_bond_index_from_bond(item, indices=indices, skip_digestion=True)
    bond = list(item.bonds())
    output = [bond[ii].order for ii in tmp_indices]
    del bond

    return output


@arg_digest(form=form)
def get_bond_type_from_bond(item, indices="all", skip_digestion=False):
    """
    Getting bond type from bond in form openmm.Topology.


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
    tmp_indices = get_bond_index_from_bond(item, indices=indices, skip_digestion=True)
    bond = list(item.bonds())
    output = [bond[ii].type for ii in tmp_indices]
    del bond

    return output


@arg_digest(form=form)
def get_bonded_atoms_from_bond(item, indices="all", skip_digestion=False):
    """
    Getting bonded atoms from bond in form openmm.Topology.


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
    tmp_indices = get_bond_index_from_bond(item, indices=indices, skip_digestion=True)
    bond = list(item.bonds())
    atom_set = set()
    for ii in tmp_indices:
        atom_set.add(bond[ii].atom1.index)
        atom_set.add(bond[ii].atom2.index)
    del bond

    return sorted(atom_set)


@arg_digest(form=form)
def get_bonded_atom_pairs_from_bond(item, indices="all", skip_digestion=False):
    """
    Getting bonded atom pairs from bond in form openmm.Topology.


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
    tmp_indices = get_bond_index_from_bond(item, indices=indices, skip_digestion=True)
    bond = list(item.bonds())
    output = [
        sorted([bond[ii].atom1.index, bond[ii].atom2.index]) for ii in tmp_indices
    ]
    del bond

    return output


@arg_digest(form=form)
def get_n_bonds_from_bond(item, indices="all", skip_digestion=False):
    """
    Getting n bonds from bond in form openmm.Topology.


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
    if is_all(indices):
        n_aux = get_n_bonds_from_system(item, skip_digestion=True)
        output = n_aux
    else:
        output = len(indices)

    return output


## From system


@arg_digest(form=form)
def get_n_atoms_from_system(item, skip_digestion=False):
    """
    Getting n atoms from system in form openmm.Topology.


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
    return item.getNumAtoms()


@arg_digest(form=form)
def get_n_groups_from_system(item, skip_digestion=False):
    """
    Getting n groups from system in form openmm.Topology.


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
    return item.getNumResidues()


@arg_digest(form=form)
def get_n_components_from_system(item, skip_digestion=False):
    """
    Getting n components from system in form openmm.Topology.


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
    component_index_from_atom = get_component_index_from_atom(
        item, indices="all", skip_digestion=True
    )

    if len(component_index_from_atom) == 0 or component_index_from_atom[0] is None:
        n_components = 0
    else:
        output = np.unique(component_index_from_atom)
        n_components = output.shape[0]

    return n_components


@arg_digest(form=form)
def get_n_molecules_from_system(item, skip_digestion=False):
    """
    Getting n molecules from system in form openmm.Topology.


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
    molecule_index_from_atom = get_molecule_index_from_atom(item, skip_digestion=True)
    if len(molecule_index_from_atom) == 0 or molecule_index_from_atom[0] is None:
        n_molecules = 0
    else:
        output = np.unique(molecule_index_from_atom)
        n_molecules = output.shape[0]
    return n_molecules


@arg_digest(form=form)
def get_n_entities_from_system(item, skip_digestion=False):
    """
    Getting n entities from system in form openmm.Topology.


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
    entity_index_from_atom = get_entity_index_from_atom(item, skip_digestion=True)
    if len(entity_index_from_atom) == 0 or entity_index_from_atom[0] is None:
        n_entities = 0
    else:
        output = np.unique(entity_index_from_atom)
        n_entities = output.shape[0]
    return n_entities


@arg_digest(form=form)
def get_n_chains_from_system(item, skip_digestion=False):
    """
    Getting n chains from system in form openmm.Topology.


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
    return item.getNumChains()


@arg_digest(form=form)
def get_n_bonds_from_system(item, skip_digestion=False):
    """
    Getting n bonds from system in form openmm.Topology.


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
    return item.getNumBonds()


@arg_digest(form=form)
def get_n_amino_acids_from_system(item, skip_digestion=False):
    """
    Getting n amino acids from system in form openmm.Topology.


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
    group_types = get_group_type_from_group(item, skip_digestion=True)
    output = (np.array(group_types) == "amino acid").sum()

    return output


@arg_digest(form=form)
def get_n_nucleotides_from_system(item, skip_digestion=False):
    """
    Getting n nucleotides from system in form openmm.Topology.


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
    group_types = get_group_type_from_group(item, skip_digestion=True)
    output = (np.array(group_types) == "nucleotide").sum()

    return output


@arg_digest(form=form)
def get_n_ions_from_system(item, skip_digestion=False):
    """
    Getting n ions from system in form openmm.Topology.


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
    group_types = get_group_type_from_group(item, skip_digestion=True)
    output = (np.array(group_types) == "ion").sum()

    return output


@arg_digest(form=form)
def get_n_waters_from_system(item, skip_digestion=False):
    """
    Getting n waters from system in form openmm.Topology.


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
    group_types = get_group_type_from_group(item, skip_digestion=True)
    output = (np.array(group_types) == "water").sum()

    return output


@arg_digest(form=form)
def get_n_small_molecules_from_system(item, skip_digestion=False):
    """
    Getting n small molecules from system in form openmm.Topology.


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
    group_types = get_group_type_from_group(item, skip_digestion=True)
    output = (np.array(group_types) == "small molecule").sum()

    return output


@arg_digest(form=form)
def get_n_lipids_from_system(item, skip_digestion=False):
    """
    Getting n lipids from system in form openmm.Topology.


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
    group_types = get_group_type_from_group(item, skip_digestion=True)
    output = (np.array(group_types) == "lipid").sum()

    return output


@arg_digest(form=form)
def get_n_polysaccharides_from_system(item, skip_digestion=False):
    """
    Getting n polysaccharides from system in form openmm.Topology.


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
    group_types = get_group_type_from_group(item, skip_digestion=True)
    output = (np.array(group_types) == "polysaccharide").sum()

    return output


@arg_digest(form=form)
def get_n_saccharides_from_system(item, skip_digestion=False):
    """
    Getting n saccharides from system in form openmm.Topology.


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
    group_types = get_group_type_from_group(item, skip_digestion=True)
    output = (np.array(group_types) == "saccharide").sum()

    return output


@arg_digest(form=form)
def get_n_peptides_from_system(item, skip_digestion=False):
    """
    Getting n peptides from system in form openmm.Topology.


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
    molecule_types = get_molecule_type_from_molecule(item, skip_digestion=True)
    output = (np.array(molecule_types) == "peptide").sum()

    return output


@arg_digest(form=form)
def get_n_proteins_from_system(item, skip_digestion=False):
    """
    Getting n proteins from system in form openmm.Topology.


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
    molecule_types = get_molecule_type_from_molecule(item, skip_digestion=True)
    output = (np.array(molecule_types) == "protein").sum()

    return output


@arg_digest(form=form)
def get_n_dnas_from_system(item, skip_digestion=False):
    """
    Getting n dnas from system in form openmm.Topology.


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
    molecule_types = get_molecule_type_from_molecule(item, skip_digestion=True)
    output = (np.array(molecule_types) == "dna").sum()

    return output


@arg_digest(form=form)
def get_n_rnas_from_system(item, skip_digestion=False):
    """
    Getting n rnas from system in form openmm.Topology.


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
    molecule_types = get_molecule_type_from_molecule(item, skip_digestion=True)
    output = (np.array(molecule_types) == "rna").sum()

    return output


@arg_digest(form=form)
def get_bond_index_from_system(item, skip_digestion=False):
    """
    Getting bond index from system in form openmm.Topology.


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
    n_bonds = get_n_bonds_from_system(item, skip_digestion=True)
    output = list(range(n_bonds))

    return output


@arg_digest(form=form)
def get_bonded_atoms_from_system(item, skip_digestion=False):
    """
    Getting bonded atoms from system in form openmm.Topology.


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
    return get_bonded_atoms_from_bond(item, skip_digestion=True)


@arg_digest(form=form)
def get_bonded_atom_pairs_from_system(item, skip_digestion=False):
    """
    Getting bonded atom pairs from system in form openmm.Topology.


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
    output = get_bonded_atom_pairs_from_bond(item, skip_digestion=True)

    return output


@arg_digest(form=form)
def get_inner_bond_index_from_system(item, skip_digestion=False):
    """
    Getting inner bond index from system in form openmm.Topology.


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
    n_bonds = get_n_bonds_from_system(item, skip_digestion=True)
    output = list(range(n_bonds))

    return output


@arg_digest(form=form)
def get_inner_bonded_atoms_from_system(item, skip_digestion=False):
    """
    Getting inner bonded atoms from system in form openmm.Topology.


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
    output = None

    G = Graph()
    edges = get_bonded_atom_pairs_from_bond(item, skip_digestion=True)

    G.add_edges_from(edges)

    output = []
    for nodo in G.nodes():
        output.append(list(G.neighbors(nodo)))

    del G, edges

    return output


@arg_digest(form=form)
def get_inner_bonded_atom_pairs_from_system(item, skip_digestion=False):
    """
    Getting inner bonded atom pairs from system in form openmm.Topology.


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
    output = get_bonded_atom_pairs_from_bond(item)

    return output


## get_total_n_* functions
## Return the total count within the scope defined by the queried indices.
## Each function delegates to the per-element getter and sums or counts
## appropriately depending on how the element hierarchy relates to Y.

# --- From atom ---


@arg_digest(form=form)
def get_total_n_atoms_from_atom(item, indices="all", skip_digestion=False):
    """
    Getting total n atoms from atom in form openmm.Topology.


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
    return get_n_atoms_from_atom(item, indices=indices, skip_digestion=True)


@arg_digest(form=form)
def get_total_n_groups_from_atom(item, indices="all", skip_digestion=False):
    """
    Getting total n groups from atom in form openmm.Topology.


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
    return get_n_groups_from_atom(item, indices=indices, skip_digestion=True)


@arg_digest(form=form)
def get_total_n_components_from_atom(item, indices="all", skip_digestion=False):
    """
    Getting total n components from atom in form openmm.Topology.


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
    return get_n_components_from_atom(item, indices=indices, skip_digestion=True)


@arg_digest(form=form)
def get_total_n_molecules_from_atom(item, indices="all", skip_digestion=False):
    """
    Getting total n molecules from atom in form openmm.Topology.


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
    return get_n_molecules_from_atom(item, indices=indices, skip_digestion=True)


@arg_digest(form=form)
def get_total_n_entities_from_atom(item, indices="all", skip_digestion=False):
    """
    Getting total n entities from atom in form openmm.Topology.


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
    return get_n_entities_from_atom(item, indices=indices, skip_digestion=True)


@arg_digest(form=form)
def get_total_n_chains_from_atom(item, indices="all", skip_digestion=False):
    """
    Getting total n chains from atom in form openmm.Topology.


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
    return get_n_chains_from_atom(item, indices=indices, skip_digestion=True)


@arg_digest(form=form)
def get_total_n_bonds_from_atom(item, indices="all", skip_digestion=False):
    """
    Getting total n bonds from atom in form openmm.Topology.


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
    per_atom = get_bond_index_from_atom(item, indices=indices, skip_digestion=True)
    unique_bonds = set()
    for bond_list in per_atom:
        unique_bonds.update(bond_list)
    return len(unique_bonds)


@arg_digest(form=form)
def get_total_n_inner_bonds_from_atom(item, indices="all", skip_digestion=False):
    """
    Getting total n inner bonds from atom in form openmm.Topology.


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
    per_atom = get_inner_bond_index_from_atom(
        item, indices=indices, skip_digestion=True
    )
    unique_bonds = set()
    for bond_list in per_atom:
        unique_bonds.update(bond_list)
    return len(unique_bonds)


@arg_digest(form=form)
def get_total_n_amino_acids_from_atom(item, indices="all", skip_digestion=False):
    """
    Getting total n amino acids from atom in form openmm.Topology.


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
    return get_n_amino_acids_from_atom(item, indices=indices, skip_digestion=True)


@arg_digest(form=form)
def get_total_n_nucleotides_from_atom(item, indices="all", skip_digestion=False):
    """
    Getting total n nucleotides from atom in form openmm.Topology.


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
    return get_n_nucleotides_from_atom(item, indices=indices, skip_digestion=True)


@arg_digest(form=form)
def get_total_n_ions_from_atom(item, indices="all", skip_digestion=False):
    """
    Getting total n ions from atom in form openmm.Topology.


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
    return get_n_ions_from_atom(item, indices=indices, skip_digestion=True)


@arg_digest(form=form)
def get_total_n_waters_from_atom(item, indices="all", skip_digestion=False):
    """
    Getting total n waters from atom in form openmm.Topology.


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
    return get_n_waters_from_atom(item, indices=indices, skip_digestion=True)


@arg_digest(form=form)
def get_total_n_small_molecules_from_atom(item, indices="all", skip_digestion=False):
    """
    Getting total n small molecules from atom in form openmm.Topology.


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
    return get_n_small_molecules_from_atom(item, indices=indices, skip_digestion=True)


@arg_digest(form=form)
def get_total_n_lipids_from_atom(item, indices="all", skip_digestion=False):
    """
    Getting total n lipids from atom in form openmm.Topology.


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
    return get_n_lipids_from_atom(item, indices=indices, skip_digestion=True)


@arg_digest(form=form)
def get_total_n_saccharides_from_atom(item, indices="all", skip_digestion=False):
    """
    Getting total n saccharides from atom in form openmm.Topology.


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
    return get_n_saccharides_from_atom(item, indices=indices, skip_digestion=True)


@arg_digest(form=form)
def get_total_n_peptides_from_atom(item, indices="all", skip_digestion=False):
    """
    Getting total n peptides from atom in form openmm.Topology.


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
    return get_n_peptides_from_atom(item, indices=indices, skip_digestion=True)


@arg_digest(form=form)
def get_total_n_proteins_from_atom(item, indices="all", skip_digestion=False):
    """
    Getting total n proteins from atom in form openmm.Topology.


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
    return get_n_proteins_from_atom(item, indices=indices, skip_digestion=True)


@arg_digest(form=form)
def get_total_n_polysaccharides_from_atom(item, indices="all", skip_digestion=False):
    """
    Getting total n polysaccharides from atom in form openmm.Topology.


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
    return get_n_polysaccharides_from_atom(item, indices=indices, skip_digestion=True)


@arg_digest(form=form)
def get_total_n_dnas_from_atom(item, indices="all", skip_digestion=False):
    """
    Getting total n dnas from atom in form openmm.Topology.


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
    return get_n_dnas_from_atom(item, indices=indices, skip_digestion=True)


@arg_digest(form=form)
def get_total_n_rnas_from_atom(item, indices="all", skip_digestion=False):
    """
    Getting total n rnas from atom in form openmm.Topology.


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
    return get_n_rnas_from_atom(item, indices=indices, skip_digestion=True)


# --- From group ---
# Note: get_n_components_from_group and get_n_chains_from_group already return
# scalar unique counts in openmm.Topology, so total_ delegates directly.


@arg_digest(form=form)
def get_total_n_atoms_from_group(item, indices="all", skip_digestion=False):
    """
    Getting total n atoms from group in form openmm.Topology.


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
    return int(sum(get_n_atoms_from_group(item, indices=indices, skip_digestion=True)))


@arg_digest(form=form)
def get_total_n_groups_from_group(item, indices="all", skip_digestion=False):
    """
    Getting total n groups from group in form openmm.Topology.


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
    return get_n_groups_from_group(item, indices=indices, skip_digestion=True)


@arg_digest(form=form)
def get_total_n_components_from_group(item, indices="all", skip_digestion=False):
    """
    Getting total n components from group in form openmm.Topology.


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
    return get_n_components_from_group(item, indices=indices, skip_digestion=True)


@arg_digest(form=form)
def get_total_n_molecules_from_group(item, indices="all", skip_digestion=False):
    """
    Getting total n molecules from group in form openmm.Topology.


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
    return get_n_molecules_from_group(item, indices=indices, skip_digestion=True)


@arg_digest(form=form)
def get_total_n_entities_from_group(item, indices="all", skip_digestion=False):
    """
    Getting total n entities from group in form openmm.Topology.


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
    return get_n_entities_from_group(item, indices=indices, skip_digestion=True)


@arg_digest(form=form)
def get_total_n_chains_from_group(item, indices="all", skip_digestion=False):
    """
    Getting total n chains from group in form openmm.Topology.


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
    return get_n_chains_from_group(item, indices=indices, skip_digestion=True)


@arg_digest(form=form)
def get_total_n_amino_acids_from_group(item, indices="all", skip_digestion=False):
    """
    Getting total n amino acids from group in form openmm.Topology.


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
    return get_n_amino_acids_from_group(item, indices=indices, skip_digestion=True)


@arg_digest(form=form)
def get_total_n_nucleotides_from_group(item, indices="all", skip_digestion=False):
    """
    Getting total n nucleotides from group in form openmm.Topology.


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
    return get_n_nucleotides_from_group(item, indices=indices, skip_digestion=True)


@arg_digest(form=form)
def get_total_n_ions_from_group(item, indices="all", skip_digestion=False):
    """
    Getting total n ions from group in form openmm.Topology.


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
    return get_n_ions_from_group(item, indices=indices, skip_digestion=True)


@arg_digest(form=form)
def get_total_n_waters_from_group(item, indices="all", skip_digestion=False):
    """
    Getting total n waters from group in form openmm.Topology.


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
    return get_n_waters_from_group(item, indices=indices, skip_digestion=True)


@arg_digest(form=form)
def get_total_n_small_molecules_from_group(item, indices="all", skip_digestion=False):
    """
    Getting total n small molecules from group in form openmm.Topology.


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
    return get_n_small_molecules_from_group(item, indices=indices, skip_digestion=True)


@arg_digest(form=form)
def get_total_n_lipids_from_group(item, indices="all", skip_digestion=False):
    """
    Getting total n lipids from group in form openmm.Topology.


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
    return get_n_lipids_from_group(item, indices=indices, skip_digestion=True)


@arg_digest(form=form)
def get_total_n_saccharides_from_group(item, indices="all", skip_digestion=False):
    """
    Getting total n saccharides from group in form openmm.Topology.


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
    return get_n_saccharides_from_group(item, indices=indices, skip_digestion=True)


@arg_digest(form=form)
def get_total_n_peptides_from_group(item, indices="all", skip_digestion=False):
    """
    Getting total n peptides from group in form openmm.Topology.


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
    return get_n_peptides_from_group(item, indices=indices, skip_digestion=True)


@arg_digest(form=form)
def get_total_n_proteins_from_group(item, indices="all", skip_digestion=False):
    """
    Getting total n proteins from group in form openmm.Topology.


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
    return get_n_proteins_from_group(item, indices=indices, skip_digestion=True)


@arg_digest(form=form)
def get_total_n_polysaccharides_from_group(item, indices="all", skip_digestion=False):
    """
    Getting total n polysaccharides from group in form openmm.Topology.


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
    return get_n_polysaccharides_from_group(item, indices=indices, skip_digestion=True)


@arg_digest(form=form)
def get_total_n_dnas_from_group(item, indices="all", skip_digestion=False):
    """
    Getting total n dnas from group in form openmm.Topology.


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
    return get_n_dnas_from_group(item, indices=indices, skip_digestion=True)


@arg_digest(form=form)
def get_total_n_rnas_from_group(item, indices="all", skip_digestion=False):
    """
    Getting total n rnas from group in form openmm.Topology.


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
    return get_n_rnas_from_group(item, indices=indices, skip_digestion=True)


# --- From molecule ---


@arg_digest(form=form)
def get_total_n_atoms_from_molecule(item, indices="all", skip_digestion=False):
    """
    Getting total n atoms from molecule in form openmm.Topology.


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
    return int(
        sum(get_n_atoms_from_molecule(item, indices=indices, skip_digestion=True))
    )


@arg_digest(form=form)
def get_total_n_groups_from_molecule(item, indices="all", skip_digestion=False):
    """
    Getting total n groups from molecule in form openmm.Topology.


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
    return int(
        sum(get_n_groups_from_molecule(item, indices=indices, skip_digestion=True))
    )


@arg_digest(form=form)
def get_total_n_components_from_molecule(item, indices="all", skip_digestion=False):
    """
    Getting total n components from molecule in form openmm.Topology.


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
    return int(
        sum(get_n_components_from_molecule(item, indices=indices, skip_digestion=True))
    )


@arg_digest(form=form)
def get_total_n_molecules_from_molecule(item, indices="all", skip_digestion=False):
    """
    Getting total n molecules from molecule in form openmm.Topology.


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
    return get_n_molecules_from_molecule(item, indices=indices, skip_digestion=True)


@arg_digest(form=form)
def get_total_n_entities_from_molecule(item, indices="all", skip_digestion=False):
    # get_n_entities_from_molecule returns a scalar in openmm.Topology
    """
    Getting total n entities from molecule in form openmm.Topology.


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
    return int(get_n_entities_from_molecule(item, indices=indices, skip_digestion=True))


@arg_digest(form=form)
def get_total_n_chains_from_molecule(item, indices="all", skip_digestion=False):
    """
    Getting total n chains from molecule in form openmm.Topology.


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
    return get_n_chains_from_molecule(item, indices=indices, skip_digestion=True)


@arg_digest(form=form)
def get_total_n_amino_acids_from_molecule(item, indices="all", skip_digestion=False):
    """
    Getting total n amino acids from molecule in form openmm.Topology.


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
    return get_n_amino_acids_from_molecule(item, indices=indices, skip_digestion=True)


@arg_digest(form=form)
def get_total_n_nucleotides_from_molecule(item, indices="all", skip_digestion=False):
    """
    Getting total n nucleotides from molecule in form openmm.Topology.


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
    return get_n_nucleotides_from_molecule(item, indices=indices, skip_digestion=True)


@arg_digest(form=form)
def get_total_n_ions_from_molecule(item, indices="all", skip_digestion=False):
    """
    Getting total n ions from molecule in form openmm.Topology.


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
    return get_n_ions_from_molecule(item, indices=indices, skip_digestion=True)


@arg_digest(form=form)
def get_total_n_waters_from_molecule(item, indices="all", skip_digestion=False):
    """
    Getting total n waters from molecule in form openmm.Topology.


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
    return get_n_waters_from_molecule(item, indices=indices, skip_digestion=True)


@arg_digest(form=form)
def get_total_n_lipids_from_molecule(item, indices="all", skip_digestion=False):
    """
    Getting total n lipids from molecule in form openmm.Topology.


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
    return get_n_lipids_from_molecule(item, indices=indices, skip_digestion=True)


@arg_digest(form=form)
def get_total_n_saccharides_from_molecule(item, indices="all", skip_digestion=False):
    """
    Getting total n saccharides from molecule in form openmm.Topology.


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
    return get_n_saccharides_from_molecule(item, indices=indices, skip_digestion=True)


@arg_digest(form=form)
def get_total_n_peptides_from_molecule(item, indices="all", skip_digestion=False):
    """
    Getting total n peptides from molecule in form openmm.Topology.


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
    return get_n_peptides_from_molecule(item, indices=indices, skip_digestion=True)


@arg_digest(form=form)
def get_total_n_proteins_from_molecule(item, indices="all", skip_digestion=False):
    """
    Getting total n proteins from molecule in form openmm.Topology.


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
    return get_n_proteins_from_molecule(item, indices=indices, skip_digestion=True)


@arg_digest(form=form)
def get_total_n_polysaccharides_from_molecule(
    item, indices="all", skip_digestion=False
):
    """
    Getting total n polysaccharides from molecule in form openmm.Topology.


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
    return get_n_polysaccharides_from_molecule(
        item, indices=indices, skip_digestion=True
    )


@arg_digest(form=form)
def get_total_n_dnas_from_molecule(item, indices="all", skip_digestion=False):
    """
    Getting total n dnas from molecule in form openmm.Topology.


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
    return get_n_dnas_from_molecule(item, indices=indices, skip_digestion=True)


@arg_digest(form=form)
def get_total_n_rnas_from_molecule(item, indices="all", skip_digestion=False):
    """
    Getting total n rnas from molecule in form openmm.Topology.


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
    return get_n_rnas_from_molecule(item, indices=indices, skip_digestion=True)


# --- From entity ---


@arg_digest(form=form)
def get_total_n_atoms_from_entity(item, indices="all", skip_digestion=False):
    """
    Getting total n atoms from entity in form openmm.Topology.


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
    return int(sum(get_n_atoms_from_entity(item, indices=indices, skip_digestion=True)))


@arg_digest(form=form)
def get_total_n_groups_from_entity(item, indices="all", skip_digestion=False):
    """
    Getting total n groups from entity in form openmm.Topology.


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
    return int(
        sum(get_n_groups_from_entity(item, indices=indices, skip_digestion=True))
    )


@arg_digest(form=form)
def get_total_n_components_from_entity(item, indices="all", skip_digestion=False):
    """
    Getting total n components from entity in form openmm.Topology.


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
    return int(
        sum(get_n_components_from_entity(item, indices=indices, skip_digestion=True))
    )


@arg_digest(form=form)
def get_total_n_molecules_from_entity(item, indices="all", skip_digestion=False):
    """
    Getting total n molecules from entity in form openmm.Topology.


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
    return int(
        sum(get_n_molecules_from_entity(item, indices=indices, skip_digestion=True))
    )


@arg_digest(form=form)
def get_total_n_entities_from_entity(item, indices="all", skip_digestion=False):
    """
    Getting total n entities from entity in form openmm.Topology.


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
    return get_n_entities_from_entity(item, indices=indices, skip_digestion=True)


@arg_digest(form=form)
def get_total_n_chains_from_entity(item, indices="all", skip_digestion=False):
    """
    Getting total n chains from entity in form openmm.Topology.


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
    return get_n_chains_from_entity(item, indices=indices, skip_digestion=True)


@arg_digest(form=form)
def get_total_n_amino_acids_from_entity(item, indices="all", skip_digestion=False):
    """
    Getting total n amino acids from entity in form openmm.Topology.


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
    return get_n_amino_acids_from_entity(item, indices=indices, skip_digestion=True)


@arg_digest(form=form)
def get_total_n_nucleotides_from_entity(item, indices="all", skip_digestion=False):
    """
    Getting total n nucleotides from entity in form openmm.Topology.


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
    return get_n_nucleotides_from_entity(item, indices=indices, skip_digestion=True)


@arg_digest(form=form)
def get_total_n_ions_from_entity(item, indices="all", skip_digestion=False):
    """
    Getting total n ions from entity in form openmm.Topology.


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
    return get_n_ions_from_entity(item, indices=indices, skip_digestion=True)


@arg_digest(form=form)
def get_total_n_waters_from_entity(item, indices="all", skip_digestion=False):
    """
    Getting total n waters from entity in form openmm.Topology.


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
    return get_n_waters_from_entity(item, indices=indices, skip_digestion=True)


@arg_digest(form=form)
def get_total_n_lipids_from_entity(item, indices="all", skip_digestion=False):
    """
    Getting total n lipids from entity in form openmm.Topology.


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
    return get_n_lipids_from_entity(item, indices=indices, skip_digestion=True)


@arg_digest(form=form)
def get_total_n_saccharides_from_entity(item, indices="all", skip_digestion=False):
    """
    Getting total n saccharides from entity in form openmm.Topology.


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
    return get_n_saccharides_from_entity(item, indices=indices, skip_digestion=True)


@arg_digest(form=form)
def get_total_n_peptides_from_entity(item, indices="all", skip_digestion=False):
    """
    Getting total n peptides from entity in form openmm.Topology.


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
    return get_n_peptides_from_entity(item, indices=indices, skip_digestion=True)


@arg_digest(form=form)
def get_total_n_proteins_from_entity(item, indices="all", skip_digestion=False):
    """
    Getting total n proteins from entity in form openmm.Topology.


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
    return get_n_proteins_from_entity(item, indices=indices, skip_digestion=True)


@arg_digest(form=form)
def get_total_n_polysaccharides_from_entity(item, indices="all", skip_digestion=False):
    """
    Getting total n polysaccharides from entity in form openmm.Topology.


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
    return get_n_polysaccharides_from_entity(item, indices=indices, skip_digestion=True)


@arg_digest(form=form)
def get_total_n_dnas_from_entity(item, indices="all", skip_digestion=False):
    """
    Getting total n dnas from entity in form openmm.Topology.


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
    return get_n_dnas_from_entity(item, indices=indices, skip_digestion=True)


@arg_digest(form=form)
def get_total_n_rnas_from_entity(item, indices="all", skip_digestion=False):
    """
    Getting total n rnas from entity in form openmm.Topology.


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
    return get_n_rnas_from_entity(item, indices=indices, skip_digestion=True)


# --- From component ---


@arg_digest(form=form)
def get_total_n_atoms_from_component(item, indices="all", skip_digestion=False):
    """
    Getting total n atoms from component in form openmm.Topology.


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
    return int(
        sum(get_n_atoms_from_component(item, indices=indices, skip_digestion=True))
    )


@arg_digest(form=form)
def get_total_n_groups_from_component(item, indices="all", skip_digestion=False):
    """
    Getting total n groups from component in form openmm.Topology.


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
    return int(
        sum(get_n_groups_from_component(item, indices=indices, skip_digestion=True))
    )


@arg_digest(form=form)
def get_total_n_components_from_component(item, indices="all", skip_digestion=False):
    """
    Getting total n components from component in form openmm.Topology.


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
    return get_n_components_from_component(item, indices=indices, skip_digestion=True)


@arg_digest(form=form)
def get_total_n_molecules_from_component(item, indices="all", skip_digestion=False):
    # get_n_molecules_from_component returns a scalar in openmm.Topology
    """
    Getting total n molecules from component in form openmm.Topology.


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
    return int(
        get_n_molecules_from_component(item, indices=indices, skip_digestion=True)
    )


@arg_digest(form=form)
def get_total_n_entities_from_component(item, indices="all", skip_digestion=False):
    # get_n_entities_from_component returns a scalar in openmm.Topology
    """
    Getting total n entities from component in form openmm.Topology.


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
    return int(
        get_n_entities_from_component(item, indices=indices, skip_digestion=True)
    )


@arg_digest(form=form)
def get_total_n_chains_from_component(item, indices="all", skip_digestion=False):
    """
    Getting total n chains from component in form openmm.Topology.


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
    return get_n_chains_from_component(item, indices=indices, skip_digestion=True)


@arg_digest(form=form)
def get_total_n_amino_acids_from_component(item, indices="all", skip_digestion=False):
    """
    Getting total n amino acids from component in form openmm.Topology.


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
    return get_n_amino_acids_from_component(item, indices=indices, skip_digestion=True)


@arg_digest(form=form)
def get_total_n_nucleotides_from_component(item, indices="all", skip_digestion=False):
    """
    Getting total n nucleotides from component in form openmm.Topology.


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
    return get_n_nucleotides_from_component(item, indices=indices, skip_digestion=True)


@arg_digest(form=form)
def get_total_n_ions_from_component(item, indices="all", skip_digestion=False):
    """
    Getting total n ions from component in form openmm.Topology.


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
    return get_n_ions_from_component(item, indices=indices, skip_digestion=True)


@arg_digest(form=form)
def get_total_n_waters_from_component(item, indices="all", skip_digestion=False):
    """
    Getting total n waters from component in form openmm.Topology.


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
    return get_n_waters_from_component(item, indices=indices, skip_digestion=True)


@arg_digest(form=form)
def get_total_n_lipids_from_component(item, indices="all", skip_digestion=False):
    """
    Getting total n lipids from component in form openmm.Topology.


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
    return get_n_lipids_from_component(item, indices=indices, skip_digestion=True)


@arg_digest(form=form)
def get_total_n_saccharides_from_component(item, indices="all", skip_digestion=False):
    """
    Getting total n saccharides from component in form openmm.Topology.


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
    return get_n_saccharides_from_component(item, indices=indices, skip_digestion=True)


# --- From chain ---


@arg_digest(form=form)
def get_total_n_atoms_from_chain(item, indices="all", skip_digestion=False):
    """
    Getting total n atoms from chain in form openmm.Topology.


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
    return int(sum(get_n_atoms_from_chain(item, indices=indices, skip_digestion=True)))


@arg_digest(form=form)
def get_total_n_groups_from_chain(item, indices="all", skip_digestion=False):
    """
    Getting total n groups from chain in form openmm.Topology.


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
    return int(sum(get_n_groups_from_chain(item, indices=indices, skip_digestion=True)))


@arg_digest(form=form)
def get_total_n_components_from_chain(item, indices="all", skip_digestion=False):
    """
    Getting total n components from chain in form openmm.Topology.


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
    return int(
        sum(get_n_components_from_chain(item, indices=indices, skip_digestion=True))
    )


@arg_digest(form=form)
def get_total_n_molecules_from_chain(item, indices="all", skip_digestion=False):
    """
    Getting total n molecules from chain in form openmm.Topology.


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
    return int(
        sum(get_n_molecules_from_chain(item, indices=indices, skip_digestion=True))
    )


@arg_digest(form=form)
def get_total_n_entities_from_chain(item, indices="all", skip_digestion=False):
    """
    Getting total n entities from chain in form openmm.Topology.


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
    return int(
        sum(get_n_entities_from_chain(item, indices=indices, skip_digestion=True))
    )


@arg_digest(form=form)
def get_total_n_chains_from_chain(item, indices="all", skip_digestion=False):
    """
    Getting total n chains from chain in form openmm.Topology.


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
    return get_n_chains_from_chain(item, indices=indices, skip_digestion=True)


@arg_digest(form=form)
def get_total_n_amino_acids_from_chain(item, indices="all", skip_digestion=False):
    """
    Getting total n amino acids from chain in form openmm.Topology.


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
    return get_n_amino_acids_from_chain(item, indices=indices, skip_digestion=True)


@arg_digest(form=form)
def get_total_n_nucleotides_from_chain(item, indices="all", skip_digestion=False):
    """
    Getting total n nucleotides from chain in form openmm.Topology.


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
    return get_n_nucleotides_from_chain(item, indices=indices, skip_digestion=True)


@arg_digest(form=form)
def get_total_n_ions_from_chain(item, indices="all", skip_digestion=False):
    """
    Getting total n ions from chain in form openmm.Topology.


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
    return get_n_ions_from_chain(item, indices=indices, skip_digestion=True)


@arg_digest(form=form)
def get_total_n_waters_from_chain(item, indices="all", skip_digestion=False):
    """
    Getting total n waters from chain in form openmm.Topology.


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
    return get_n_waters_from_chain(item, indices=indices, skip_digestion=True)


@arg_digest(form=form)
def get_total_n_lipids_from_chain(item, indices="all", skip_digestion=False):
    """
    Getting total n lipids from chain in form openmm.Topology.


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
    return get_n_lipids_from_chain(item, indices=indices, skip_digestion=True)


@arg_digest(form=form)
def get_total_n_saccharides_from_chain(item, indices="all", skip_digestion=False):
    """
    Getting total n saccharides from chain in form openmm.Topology.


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
    return get_n_saccharides_from_chain(item, indices=indices, skip_digestion=True)


@arg_digest(form=form)
def get_total_n_polysaccharides_from_chain(item, indices="all", skip_digestion=False):
    """
    Getting total n polysaccharides from chain in form openmm.Topology.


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
    return get_n_polysaccharides_from_chain(item, indices=indices, skip_digestion=True)


@arg_digest(form=form)
def get_total_n_dnas_from_chain(item, indices="all", skip_digestion=False):
    """
    Getting total n dnas from chain in form openmm.Topology.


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
    return get_n_dnas_from_chain(item, indices=indices, skip_digestion=True)


@arg_digest(form=form)
def get_total_n_rnas_from_chain(item, indices="all", skip_digestion=False):
    """
    Getting total n rnas from chain in form openmm.Topology.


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
    return get_n_rnas_from_chain(item, indices=indices, skip_digestion=True)


# List of functions to be imported


__all__ = [
    name
    for name, obj in globals().items()
    if isinstance(obj, types.FunctionType) and name.startswith("get_")
]
