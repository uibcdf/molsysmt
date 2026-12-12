from io import StringIO

from molsysmt._private.argdigest import arg_digest


@arg_digest(form="string:pdb_text")
def to_molsysmt_PDBFileHandler(
    item, skip_digestion=False, *, atom_indices="all", structure_indices="all"
):
    """
    Converting from string:pdb_text to molsysmt.PDBFileHandler.


    Parameters
    ----------
    item : molecular system
        Argument item.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.
    atom_indices : str, default='all'
        Use 'all' to keep the complete source atom axis.
    structure_indices : str, default='all'
        Use 'all' to keep every source structure.

    Returns
    -------
    molsysmt.PDBFileHandler
        Open reader owned by the caller. Close it after use.

    Raises
    ------
    NotImplementedMethodError
        If a subset is requested. Convert to MolSys or Structures for a selection.


    .. versionadded:: 1.0.0
    """

    from molsysmt.form._whole_reader import require_whole_reader

    require_whole_reader(
        atom_indices,
        structure_indices,
        method="string:pdb_text to molsysmt.PDBFileHandler",
    )
    from molsysmt.native import PDBFileHandler

    tmp_item = StringIO(item)

    return PDBFileHandler(tmp_item, io_mode="r")
