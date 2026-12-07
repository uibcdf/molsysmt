from molsysmt._private.argdigest import arg_digest


@arg_digest(form="file:prmtop")
def to_file_pdb(
    item,
    atom_indices="all",
    coordinates=None,
    output_filename=None,
    skip_digestion=False,
):
    """
    Converting from file:prmtop to file:pdb.


    Parameters
    ----------
    item : molecular system
        Argument item.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Atom indices (0-based) to include.
    coordinates : object, default=None
        Positions for the complete source axis or the retained atom axis in
        source order. Coordinates are required because PRMTOP stores topology.
    output_filename : str or pathlib.Path, default=None
        Output file path for serialization.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    file:pdb
        Resulting object in file:pdb form.


    .. versionadded:: 1.0.0
    """

    from molsysmt.form.openmm_Topology.to_file_pdb import (
        to_file_pdb as openmm_Topology_to_file_pdb,
    )

    from ._coordinate_export import prepare_export

    topology, coordinates = prepare_export(
        item, atom_indices, coordinates, "molsysmt.form.file_prmtop.to_file_pdb"
    )
    tmp_item = openmm_Topology_to_file_pdb(
        topology,
        coordinates=coordinates,
        output_filename=output_filename,
        skip_digestion=True,
    )

    return tmp_item
