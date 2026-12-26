import numpy as np

from molsysmt import pyunitwizard as puw
from molsysmt._private import rust_backend as _kernels
from molsysmt._private.argdigest import arg_digest
from molsysmt._private.smonitor import NotImplementedMethodError


@arg_digest()
def unwrap(
    molecular_system,
    selection="all",
    structure_indices="all",
    syntax="MolSysMT",
    engine="MolSysMT",
    in_place=False,
    skip_digestion=False,
):
    """
    Unwrapping coordinates across periodic boundaries to produce continuous trajectories.


    Parameters
    ----------
    molecular_system : molecular system
        Molecular system in any supported MolSysMT format.
    selection : str, list, tuple, or numpy.ndarray, default='all'
        Selection string or boolean/integer array specifying elements.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Structure indices (0-based) to include or process.
    syntax : str, default='MolSysMT'
        Selection syntax used to evaluate `selection` (e.g., 'MolSysMT', 'MDTraj').
    engine : str, default='MolSysMT'
        Backend used to perform the calculation.
    in_place : bool, default=False
        Whether to modify the input molecular system in place.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    molecular system or None
        Unwrapped system when `in_place=False`, otherwise `None`.


    Raises
    ------
    NotImplementedMethodError
        If an unsupported engine is requested.
    StructuralInconsistencyError
        If box vectors are missing, malformed, non-finite, or singular.


    Notes
    -----
    This operation restores temporal continuity independently for every atom.
    It does not reconstruct a molecule within one structure. Use
    :func:`molsysmt.pbc.wrap_to_pbc` or :func:`molsysmt.pbc.wrap_to_mic` with
    ``compact='component'`` for covalent reconstruction.

    Traverse the supplied structure indices in their given order. Each
    transition uses the box of the previous selected structure, with its
    current lengths and orientation. Axis-aligned half-cell jumps use
    ties-to-even rounding; general cells retain that original-basis seed
    unless the shared MIC calculation finds a strictly shorter image.
    This nearest-image assumption cannot recover a unique physical winding
    when selected structures undersample motion across several cells.
    General row-vector cells use the same MIC primitive as periodic distances.

    Examples
    --------
    >>> import molsysmt as msm
    >>> from molsysmt.native import Structures
    >>> xyz = msm.pyunitwizard.quantity([[[0.9, 0., 0.]], [[0.1, 0., 0.]]], "nm")
    >>> box = msm.pbc.get_box_with_shape(length="1 nm", n_structures=2)
    >>> continuous = msm.pbc.unwrap(Structures(coordinates=xyz, box=box))
    >>> x = msm.pyunitwizard.get_value(continuous.coordinates, to_unit="nm")[:, 0, 0]
    >>> x.round(3).tolist()
    [0.9, 1.1]

    .. versionadded:: 1.0.0
    """

    if engine == "MolSysMT":
        from molsysmt.basic import copy, get, set

        coordinates = get(
            molecular_system,
            element="atom",
            selection=selection,
            structure_indices=structure_indices,
            syntax=syntax,
            coordinates=True,
            skip_digestion=True,
        )
        box = get(
            molecular_system,
            element="system",
            structure_indices=structure_indices,
            box=True,
            skip_digestion=True,
        )

        coordinates, length_units = puw.get_value_and_unit(coordinates)
        from molsysmt._private.pbc_validation import validate_box_array

        if box is None:
            validate_box_array(
                box,
                np.asarray(coordinates).shape[0],
                caller="molsysmt.pbc.unwrap",
            )
        box = puw.get_value(box, to_unit=length_units)

        coordinates = np.asarray(coordinates, dtype=np.float64)
        box = validate_box_array(
            box,
            coordinates.shape[0],
            caller="molsysmt.pbc.unwrap",
        )

        _kernels.unwrap(coordinates, box)

        coordinates = puw.quantity(coordinates, length_units)

    else:
        raise NotImplementedMethodError()

    if in_place:
        set(
            molecular_system,
            selection=selection,
            structure_indices=structure_indices,
            syntax=syntax,
            coordinates=coordinates,
            skip_digestion=True,
        )

        del (coordinates, box)

    else:
        tmp_molecular_system = copy(molecular_system, skip_digestion=True)

        set(
            tmp_molecular_system,
            selection=selection,
            structure_indices=structure_indices,
            syntax="MolSysMT",
            coordinates=coordinates,
            skip_digestion=True,
        )

        del (coordinates, box)

        return tmp_molecular_system
