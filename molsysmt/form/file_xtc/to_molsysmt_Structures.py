from molsysmt._private.argdigest import arg_digest


@arg_digest(form="file:xtc")
def to_molsysmt_Structures(
    item, atom_indices="all", structure_indices="all", skip_digestion=False
):
    """
    Converting from file:xtc to molsysmt.Structures.


    Parameters
    ----------
    item : molecular system
        Argument item.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Atom indices (0-based) to include.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Structure indices (0-based) to include or process.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    molsysmt.Structures
        Resulting object in molsysmt.Structures form.


    .. versionadded:: 1.0.0
    """

    from molsysmt.form._mdtraj_trajectory import read_trajectory
    from molsysmt.native.xtc_file_handler import XtcFileHandler

    with XtcFileHandler(item) as reader:
        return read_trajectory(
            reader,
            atom_indices,
            structure_indices,
            format_name="xtc",
            borrowed=False,
            record=True,
        )
