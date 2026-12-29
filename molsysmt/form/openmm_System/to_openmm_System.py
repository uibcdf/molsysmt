from molsysmt._private.argdigest import arg_digest


@arg_digest(form="openmm.System")
def to_openmm_System(
    item,
    atom_indices="all",
    structure_indices="all",
    copy_if_all=True,
    skip_digestion=False,
):
    """
    Converting from openmm.System to openmm.System.


    Parameters
    ----------
    item : openmm.System
        Engine particle and force model.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Atom indices (0-based) to include.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Structure indices (0-based) to include or process.
    copy_if_all : bool, default=True
        Copy the complete System by default. False reuses the original.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    openmm.System
        The complete particle model with its forces, constraints and default box.

    Raises
    ------
    NotImplementedMethodError
        If a particle or structure subset is requested.


    .. versionadded:: 1.0.0
    """

    from molsysmt._recorda import record_conversion_result

    from .extract import extract

    result = extract(
        item,
        atom_indices=atom_indices,
        structure_indices=structure_indices,
        copy_if_all=copy_if_all,
        skip_digestion=True,
    )
    record_conversion_result(
        "openmm_access",
        ownership="same_object" if result is item else "independent_copy",
    )
    return result
