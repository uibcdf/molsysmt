from ._correspondence_axes import flat_axis


def digest_mobile_selection(mobile_selection, caller=None):
    if isinstance(mobile_selection, str):
        return mobile_selection
    return flat_axis(mobile_selection, "mobile_selection", caller, allow_boolean=True)
