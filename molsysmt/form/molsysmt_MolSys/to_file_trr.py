from molsysmt._private.argdigest import arg_digest


@arg_digest(form="molsysmt.MolSys")
def to_file_trr(
    item,
    output_filename=None,
    atom_indices="all",
    structure_indices="all",
    skip_digestion=False,
):
    """Writing the selected structural series of a MolSys to TRR.

    Parameters
    ----------
    item : molsysmt.MolSys
        Molecular system with native coordinates or velocities.
    output_filename : str or pathlib.Path, default=None
        Destination path for the TRR trajectory.
    atom_indices : int, array-like or 'all', default='all'
        Zero-based atom indices in output order.
    structure_indices : int, array-like or 'all', default='all'
        Zero-based structure indices in output order.
    skip_digestion : bool, default=False
        Skip validation for previously digested arguments.

    Returns
    -------
    file:trr
        Path to the written trajectory.
    """
    from molsysmt._private.smonitor import ArgumentError
    from molsysmt.form.molsysmt_Structures.to_file_trr import to_file_trr as write_trr

    if item.structures is None:
        raise ArgumentError(
            "item",
            caller=to_file_trr,
            message="TRR requires a native structural series.",
        )
    return write_trr(
        item.structures,
        output_filename,
        atom_indices=atom_indices,
        structure_indices=structure_indices,
        skip_digestion=True,
    )
