"""Validate destination axes and preserve labels shared by resident MDTraj forms."""

from molsysmt._private.smonitor import ArgumentError
from molsysmt._private.variables import is_all


def destinations(indices, count, argument):
    if is_all(indices):
        return range(count)
    if (
        indices is None
        or len(set(indices)) != len(indices)
        or any(i < 0 or i >= count for i in indices)
    ):
        raise ArgumentError(
            argument,
            caller="molsysmt.set",
            message="Select distinct positions on the MDTraj destination axis.",
        )
    return indices


def identifier(label):
    """Keep an integer where the spelling survives a round trip."""
    if label is None:
        return None
    try:
        number = int(label)
    except ValueError:
        return label
    return number if str(number) == str(label) else label
