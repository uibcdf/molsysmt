from depdigest import dep_digest

from molsysmt._private.argdigest import arg_digest


@arg_digest(form="parmed.GromacsTopologyFile")
@dep_digest("parmed")
def extract(
    item,
    atom_indices="all",
    structure_indices="all",
    copy_if_all=True,
    skip_digestion=False,
):
    """
    Retaining the complete parameterized inventory of parmed.GromacsTopologyFile.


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

    from molsysmt.form._gromacs_inventory import require_complete_inventory
    from molsysmt.form._whole_reader import require_topology_only

    from .copy import copy

    method = "parmed.GromacsTopologyFile.extract"
    require_topology_only(structure_indices, method=method)
    require_complete_inventory(item, atom_indices, method=method)
    return copy(item, skip_digestion=True) if copy_if_all else item
