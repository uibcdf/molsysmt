from molsysmt._private.argdigest import arg_digest


@arg_digest(form="string:pdb_id")
def to_string_pdb_text(
    item,
    atom_indices="all",
    structure_indices="all",
    skip_digestion=False,
    *,
    get_missing_bonds=True,
):
    """
    Converting from string:pdb_id to string:pdb_text.


    Parameters
    ----------
    item : str
        PDB accession such as ``1VII`` or ``pdb_id:1VII``.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Atom indices (0-based) to include.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Structure indices (0-based) to include or process.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    get_missing_bonds : bool, default=True
        Infer missing connectivity before writing the selected PDB records.

    Returns
    -------
    string:pdb_text
        Resulting object in string:pdb_text form.


    .. versionadded:: 1.0.0
    """

    from ..molsysmt_MolSys.to_string_pdb_text import to_string_pdb_text as export
    from ._entry import project

    system = project(item, atom_indices, structure_indices, get_missing_bonds)
    return export(system, skip_digestion=True)
