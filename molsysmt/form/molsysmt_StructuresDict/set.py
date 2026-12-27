import numpy as np

from molsysmt import pyunitwizard as _puw
from molsysmt._private.argdigest import arg_digest as _arg_digest
from molsysmt._private.variables import is_all as _is_all


def set_coordinates_to_atom(item, indices="all", structure_indices="all", value=None):
    """
    Setting a structure-first coordinate population in a StructuresDict.


    Parameters
    ----------
    item : dict
        Structural dictionary with a unit-bearing coordinates array shaped
        (n_structures, n_atoms, 3). Mutation is performed in place.
    indices : int, list, tuple, numpy.ndarray or str, default='all'
        Atom indices selecting the second coordinate axis. Explicit list
        order and repetitions define the incoming atom population.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Structure indices selecting the first coordinate axis, in supplied
        order. Both explicit selections form a Cartesian product.
    value : quantity or None, default=None
        Coordinate block with shape (n_selected_structures, n_selected_atoms, 3).
        Its length units are converted to the dictionary's stored units.

    Returns
    -------
    None
        Coordinates are updated on the requested population. Boxes and
        coordinates outside that population remain unchanged.

    Notes
    -----
    This adapter delivery function receives index/value validation from the
    public basic.set boundary; it does not reinterpret or transpose square
    selections.

    Examples
    --------
    >>> import molsysmt as msm
    >>> import numpy as np
    >>> molsys = {'coordinates': msm.pyunitwizard.quantity(np.zeros((3, 4, 3)), 'nm')}
    >>> msm.set(molsys, selection=[3, 1], structure_indices=[2, 0],
    ...     coordinates=msm.pyunitwizard.quantity(np.ones((2, 2, 3)), 'angstrom'))
    >>> xyz = msm.pyunitwizard.get_value(molsys['coordinates'], to_unit='nm')
    >>> np.allclose(xyz[2, [3, 1]], 0.1) and np.allclose(xyz[1], 0)
    True

    .. versionadded:: 1.0.0
    """

    _set_series(item, "coordinates", value, structure_indices, indices)


def _set_series(item, name, value, rows, atoms="all"):
    """Prepare one replacement while preserving units and untouched array storage."""
    from molsysmt._private.smonitor import ArgumentError
    from molsysmt.native.structures import _assign_atom_observation

    from ._axes import dimensions

    current = item.get(name)
    partial = not (_is_all(rows) and _is_all(atoms))
    caller = "molsysmt.set"
    if value is None:
        if partial:
            raise ArgumentError(
                name, caller=caller, message="Only a complete series can be cleared."
            )
        item.pop(name, None)
        return

    if name == "structure_id":
        block = np.array(
            [None if label is None else str(label) for label in value], dtype=object
        )
        unit = None
    elif name == "occupancy":
        block = np.asarray(value)
        unit = None
    else:
        unit = _puw.get_unit(value if current is None else current)
        block = np.asarray(_puw.get_value(value, to_unit=unit))

    if not partial:
        candidate = block.copy()
    else:
        shape = dimensions(item, caller)
        if current is None:
            candidate = None
        else:
            raw = _puw.get_value(current) if unit is not None else current
            if name == "box" and len(raw) == 1 and shape[0] > 1:
                raw = np.broadcast_to(raw, (shape[0], 3, 3))
            candidate = np.array(
                raw, dtype=np.result_type(np.asarray(raw), block), copy=True
            )
        if name in {"occupancy", "b_factor"}:
            candidate = _assign_atom_observation(candidate, block, atoms, rows, shape)
        elif candidate is None:
            raise ArgumentError(
                name,
                caller=caller,
                message=f"Initialize {name} before editing a subset.",
            )
        elif _is_all(atoms):
            candidate[rows] = block
        elif _is_all(rows):
            candidate[:, atoms] = block
        else:
            candidate[np.ix_(rows, atoms)] = block

    result = _puw.quantity(candidate, unit) if unit is not None else candidate
    dimensions({**item, name: result}, caller)
    item[name] = result


