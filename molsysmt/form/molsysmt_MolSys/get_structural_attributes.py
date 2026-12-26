import types

from molsysmt._private.argdigest import arg_digest
from molsysmt._private.variables import is_all

form = "molsysmt.MolSys"


#######################################################################
#                 To be customized for each form                      #
#######################################################################


# From atom


@arg_digest(form=form)
def get_coordinates_from_atom(
    item, indices="all", structure_indices="all", skip_digestion=False
):
    """
    Getting coordinates from atom in form molsysmt.MolSys.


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
    from molsysmt.form.molsysmt_Structures import get_coordinates_from_atom as aux_get

    return aux_get(
        item.structures,
        indices=indices,
        structure_indices=structure_indices,
        skip_digestion=True,
    )


@arg_digest(form=form)
def get_velocities_from_atom(
    item, indices="all", structure_indices="all", skip_digestion=False
):
    """
    Getting velocities from atom in form molsysmt.MolSys.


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
    from molsysmt.form.molsysmt_Structures import get_velocities_from_atom as aux_get

    return aux_get(
        item.structures,
        indices=indices,
        structure_indices=structure_indices,
        skip_digestion=True,
    )


@arg_digest(form=form)
def get_occupancy_from_atom(
    item, indices="all", structure_indices="all", skip_digestion=False
):
    """
    Getting occupancy from atom in form molsysmt.MolSys.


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
    from molsysmt.form.molsysmt_Structures import get_occupancy_from_atom as aux_get

    return aux_get(
        item.structures,
        indices=indices,
        structure_indices=structure_indices,
        skip_digestion=True,
    )


@arg_digest(form=form)
def get_alternate_location_from_atom(
    item, indices="all", structure_indices="all", skip_digestion=False
):
    """
    Getting alternate location from atom in form molsysmt.MolSys.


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
    from molsysmt.form.molsysmt_Structures import (
        get_alternate_location_from_atom as aux_get,
    )

    return aux_get(
        item.structures,
        indices=indices,
        structure_indices=structure_indices,
        skip_digestion=True,
    )


@arg_digest(form=form)
def get_b_factor_from_atom(
    item, indices="all", structure_indices="all", skip_digestion=False
):
    """
    Getting b factor from atom in form molsysmt.MolSys.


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
    from molsysmt.form.molsysmt_Structures import get_b_factor_from_atom as aux_get

    return aux_get(
        item.structures,
        indices=indices,
        structure_indices=structure_indices,
        skip_digestion=True,
    )


# From system


@arg_digest(form=form)
def get_coordinates_from_system(item, structure_indices="all", skip_digestion=False):
    """
    Getting coordinates from system in form molsysmt.MolSys.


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
    from molsysmt.form.molsysmt_Structures import get_coordinates_from_system as aux_get

    return aux_get(
        item.structures, structure_indices=structure_indices, skip_digestion=True
    )


@arg_digest(form=form)
def get_velocities_from_system(item, structure_indices="all", skip_digestion=False):
    """
    Getting velocities from system in form molsysmt.MolSys.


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
    from molsysmt.form.molsysmt_Structures import get_velocities_from_system as aux_get

    return aux_get(
        item.structures, structure_indices=structure_indices, skip_digestion=True
    )


@arg_digest(form=form)
def get_box_from_system(item, structure_indices="all", skip_digestion=False):
    """
    Getting box from system in form molsysmt.MolSys.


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
    from molsysmt.form.molsysmt_Structures import get_box_from_system as aux_get

    return aux_get(
        item.structures, structure_indices=structure_indices, skip_digestion=True
    )


@arg_digest(form=form)
def get_box_shape_from_system(item, structure_indices="all", skip_digestion=False):
    """
    Getting box shape from system in form molsysmt.MolSys.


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
    from molsysmt.form.molsysmt_Structures import get_box_shape_from_system as aux_get

    return aux_get(
        item.structures, structure_indices=structure_indices, skip_digestion=True
    )


@arg_digest(form=form)
def get_box_lengths_from_system(item, structure_indices="all", skip_digestion=False):
    """
    Getting box lengths from system in form molsysmt.MolSys.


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
    from molsysmt.form.molsysmt_Structures import get_box_lengths_from_system as aux_get

    return aux_get(
        item.structures, structure_indices=structure_indices, skip_digestion=True
    )


@arg_digest(form=form)
def get_box_angles_from_system(item, structure_indices="all", skip_digestion=False):
    """
    Getting box angles from system in form molsysmt.MolSys.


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
    from molsysmt.form.molsysmt_Structures import get_box_angles_from_system as aux_get

    return aux_get(
        item.structures, structure_indices=structure_indices, skip_digestion=True
    )


@arg_digest(form=form)
def get_box_volume_from_system(item, structure_indices="all", skip_digestion=False):
    """
    Getting box volume from system in form molsysmt.MolSys.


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
    from molsysmt.form.molsysmt_Structures import get_box_volume_from_system as aux_get

    return aux_get(
        item.structures, structure_indices=structure_indices, skip_digestion=True
    )


@arg_digest(form=form)
def get_time_from_system(item, structure_indices="all", skip_digestion=False):
    """
    Getting time from system in form molsysmt.MolSys.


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
    from molsysmt.form.molsysmt_Structures import get_time_from_system as aux_get

    return aux_get(
        item.structures, structure_indices=structure_indices, skip_digestion=True
    )


@arg_digest(form=form)
def get_temperature_from_system(item, structure_indices="all", skip_digestion=False):
    """
    Getting temperature from system in form molsysmt.MolSys.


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
    from molsysmt.form.molsysmt_Structures import get_temperature_from_system as aux_get

    return aux_get(
        item.structures, structure_indices=structure_indices, skip_digestion=True
    )


