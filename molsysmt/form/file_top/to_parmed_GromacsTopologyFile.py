from depdigest import dep_digest

from molsysmt._private.argdigest import arg_digest


@arg_digest(form="file:top")
@dep_digest("parmed")
def to_parmed_GromacsTopologyFile(
    item, atom_indices="all", skip_digestion=False, *, structure_indices="all"
):
    """
    Converting from file:top to parmed.GromacsTopologyFile.


    Parameters
    ----------
    item : molecular system
        GROMACS topology path.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Complete atom inventory in source order.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.
    structure_indices : {'all'}, default='all'
        Only 'all' is supported because the input contains no structures.

    Returns
    -------
    parmed.GromacsTopologyFile
        Parameterized topology retaining the original atom axis.

    Raises
    ------
    NotImplementedMethodError
        If the request changes the atom inventory or selects structures.

    .. versionadded:: 1.0.0
    """

    import parmed

    from molsysmt._private.files_and_directories import str_filename
    from molsysmt.form._whole_reader import require_topology_only
    from molsysmt.form.parmed_GromacsTopologyFile._parameterized_inventory import (
        record_inventory,
        require_complete_inventory,
    )

    method = "file:top to parmed.GromacsTopologyFile"
    require_topology_only(structure_indices, method=method)
    topology = parmed.load_file(str_filename(item))
    require_complete_inventory(topology, atom_indices, method=method)
    record_inventory(topology, "parmed.GromacsTopologyFile")
    return topology
