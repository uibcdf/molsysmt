from depdigest import dep_digest

from molsysmt._private.argdigest import arg_digest


@arg_digest(form="parmed.GromacsTopologyFile")
@dep_digest("parmed")
def to_file_top(
    item,
    atom_indices="all",
    output_filename=None,
    skip_digestion=False,
    *,
    structure_indices="all",
):
    """
    Converting from parmed.GromacsTopologyFile to file:top.


    Parameters
    ----------
    item : molecular system
        Parameterized GROMACS topology.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Complete atom inventory in source order.
    output_filename : str or pathlib.Path, default=None
        Supply the destination path for serialization.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.
    structure_indices : {'all'}, default='all'
        Only 'all' is supported because the output contains no structures.

    Returns
    -------
    file:top
        Path of the topology written with the complete atom inventory.

    Raises
    ------
    ArgumentError
        If no destination path is supplied.
    NotImplementedMethodError
        If the request changes the atom inventory or selects structures.

    .. versionadded:: 1.0.0
    """

    from molsysmt._private.files_and_directories import str_filename
    from molsysmt._private.smonitor import ArgumentError
    from molsysmt.form._whole_reader import require_topology_only

    from ._parameterized_inventory import record_inventory, require_complete_inventory

    method = "parmed.GromacsTopologyFile to file:top"
    require_topology_only(structure_indices, method=method)
    require_complete_inventory(item, atom_indices, method=method)
    if output_filename is None:
        raise ArgumentError(
            "output_filename",
            caller=to_file_top,
            message="Supply the destination path for the GROMACS topology.",
        )
    item.write(str_filename(output_filename))
    record_inventory(item, "file:top")

    return output_filename
