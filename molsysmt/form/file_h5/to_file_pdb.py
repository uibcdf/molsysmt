from molsysmt._private.argdigest import arg_digest


@arg_digest(form="file:h5")
def to_file_pdb(
    item,
    atom_indices="all",
    structure_indices="all",
    output_filename=None,
    skip_digestion=False,
):
    """
    Converting from file:h5 to file:pdb.


    Parameters
    ----------
    item : molecular system
        Argument item.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Atom indices (0-based) to include.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Structure indices (0-based) to include or process.
    output_filename : str or pathlib.Path, default=None
        Output file path for serialization.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    file:pdb
        Resulting object in file:pdb form.

    Raises
    ------
    NotImplementedMethodError
        If an empty atom or structure selection would produce no PDB model.

    .. versionadded:: 1.0.0
    """

    from molsysmt._private.smonitor import NotImplementedMethodError
    from molsysmt._private.variables import is_all
    from molsysmt.form.molsysmt_MolSys.to_file_pdb import (
        to_file_pdb as molsysmt_MolSys_to_file_pdb,
    )

    from .to_molsysmt_MolSys import to_molsysmt_MolSys

    if any(
        not is_all(indices) and len(indices) == 0
        for indices in (atom_indices, structure_indices)
    ):
        raise NotImplementedMethodError(
            method="file:h5 to file:pdb",
            message="PDB output requires at least one atom and one structure.",
        )
    tmp_item = to_molsysmt_MolSys(
        item,
        atom_indices=atom_indices,
        structure_indices=structure_indices,
        skip_digestion=True,
    )
    tmp_item = molsysmt_MolSys_to_file_pdb(
        tmp_item, output_filename=output_filename, skip_digestion=True
    )

    return tmp_item
