from depdigest import dep_digest

from molsysmt._private.argdigest import arg_digest


@arg_digest(form="MDAnalysis.topology.PDBParser")
@dep_digest("MDAnalysis")
def extract(
    item,
    atom_indices="all",
    structure_indices="all",
    copy_if_all=True,
    skip_digestion=False,
):
    """
    Extracting a subset of elements or structures from form MDAnalysis.topology.PDBParser.


    Parameters
    ----------
    item : molecular system
        Argument item.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Only 'all' is supported by a whole-file parser.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Only 'all' is supported. The parser holds no structure selection.
    copy_if_all : object, default=True
        Argument copy_if_all.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    MDAnalysis.topology.PDBParser
        Resulting object in MDAnalysis.topology.PDBParser form.


    .. versionadded:: 1.0.0
    """

    from molsysmt.form._whole_reader import require_whole_reader

    require_whole_reader(
        atom_indices,
        structure_indices,
        method="copying a PDBParser",
        target="molsysmt.MolSys",
    )
    if not copy_if_all:
        return item
    from MDAnalysis.topology.PDBParser import PDBParser

    return PDBParser(item.filename)
