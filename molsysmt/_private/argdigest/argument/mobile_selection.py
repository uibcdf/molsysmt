from ._correspondence_axes import flat_axis


def digest_mobile_selection(mobile_selection, caller=None):
    return flat_axis(mobile_selection, "selection", caller, allow_boolean=True)
