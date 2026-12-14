#######################################################################################
########### THE FOLLOWING LINES NEED TO BE CUSTOMIZED FOR EVERY CLASS  ################
#######################################################################################

import types

from molsysmt._private.argdigest import arg_digest

form = "file:dcd"

# atom


@arg_digest(form=form)
def get_coordinates_from_atom(
    item, indices="all", structure_indices="all", skip_digestion=False
):
    """
    Getting coordinates from atom in form file:dcd.


    Parameters
    ----------
    item : molecular system
        Argument item.
    indices : object, default='all'
        Argument indices.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Structure indices (0-based) to include or process.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    object
        Resulting object in object form.


    .. versionadded:: 1.0.0
    """
    from .to_molsysmt_Structures import to_molsysmt_Structures

    return to_molsysmt_Structures(
        item,
        atom_indices=indices,
        structure_indices=structure_indices,
        skip_digestion=True,
    ).coordinates


@arg_digest(form=form)
def get_velocities_from_atom(
    item, indices="all", structure_indices="all", skip_digestion=False
):
    """
    Getting velocities from atom in form file:dcd.


    Parameters
    ----------
    item : molecular system
        Argument item.
    indices : object, default='all'
        Argument indices.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Structure indices (0-based) to include or process.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    object
        Resulting object in object form.


    .. versionadded:: 1.0.0
    """
    from molsysmt.form.molsysmt_Structures.get_structural_attributes import (
        get_velocities_from_atom as aux_get,
    )

    from .to_molsysmt_Structures import to_molsysmt_Structures

    tmp_item = to_molsysmt_Structures(item, skip_digestion=True)
    return aux_get(
        tmp_item,
        indices=indices,
        structure_indices=structure_indices,
        skip_digestion=True,
    )


# system


