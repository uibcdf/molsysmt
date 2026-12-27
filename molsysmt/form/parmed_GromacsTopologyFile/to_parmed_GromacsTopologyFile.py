from depdigest import dep_digest

from molsysmt._private.argdigest import arg_digest


@arg_digest(form="parmed.GromacsTopologyFile")
@dep_digest("parmed")
def to_parmed_GromacsTopologyFile(
    item,
    atom_indices="all",
    structure_indices="all",
    copy_if_all=True,
    skip_digestion=False,
):
    """
    Converting from parmed.GromacsTopologyFile to parmed.GromacsTopologyFile.


    Parameters
    ----------
    item : molecular system
        Parsed parmed.GromacsTopologyFile with its template and parameter information.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Complete atom inventory in source order, or 'all'.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Only 'all' retains the complete source.
    copy_if_all : bool, default=True
        Return an independent copy by default. False permits reuse.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    parmed.GromacsTopologyFile
        Complete inventory with its force-field information.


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
