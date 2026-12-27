import types

from molsysmt._private.argdigest import arg_digest

form = "file:crd"


@arg_digest(form=form)
def get_coordinates_from_atom(
    item, indices="all", structure_indices="all", skip_digestion=False
):
    """
    Getting coordinates from atom in form file:crd.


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
        get_coordinates_from_atom as aux_get,
    )

    from .to_molsysmt_Structures import to_molsysmt_Structures

    tmp_item = to_molsysmt_Structures(item, skip_digestion=True)
    return aux_get(
        tmp_item,
        indices=indices,
        structure_indices=structure_indices,
        skip_digestion=True,
    )


@arg_digest(form=form)
def get_coordinates_from_system(item, structure_indices="all", skip_digestion=False):
    """
    Getting coordinates from system in form file:crd.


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
        get_coordinates_from_system as aux_get,
    )

    from .to_molsysmt_Structures import to_molsysmt_Structures

    tmp_item = to_molsysmt_Structures(item, skip_digestion=True)
    return aux_get(tmp_item, structure_indices=structure_indices, skip_digestion=True)


@arg_digest(form=form)
def get_n_structures_from_system(item, structure_indices="all", skip_digestion=False):
    """Counting selected positions on the single CHARMM card structure.

    Parameters
    ----------
    item : molecular system
        CHARMM coordinate card with one structure.
    structure_indices : int, list, tuple or numpy.ndarray, default='all'
        Positions to count. Each occurrence of position zero counts once.
    skip_digestion : bool, default=False
        Skip validation for previously checked arguments.

    Returns
    -------
    int
        Selected count, including zero for an empty selection.

    .. versionadded:: 1.0.0
    """
    from molsysmt._private.variables import is_all
    from molsysmt.basic._index_validation import validate_structure_indices

    if structure_indices is None or is_all(structure_indices):
        return 1
    return len(
        validate_structure_indices(
            item,
            structure_indices,
            get_n_structures_from_system,
            count_getter=lambda _: 1,
        )
    )


@arg_digest(form=form)
def get_box_from_system(item, structure_indices="all", skip_digestion=False):
    """Returning the legacy missing periodic box result for a CHARMM card.

    Parameters
    ----------
    item : molecular system
        Path to a CHARMM coordinate card.
    structure_indices : int, list, tuple or numpy.ndarray, default='all'
        Retained for compatibility with direct adapter calls.
    skip_digestion : bool, default=False
        Skip validation for previously checked arguments.

    Returns
    -------
    None
        An optional box can come from a paired PSF reader.

    .. versionadded:: 1.0.0
    """
    return None


@arg_digest(form=form)
def get_time_from_system(item, structure_indices="all", skip_digestion=False):
    """Returning the legacy missing time result for a CHARMM card.

    Parameters
    ----------
    item : molecular system
        Path to a CHARMM coordinate card.
    structure_indices : int, list, tuple or numpy.ndarray, default='all'
        Retained for compatibility with direct adapter calls.
    skip_digestion : bool, default=False
        Skip validation for previously checked arguments.

    Returns
    -------
    None
        A single card supplies no simulation time.

    .. versionadded:: 1.0.0
    """
    return None


@arg_digest(form=form)
def get_structure_id_from_system(item, structure_indices="all", skip_digestion=False):
    """Returning the legacy missing structure identifier result for a CHARMM card.

    Parameters
    ----------
    item : molecular system
        Path to a CHARMM coordinate card.
    structure_indices : int, list, tuple or numpy.ndarray, default='all'
        Retained for compatibility with direct adapter calls.
    skip_digestion : bool, default=False
        Skip validation for previously checked arguments.

    Returns
    -------
    None
        Position zero is a structure index only.

    .. versionadded:: 1.0.0
    """
    return None


__all__ = [
    name
    for name, obj in globals().items()
    if isinstance(obj, types.FunctionType) and name.startswith("get_")
]
