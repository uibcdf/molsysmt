from depdigest import dep_digest

from molsysmt._private.argdigest import arg_digest


@arg_digest(form="string:pdb_id")
@dep_digest("pdbfixer")
def to_pdbfixer_PDBFixer(
    item, atom_indices="all", structure_indices="all", skip_digestion=False
):
    """
    Converting from string:pdb_id to pdbfixer.PDBFixer.


    Parameters
    ----------
    item : str
        PDB accession such as ``1VII`` or ``pdb_id:1VII``.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Atom indices (0-based) to include.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        A single model position in the deposited PDB file. The default uses the first model.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    pdbfixer.PDBFixer
        Resulting object in pdbfixer.PDBFixer form.


    .. versionadded:: 1.0.0
    """

    from pathlib import Path
    from tempfile import TemporaryDirectory

    from ..file_pdb.download import _rcsb_url
    from ..file_pdb.to_pdbfixer_PDBFixer import to_pdbfixer_PDBFixer as read_pdb
    from ._entry import accession
    from .to_file_pdb import to_file_pdb

    with TemporaryDirectory() as directory:
        path = to_file_pdb(
            item,
            output_filename=str(Path(directory) / "entry.pdb"),
            skip_digestion=True,
        )
        result = read_pdb(
            path,
            atom_indices=atom_indices,
            structure_indices=structure_indices,
            skip_digestion=True,
        )
    result.source = _rcsb_url(accession(item))
    return result
