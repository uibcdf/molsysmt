import types

from molsysmt._private.argdigest import arg_digest

form = "openmm.PDBFile"


@arg_digest(form=form)
def get_formal_charge_from_atom(item, indices="all", skip_digestion=False):
    """Reading formal charges from the current topology.

    Parameters
    ----------
    item : molecular system
        Source openmm.PDBFile object.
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
    from ..openmm_Topology import get_topological_attributes as _topology

    return _topology.get_formal_charge_from_atom(
        item.topology, indices=indices, skip_digestion=True
    )


@arg_digest(form=form)
def get_formal_charge_from_system(item, skip_digestion=False):
    """Reading formal charges from the current topology.

    Parameters
    ----------
    item : molecular system
        Source openmm.PDBFile object.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    list
        Integer charges in elementary charge units, with None for unknown atoms.

    .. versionadded:: 1.0.0
    """
    from ..openmm_Topology import get_topological_attributes as _topology

    return _topology.get_formal_charge_from_system(item.topology, skip_digestion=True)


@arg_digest(form=form)
def get_atom_id_from_atom(item, indices="all", skip_digestion=False):
    """
    Getting atom id from atom in form openmm.PDBFile.


    Parameters
    ----------
    item : molecular system
        Argument item.
    indices : object, default='all'
        Argument indices.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    object
        Resulting object in object form.


    .. versionadded:: 1.0.0
    """
    from molsysmt.form.openmm_Topology import get_atom_id_from_atom as aux_get

    return aux_get(item.getTopology(), indices=indices, skip_digestion=True)


@arg_digest(form=form)
def get_atom_name_from_atom(item, indices="all", skip_digestion=False):
    """
    Getting atom name from atom in form openmm.PDBFile.


    Parameters
    ----------
    item : molecular system
        Argument item.
    indices : object, default='all'
        Argument indices.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    object
        Resulting object in object form.


    .. versionadded:: 1.0.0
    """
    from molsysmt.form.openmm_Topology import get_atom_name_from_atom as aux_get

    return aux_get(item.getTopology(), indices=indices, skip_digestion=True)


@arg_digest(form=form)
def get_atom_type_from_atom(item, indices="all", skip_digestion=False):
    """
    Getting atom type from atom in form openmm.PDBFile.


    Parameters
    ----------
    item : molecular system
        Argument item.
    indices : object, default='all'
        Argument indices.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    object
        Resulting object in object form.


    .. versionadded:: 1.0.0
    """
    from molsysmt.form.openmm_Topology import get_atom_type_from_atom as aux_get

    return aux_get(item.getTopology(), indices=indices, skip_digestion=True)


@arg_digest(form=form)
def get_n_atoms_from_system(item, skip_digestion=False):
    """
    Getting n atoms from system in form openmm.PDBFile.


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
    return item.getTopology().getNumAtoms()


@arg_digest(form=form)
def get_n_groups_from_system(item, skip_digestion=False):
    """
    Getting n groups from system in form openmm.PDBFile.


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
    return item.getTopology().getNumResidues()


@arg_digest(form=form)
def get_n_chains_from_system(item, skip_digestion=False):
    """Counting the chains in an OpenMM PDBFile topology.

    Parameters
    ----------
    item : openmm.PDBFile
        Source of the chain inventory shared by the coordinate models.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    int
        Number of chains in the supplied topology.

    .. versionadded:: 1.0.0
    """
    return item.getTopology().getNumChains()


# List of functions to be imported
__all__ = [
    name
    for name, obj in globals().items()
    if isinstance(obj, types.FunctionType) and name.startswith("get_")
]
