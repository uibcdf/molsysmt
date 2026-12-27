def is_form(item):
    """
    Checking whether an item is an instance of form cupy_ndarray.


    Parameters
    ----------
    item : molecular system
        Argument item.

    Returns
    -------
    bool
        True if condition is satisfied, False otherwise.


    .. versionadded:: 1.0.0
    """
    if item is None:
        return False

    val = item
    # Safe attribute check to see if item is a quantity without calling pyunitwizard functions
    if hasattr(item, "unit") and hasattr(item, "value"):
        val = item.value
    elif hasattr(item, "units") and hasattr(item, "magnitude"):
        val = item.magnitude

    val_type_str = str(type(val))
    if "cupy" in val_type_str and "ndarray" in val_type_str:
        shape = val.shape
        if len(shape) in (1, 2, 3) and shape[-1] == 3:
            return True
    return False
