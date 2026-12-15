"""Validate the particle axis of an OpenMM callback sample."""

from molsysmt._private.smonitor import ArgumentError

from ._correspondence_axes import flat_axis


def digest_history_selection(history_selection, caller=None):
    if history_selection is None:
        return None
    if isinstance(history_selection, str):
        if history_selection == "all":
            return history_selection
    else:
        axis = flat_axis(history_selection, "history_selection", caller)
        if len(axis) and len(axis) == len(set(axis)):
            return axis
    raise ArgumentError(
        "history_selection",
        caller=caller,
        message="Supply 'all' or unique particle indices.",
    )
