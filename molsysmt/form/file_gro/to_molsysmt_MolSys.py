from molsysmt._private.argdigest import arg_digest


@arg_digest(form="file:gro")
def to_molsysmt_MolSys(
    item,
    atom_indices="all",
    structure_indices="all",
    get_missing_bonds=True,
    skip_digestion=False,
    *,
    from_naming_scheme=None,
):
    """
    Converting from file:gro to molsysmt.MolSys.


    Parameters
    ----------
    item : molecular system
        Path to a GRO file.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Source atom positions retained after inventory reconstruction.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Positions in the single-entry structure axis. Zero may repeat.
    get_missing_bonds : bool, default=True
        Infer candidate bonds on the complete first entry. Group-based
        molecule membership is reconstructed independently of this option.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.
    from_naming_scheme : str or none, optional
        Explicit source group-name convention, applied before classification
        and candidate connectivity inference. Defaults to None (undeclared).

    Returns
    -------
    molsysmt.MolSys
        Selected system with inferred molecule membership. The reader
        separates lipid groups named POPC, DOPC, DSPC or DMPC.


    .. versionadded:: 1.0.0
    """

    from molsysmt.form.molsysmt_GROFileHandler.to_molsysmt_MolSys import (
        to_molsysmt_MolSys as molsysmt_GROFileHandler_to_molsysmt_MolSys,
    )

    from .to_molsysmt_GROFileHandler import to_molsysmt_GROFileHandler

    handler = to_molsysmt_GROFileHandler(item, skip_digestion=True)
    try:
        return molsysmt_GROFileHandler_to_molsysmt_MolSys(
            handler,
            atom_indices=atom_indices,
            structure_indices=structure_indices,
            get_missing_bonds=get_missing_bonds,
            from_naming_scheme=from_naming_scheme,
            skip_digestion=True,
        )
    finally:
        handler.close()
