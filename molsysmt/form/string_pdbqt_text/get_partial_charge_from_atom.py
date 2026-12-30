from molsysmt._private.argdigest import arg_digest


@arg_digest(form="string:pdbqt_text")
def get_partial_charge_from_atom(item, indices="all", skip_digestion=False):
    """Getting explicit PDBQT partial charge.

    Parameters
    ----------
    item : str
        Explicit pdbqt_text: string containing one supported PDBQT system.
    indices : int, list, tuple or numpy.ndarray, default='all'
        Source atom indices (0-based) to include.
    skip_digestion : bool, default=False
        Whether to skip argument digestion. Default is False.

    Returns
    -------
    numpy.ndarray
        Source-aligned explicit values in elementary charge.

    .. versionadded:: 1.0.0
    """
    from molsysmt._private.pdbqt_adapter import atom_attribute

    return atom_attribute(item, "partial_charge", indices, text=True)


@arg_digest(form="string:pdbqt_text")
def get_partial_charge_from_system(item, skip_digestion=False):
    """Reading all stored partial charges in source atom order.

    Parameters
    ----------
    item : molecular system
        PDBQT text with its form prefix.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    numpy.ndarray
        One value per atom, in elementary charge units.

    .. versionadded:: 1.0.0
    """
    return get_partial_charge_from_atom(item, skip_digestion=True)
