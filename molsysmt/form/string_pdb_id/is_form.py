import re

pattern = re.compile(r"[0-9][A-Za-z0-9_]{3}")
pattern_extended = re.compile(r"0{4}[0-9][A-Za-z0-9_]{3}")


def _split_pdb_identifier(item):
    lowered = item.lower()
    for prefix in ("pdb_id:", "pdbid:", "pdb:", "pdb_"):
        if lowered.startswith(prefix):
            return prefix, lowered[len(prefix) :]
    return "", lowered


def is_form(item):
    """
    Checking whether an item is an instance of form string:pdb_id.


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

    if not isinstance(item, str):
        return False

    prefix, candidate = _split_pdb_identifier(item)
    return bool(
        pattern.fullmatch(candidate)
        or (prefix == "pdb_" and pattern_extended.fullmatch(candidate))
    )
