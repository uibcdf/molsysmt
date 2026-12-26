def is_group_type(group_type):
    """
    Checking if a string represents a valid, recognized group type in MolSysMT.

    Parameters
    ----------
    group_type : str
        Singular or plural group category, such as 'amino acid' or 'amino acids'.

    Returns
    -------
    bool
        True if recognized group type, False otherwise.

    Examples
    --------
    >>> import molsysmt as msm
    >>> msm.element.group.is_group_type("amino acids")
    True
    >>> msm.element.group.is_group_type("GLY")
    False

    .. versionadded:: 1.0.0
    """

    from molsysmt.element.group import _group_types, _plural_group_types_to_singular

    output = False

    if group_type in _group_types:
        output = True

    elif group_type in _plural_group_types_to_singular:
        output = True

    return output