@arg_digest(form=form)
def get_n_atoms_from_system(item, skip_digestion=False):
    """
    Getting n atoms from system in form file:dcd.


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
    from .get_topological_attributes import get_n_atoms_from_system as get_count

    return get_count(item, skip_digestion=True)


@arg_digest(form=form)
def get_n_structures_from_system(item, structure_indices="all", skip_digestion=False):
    """
    Getting n structures from system in form file:dcd.


    Parameters
    ----------
    item : molecular system
        Argument item.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Structure indices (0-based) to include or process.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    object
        Resulting object in object form.


    .. versionadded:: 1.0.0
    """
    from molsysmt._private.variables import is_all

    from .to_mdtraj_DCDTrajectoryFile import to_mdtraj_DCDTrajectoryFile

    if not is_all(structure_indices):
        return len(structure_indices)
    with to_mdtraj_DCDTrajectoryFile(item, skip_digestion=True) as reader:
        return len(reader)


@arg_digest(form=form)
def get_coordinates_from_system(item, structure_indices="all", skip_digestion=False):
    """
    Getting coordinates from system in form file:dcd.


    Parameters
    ----------
    item : molecular system
        Argument item.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Structure indices (0-based) to include or process.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    object
        Resulting object in object form.


    .. versionadded:: 1.0.0
    """
    from .to_molsysmt_Structures import to_molsysmt_Structures

    return to_molsysmt_Structures(
        item,
        structure_indices=structure_indices,
        skip_digestion=True,
    ).coordinates


@arg_digest(form=form)
def get_velocities_from_system(item, structure_indices="all", skip_digestion=False):
    """
    Getting velocities from system in form file:dcd.


    Parameters
    ----------
    item : molecular system
        Argument item.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Structure indices (0-based) to include or process.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    object
        Resulting object in object form.


    .. versionadded:: 1.0.0
    """
    from molsysmt.form.molsysmt_Structures.get_structural_attributes import (
        get_velocities_from_system as aux_get,
    )

    from .to_molsysmt_Structures import to_molsysmt_Structures

    tmp_item = to_molsysmt_Structures(
        item, atom_indices=[], structure_indices=structure_indices, skip_digestion=True
    )
    return aux_get(tmp_item, skip_digestion=True)


@arg_digest(form=form)
def get_box_from_system(item, structure_indices="all", skip_digestion=False):
    """
    Getting box from system in form file:dcd.


    Parameters
    ----------
    item : molecular system
        Argument item.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Structure indices (0-based) to include or process.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    object
        Resulting object in object form.


    .. versionadded:: 1.0.0
    """
    from molsysmt.form.molsysmt_Structures.get_structural_attributes import (
        get_box_from_system as aux_get,
    )

    from .to_molsysmt_Structures import to_molsysmt_Structures

    tmp_item = to_molsysmt_Structures(
        item, atom_indices=[], structure_indices=structure_indices, skip_digestion=True
    )
    return aux_get(tmp_item, skip_digestion=True)


@arg_digest(form=form)
def get_box_shape_from_system(item, structure_indices="all", skip_digestion=False):
    """
    Getting box shape from system in form file:dcd.


    Parameters
    ----------
    item : molecular system
        Argument item.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Structure indices (0-based) to include or process.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    object
        Resulting object in object form.


    .. versionadded:: 1.0.0
    """
    from molsysmt.form.molsysmt_Structures.get_structural_attributes import (
        get_box_shape_from_system as aux_get,
    )

    from .to_molsysmt_Structures import to_molsysmt_Structures

    tmp_item = to_molsysmt_Structures(
        item, atom_indices=[], structure_indices=structure_indices, skip_digestion=True
    )
    return aux_get(tmp_item, skip_digestion=True)


@arg_digest(form=form)
def get_box_lengths_from_system(item, structure_indices="all", skip_digestion=False):
    """
    Getting box lengths from system in form file:dcd.


    Parameters
    ----------
    item : molecular system
        Argument item.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Structure indices (0-based) to include or process.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    object
        Resulting object in object form.


    .. versionadded:: 1.0.0
    """
    from molsysmt.form.molsysmt_Structures.get_structural_attributes import (
        get_box_lengths_from_system as aux_get,
    )

    from .to_molsysmt_Structures import to_molsysmt_Structures

    tmp_item = to_molsysmt_Structures(
        item, atom_indices=[], structure_indices=structure_indices, skip_digestion=True
    )
    return aux_get(tmp_item, skip_digestion=True)


@arg_digest(form=form)
def get_box_angles_from_system(item, structure_indices="all", skip_digestion=False):
    """
    Getting box angles from system in form file:dcd.


    Parameters
    ----------
    item : molecular system
        Argument item.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Structure indices (0-based) to include or process.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    object
        Resulting object in object form.


    .. versionadded:: 1.0.0
    """
    from molsysmt.form.molsysmt_Structures.get_structural_attributes import (
        get_box_angles_from_system as aux_get,
    )

    from .to_molsysmt_Structures import to_molsysmt_Structures

    tmp_item = to_molsysmt_Structures(
        item, atom_indices=[], structure_indices=structure_indices, skip_digestion=True
    )
    return aux_get(tmp_item, skip_digestion=True)


@arg_digest(form=form)
def get_box_volume_from_system(item, structure_indices="all", skip_digestion=False):
    """
    Getting box volume from system in form file:dcd.


    Parameters
    ----------
    item : molecular system
        Argument item.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Structure indices (0-based) to include or process.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    object
        Resulting object in object form.


    .. versionadded:: 1.0.0
    """
    from molsysmt.form.molsysmt_Structures.get_structural_attributes import (
        get_box_volume_from_system as aux_get,
    )

    from .to_molsysmt_Structures import to_molsysmt_Structures

    tmp_item = to_molsysmt_Structures(
        item, atom_indices=[], structure_indices=structure_indices, skip_digestion=True
    )
    return aux_get(tmp_item, skip_digestion=True)


@arg_digest(form=form)
def get_time_from_system(item, structure_indices="all", skip_digestion=False):
    """
    Getting time from system in form file:dcd.


    Parameters
    ----------
    item : molecular system
        Argument item.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Structure indices (0-based) to include or process.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    object
        Resulting object in object form.


    .. versionadded:: 1.0.0
    """
    from molsysmt.form.molsysmt_Structures.get_structural_attributes import (
        get_time_from_system as aux_get,
    )

    from .to_molsysmt_Structures import to_molsysmt_Structures

    tmp_item = to_molsysmt_Structures(
        item, atom_indices=[], structure_indices=structure_indices, skip_digestion=True
    )
    return aux_get(tmp_item, skip_digestion=True)


@arg_digest(form=form)
def get_structure_id_from_system(item, structure_indices="all", skip_digestion=False):
    """
    Getting structure id from system in form file:dcd.


    Parameters
    ----------
    item : molecular system
        Argument item.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Structure indices (0-based) to include or process.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    object
        Resulting object in object form.


    .. versionadded:: 1.0.0
    """
    from molsysmt.form.molsysmt_Structures.get_structural_attributes import (
        get_structure_id_from_system as aux_get,
    )

    from .to_molsysmt_Structures import to_molsysmt_Structures

    tmp_item = to_molsysmt_Structures(
        item, atom_indices=[], structure_indices=structure_indices, skip_digestion=True
    )
    return aux_get(tmp_item, skip_digestion=True)


# List of functions to be imported
__all__ = [
    name
    for name, obj in globals().items()
    if isinstance(obj, types.FunctionType) and name.startswith("get_")
]
