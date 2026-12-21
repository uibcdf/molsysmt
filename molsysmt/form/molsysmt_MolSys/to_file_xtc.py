from molsysmt._private.argdigest import arg_digest


@arg_digest(form="molsysmt.MolSys")
def to_file_xtc(
    item,
    output_filename=None,
    atom_indices="all",
    structure_indices="all",
    skip_digestion=False,
):
    """Writing the selected structural series of a MolSys to XTC.

    Parameters
    ----------
    item : molsysmt.MolSys
        Molecular system with native coordinates.
    output_filename : str or pathlib.Path, default=None
        Destination path for the XTC trajectory.
    atom_indices : int, array-like or 'all', default='all'
        Zero-based atom indices in output order.
    structure_indices : int, array-like or 'all', default='all'
        Zero-based structure indices in output order.
    skip_digestion : bool, default=False
        Skip validation for previously digested arguments.

    Returns
    -------
    file:xtc
        Path to the written trajectory.
    """
    from molsysmt._private.smonitor import ArgumentError
    from molsysmt.form.molsysmt_Structures.to_file_xtc import to_file_xtc as write_xtc

    if item.structures is None:
        raise ArgumentError(
            "item", caller=to_file_xtc, message="XTC requires coordinates."
        )
    return write_xtc(
        item.structures,
        output_filename,
        atom_indices=atom_indices,
        structure_indices=structure_indices,
        skip_digestion=True,
    )
