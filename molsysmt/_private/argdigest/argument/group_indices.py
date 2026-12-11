import numpy as np

from molsysmt._private.smonitor import ArgumentError

from ...variables import is_all


def digest_group_indices(group_indices, caller):
    """Checks if group_indices has the expected type and value.

    Parameters
    ----------
    indices : str or int or list or tuple or range.
        The indices

    caller: str, optional
        Name of the function or method that is being digested.
        For debugging purposes.

    Returns
    -------
    str or ndarray or None
        Either None, 'all' or an numpy array of integers with the indices.

    Raises
    -------
    ArgumentError
        If the given indices are not of the correct type.
    """

    from ._correspondence_axes import SEQUENCE_CALLERS, flat_axis

    if caller in SEQUENCE_CALLERS or caller == (
        "molsysmt.structure.get_alpha_carbon_chirality.get_alpha_carbon_chirality"
    ):
        if np.ma.isMaskedArray(group_indices):
            raise ArgumentError("group_indices", value=group_indices, caller=caller)
        return flat_axis(group_indices, "group_indices", caller)

    if group_indices is None:
        return None
    elif is_all(group_indices):
        return "all"
    elif isinstance(group_indices, (int, np.int64, np.int32)):
        return np.array([group_indices], dtype="int64")
    elif isinstance(group_indices, (np.ndarray, list, tuple, range)):
        return np.array(group_indices, dtype="int64")

    raise ArgumentError("group_indices", caller=caller, message=None)
