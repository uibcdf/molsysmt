from molsysmt._private.argdigest import arg_digest


@arg_digest(form="mdtraj.AmberRestartFile")
def to_molsysmt_Structures(
    item, atom_indices="all", structure_indices="all", skip_digestion=False
):
    """
    Converting from mdtraj.AmberRestartFile to molsysmt.Structures.


    Parameters
    ----------
    item : molecular system
        Argument item.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Source positions (0-based), preserving repetitions and order.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Structure indices (0-based) to include or process.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    molsysmt.Structures
        Coordinates, provider time and optional cell. The MDTraj reader
        supplies zero time when the header has no time and omits velocities.
        Use the file:inpcrd path with OpenMM to recover stored velocities.


    .. versionadded:: 1.0.0
    """

    from molsysmt._recorda import captures_outputs, record_conversion_result
    from molsysmt.native import Structures

    from ._read import read_fields

    fields = read_fields(item, atom_indices, structure_indices)
    if captures_outputs():
        record_conversion_result(
            "mdtraj_restart",
            velocities="unavailable_from_reader",
            time="provider_value_or_implicit_zero"
            if fields["time"] is not None
            else "absent",
            has_box=fields["box"] is not None,
        )
    return Structures(**fields)
