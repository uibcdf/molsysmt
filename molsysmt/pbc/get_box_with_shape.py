import numpy as np

from molsysmt import pyunitwizard as puw
from molsysmt._private.argdigest import arg_digest
from molsysmt._private.smonitor import (
    InternalAlgorithmError,
)


@arg_digest()
def get_box_with_shape(
    shape="cubic", length="1 nm", n_structures=1, skip_digestion=False
):
    """
    Constructing a box matrix for a given shape.


    Parameters
    ----------
    shape : str, default='cubic'
        Geometric shape of the periodic box.
    length : PyUnitWizard quantity, default='1 nm'
        One finite, strictly positive scalar edge length used to construct
        the periodic box. A three-length vector is not one shape parameter.
    n_structures : int, default=1
        Number of identical box matrices to return.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    quantity
        Box array of shape `(n_structures, 3, 3)` in the specified length units.

    Raises
    ------
    ArgumentError
        If length is not one finite, strictly positive edge length.

    Examples
    --------
    >>> import molsysmt as msm
    >>> cells = msm.pbc.get_box_with_shape(shape="cubic", length="2 nm", n_structures=3)
    >>> cells.shape
    (3, 3, 3)
    >>> msm.pyunitwizard.get_value(cells[0], to_unit="nm").diagonal().tolist()
    [2.0, 2.0, 2.0]

    .. versionadded:: 1.0.0
    """

    length_value, length_unit = puw.get_value_and_unit(length)
    from molsysmt._private.smonitor import ArgumentError

    from ._cell_domain import validate_lengths

    length_value = np.asarray(length_value, dtype=np.float64)
    caller = "molsysmt.pbc.get_box_with_shape"
    if length_value.size != 1:
        raise ArgumentError(
            "length",
            caller=caller,
            message="length must be one scalar edge length for the requested shape.",
        )
    validate_lengths(length_value, argument="length", caller=caller)
    length_value = float(length_value.reshape(-1)[0])

    match shape:
        case "cubic":
            box = np.eye(3, dtype=np.float64)

        case "truncated octahedral":
            box = np.array(
                [
                    [1.0, 0.0, 0.0],
                    [1.0 / 3.0, 2.0 * np.sqrt(2.0) / 3.0, 0.0],
                    [-1.0 / 3.0, np.sqrt(2.0) / 3.0, np.sqrt(6.0) / 3.0],
                ],
                dtype=np.float64,
            )

        case "rhombic dodecahedral":
            box = np.array(
                [[1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.5, 0.5, np.sqrt(2) / 2]],
                dtype=np.float64,
            )

        case _:
            raise InternalAlgorithmError(
                "Unexpected empty state", caller="molsysmt.pbc.get_box_with_shape"
            )
    box = np.reshape(box, (1, 3, 3))
    box = length_value * box
    box = np.repeat(box, repeats=n_structures, axis=0)
    box = puw.quantity(box, length_unit)
    box = puw.standardize(box)

    return box