@arg_digest(form=form)
def get_potential_energy_from_system(
    item, structure_indices="all", skip_digestion=False
):
    """
    Getting potential energy from system in form molsysmt.MolSys.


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
    from molsysmt.form.molsysmt_Structures import (
        get_potential_energy_from_system as aux_get,
    )

    return aux_get(
        item.structures, structure_indices=structure_indices, skip_digestion=True
    )


@arg_digest(form=form)
def get_kinetic_energy_from_system(item, structure_indices="all", skip_digestion=False):
    """
    Getting kinetic energy from system in form molsysmt.MolSys.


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
    from molsysmt.form.molsysmt_Structures import (
        get_kinetic_energy_from_system as aux_get,
    )

    return aux_get(
        item.structures, structure_indices=structure_indices, skip_digestion=True
    )


@arg_digest(form=form)
def get_total_energy_from_system(item, structure_indices="all", skip_digestion=False):
    """
    Getting total energy from system in form molsysmt.MolSys.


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
    from molsysmt.form.molsysmt_Structures import (
        get_total_energy_from_system as aux_get,
    )

    return aux_get(
        item.structures, structure_indices=structure_indices, skip_digestion=True
    )


@arg_digest(form=form)
def get_structure_id_from_system(item, structure_indices="all", skip_digestion=False):
    """
    Getting structure id from system in form molsysmt.MolSys.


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
    from molsysmt.form.molsysmt_Structures import (
        get_structure_id_from_system as aux_get,
    )

    return aux_get(
        item.structures, structure_indices=structure_indices, skip_digestion=True
    )


@arg_digest(form=form)
def get_structure_index_from_system(
    item, structure_indices="all", skip_digestion=False
):
    """
    Getting structure index from system in form molsysmt.MolSys.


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
    from molsysmt.form.molsysmt_Structures import (
        get_structure_index_from_system as aux_get,
    )

    return aux_get(
        item.structures, structure_indices=structure_indices, skip_digestion=True
    )


@arg_digest(form=form)
def get_structure_chemical_state_index_from_system(
    item, structure_indices="all", skip_digestion=False
):
    """
    Getting structure chemical state index from system in form molsysmt.MolSys.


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

    return item._get_structure_chemical_state_indices(
        structure_indices=structure_indices, resolved=True
    ).tolist()


@arg_digest(form=form)
def get_n_structures_from_system(item, structure_indices="all", skip_digestion=False):
    """
    Counting selected structures in a native molecular system.

    Parameters
    ----------
    item : molsysmt.MolSys
        Molecular system with an optional structure axis.
    structure_indices : int, list, tuple, numpy.ndarray or None, default='all'
        Zero-based source positions. Each repetition contributes one row.
        With None the system retains its full count as metadata.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    int or None
        Number of requested rows, or None when the system has no structure axis.

    .. versionadded:: 1.0.0
    """
    total = item._get_n_structures()
    if total is None or structure_indices is None or is_all(structure_indices):
        return total
    return len(structure_indices)


@arg_digest(form=form)
def get_occupancy_from_system(item, structure_indices="all", skip_digestion=False):
    """
    Getting atom occupancies for the requested structures.

    Parameters
    ----------
    item : molsysmt.MolSys
        Molecular system supplying per-atom occupancies.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Structure indices (0-based) to include or process.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    numpy.ndarray or None
        Occupancies in requested structure order, or None when unavailable.

    .. versionadded:: 1.0.0
    """
    from molsysmt.form.molsysmt_Structures import get_occupancy_from_system as aux_get

    return aux_get(
        item.structures, structure_indices=structure_indices, skip_digestion=True
    )


@arg_digest(form=form)
def get_b_factor_from_system(item, structure_indices="all", skip_digestion=False):
    """
    Getting atom B factors for selected structures of a native molecular system.


    Parameters
    ----------
    item : molecular system
        Native MolSys providing per-structure, per-atom B factors.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Structure indices (0-based) to include or process.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    quantity or None
        B factors with shape (n_selected_structures, n_atoms) in configured
        length-squared units. Requested structure order and repetitions are
        retained. Return None when B factors are unavailable.


    .. versionadded:: 1.0.0
    """
    from molsysmt.form.molsysmt_Structures import get_b_factor_from_system as aux_get

    return aux_get(
        item.structures, structure_indices=structure_indices, skip_digestion=True
    )


@arg_digest(form=form)
def get_alternate_location_from_system(
    item, structure_indices="all", skip_digestion=False
):
    """
    Getting alternate location from system in form molsysmt.MolSys.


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
    from molsysmt.form.molsysmt_Structures import (
        get_alternate_location_from_system as aux_get,
    )

    return aux_get(
        item.structures, structure_indices=structure_indices, skip_digestion=True
    )


@arg_digest(form=form)
def get_bioassembly_from_system(item, skip_digestion=False):
    """
    Getting bioassembly from system in form molsysmt.MolSys.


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
    from molsysmt.form.molsysmt_Structures import get_bioassembly_from_system as aux_get

    return aux_get(item.structures, skip_digestion=True)


@arg_digest(form=form)
def get_n_bioassemblies_from_system(item, skip_digestion=False):
    """
    Getting n bioassemblies from system in form molsysmt.MolSys.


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
    from molsysmt.form.molsysmt_Structures import (
        get_n_bioassemblies_from_system as aux_get,
    )

    return aux_get(item.structures, skip_digestion=True)


# List of functions to be imported


__all__ = [
    name
    for name, obj in globals().items()
    if isinstance(obj, types.FunctionType) and name.startswith("get_")
]