@_arg_digest(form="molsysmt.StructuresDict")
def set_velocities_to_atom(
    item, indices="all", structure_indices="all", value=None, skip_digestion=False
):
    """Setting atom velocities in a structural dictionary.

    Parameters
    ----------
    item : dict
        Structural dictionary whose other series must remain aligned.
    indices : int, list, tuple or numpy.ndarray, default='all'
        Atoms to update within each selected structure.
    structure_indices : int, list, tuple or numpy.ndarray, default='all'
        Positions on the first axis in assignment order.
    value : quantity or None, default=None
        Velocity vectors aligned to the selected structures and atoms, in length per time.
        None clears the complete series.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    None
        The dictionary receives the updated atom velocities.

    .. versionadded:: 1.0.0
    """
    _set_series(item, "velocities", value, structure_indices, indices)


@_arg_digest(form="molsysmt.StructuresDict")
def set_occupancy_to_atom(
    item, indices="all", structure_indices="all", value=None, skip_digestion=False
):
    """Setting site occupancies in a structural dictionary.

    Parameters
    ----------
    item : dict
        Structural dictionary whose other series must remain aligned.
    indices : int, list, tuple or numpy.ndarray, default='all'
        Atoms to update within each selected structure.
    structure_indices : int, list, tuple or numpy.ndarray, default='all'
        Positions on the first axis in assignment order.
    value : array-like or None, default=None
        Dimensionless observations. A first subset write leaves other sites unknown.
        None clears the complete series.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    None
        The dictionary receives the updated site occupancies.

    .. versionadded:: 1.0.0
    """
    _set_series(item, "occupancy", value, structure_indices, indices)


@_arg_digest(form="molsysmt.StructuresDict")
def set_b_factor_to_atom(
    item, indices="all", structure_indices="all", value=None, skip_digestion=False
):
    """Setting displacement factors in a structural dictionary.

    Parameters
    ----------
    item : dict
        Structural dictionary whose other series must remain aligned.
    indices : int, list, tuple or numpy.ndarray, default='all'
        Atoms to update within each selected structure.
    structure_indices : int, list, tuple or numpy.ndarray, default='all'
        Positions on the first axis in assignment order.
    value : quantity or None, default=None
        Area-valued observations. A first subset write leaves other sites unknown.
        None clears the complete series.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    None
        The dictionary receives the updated displacement factors.

    .. versionadded:: 1.0.0
    """
    _set_series(item, "b_factor", value, structure_indices, indices)


@_arg_digest(form="molsysmt.StructuresDict")
def set_time_to_system(item, structure_indices="all", value=None, skip_digestion=False):
    """Setting observation times in a structural dictionary.

    Parameters
    ----------
    item : dict
        Structural dictionary whose other series must remain aligned.
    structure_indices : int, list, tuple or numpy.ndarray, default='all'
        Positions on the first axis in assignment order.
    value : quantity or None, default=None
        Time values aligned to the selected structures.
        None clears the complete series.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    None
        The dictionary receives the updated observation times.

    .. versionadded:: 1.0.0
    """
    _set_series(item, "time", value, structure_indices)


@_arg_digest(form="molsysmt.StructuresDict")
def set_box_to_system(item, structure_indices="all", value=None, skip_digestion=False):
    """Setting box vectors in a structural dictionary.

    Parameters
    ----------
    item : dict
        Structural dictionary whose other series must remain aligned.
    structure_indices : int, list, tuple or numpy.ndarray, default='all'
        Positions on the first axis in assignment order.
    value : quantity or None, default=None
        One length-valued matrix per selected structure with vectors as rows.
        A single stored matrix applies to all structures until a partial edit.
        None clears the complete series.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    None
        The dictionary receives the updated box vectors.

    .. versionadded:: 1.0.0
    """
    _set_series(item, "box", value, structure_indices)


@_arg_digest(form="molsysmt.StructuresDict")
def set_structure_id_to_system(
    item, structure_indices="all", value=None, skip_digestion=False
):
    """Setting structure labels in a structural dictionary.

    Parameters
    ----------
    item : dict
        Structural dictionary whose other series must remain aligned.
    structure_indices : int, list, tuple or numpy.ndarray, default='all'
        Positions on the first axis in assignment order.
    value : array-like or None, default=None
        Labels in observation order. Numeric identifiers are stored as strings.
        None clears the complete series.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    None
        The dictionary receives the updated structure labels.

    .. versionadded:: 1.0.0
    """
    _set_series(item, "structure_id", value, structure_indices)
