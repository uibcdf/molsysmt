from molsysmt._private.argdigest import arg_digest


@arg_digest(form="string:pdbqt_text")
def get_atom_ff_type_from_atom(item, indices="all", skip_digestion=False):
    """Getting explicit PDBQT atom ff type.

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
        Source-aligned explicit values.

    .. versionadded:: 1.0.0
    """
    from molsysmt._private.pdbqt_adapter import atom_attribute

    return atom_attribute(item, "atom_ff_type", indices, text=True)


@arg_digest(form="string:pdbqt_text")
def get_atom_ff_type_from_system(item, skip_digestion=False):
    """Reading all stored AutoDock types in source atom order.

    Parameters
    ----------
    item : molecular system
        PDBQT text with its form prefix.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    numpy.ndarray
        One value per atom.

    .. versionadded:: 1.0.0
    """
    return get_atom_ff_type_from_atom(item, skip_digestion=True)
