from molsysmt._private.smonitor import ArgumentError

from ._correspondence_axes import flat_axis


def digest_parent_selection(parent_selection, caller=None):
    """Select source parents by expression, mask or explicit positions."""
    if parent_selection is None:
        raise ArgumentError("parent_selection", caller=caller)
    if isinstance(parent_selection, str):
        return parent_selection
    return flat_axis(parent_selection, "parent_selection", caller, allow_boolean=True)
