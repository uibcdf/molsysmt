from pathlib import Path

from . import extension_aliases

_SUFFIXES = (".cif.gz", *(f".{alias}" for alias in extension_aliases))


def is_form(item):
    """
    Checking whether an item is an instance of form file:cif.gz.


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

    if isinstance(item, Path):
        item = str(item)
    return isinstance(item, str) and item.endswith(_SUFFIXES)
