from molsysmt._private.argdigest import arg_digest


@arg_digest(form="pdbfixer.PDBFixer")
def to_pdbfixer_PDBFixer(
    item,
    atom_indices="all",
    structure_indices="all",
    copy_if_all=True,
    skip_digestion=False,
):
    """
    Converting from pdbfixer.PDBFixer to pdbfixer.PDBFixer.


    Parameters
    ----------
    item : molecular system
        Source PDBFixer object.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Source atom positions to retain once each in source order.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        The single pose, selected with all or [0].
    copy_if_all : bool, default=True
        Whether to copy an unrestricted input. False permits reusing the source.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    pdbfixer.PDBFixer
        Selected inventory and positions with their original OpenMM precision.


    .. versionadded:: 1.0.0
    """

    from .extract import extract

    return extract(
        item,
        atom_indices=atom_indices,
        structure_indices=structure_indices,
        copy_if_all=copy_if_all,
        skip_digestion=True,
    )
