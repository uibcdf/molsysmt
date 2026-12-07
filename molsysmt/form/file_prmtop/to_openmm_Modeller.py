from molsysmt._private.argdigest import arg_digest


@arg_digest(form="file:prmtop")
def to_openmm_Modeller(
    item, atom_indices="all", coordinates=None, skip_digestion=False
):
    """
    Converting from file:prmtop to openmm.Modeller.


    Parameters
    ----------
    item : molecular system
        Argument item.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Atom indices (0-based) to include.
    coordinates : object, default=None
        Positions for the complete source axis or the retained atom axis in
        source order. Coordinates are required because PRMTOP stores topology.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    openmm.Modeller
        Resulting object in openmm.Modeller form.


    .. versionadded:: 1.0.0
    """

    from molsysmt.form.openmm_Topology.to_openmm_Modeller import (
        to_openmm_Modeller as openmm_Topology_to_openmm_Modeller,
    )

    from ._coordinate_export import prepare_export

    topology, coordinates = prepare_export(
        item, atom_indices, coordinates, "molsysmt.form.file_prmtop.to_openmm_Modeller"
    )
    tmp_item = openmm_Topology_to_openmm_Modeller(
        topology, coordinates=coordinates, skip_digestion=True
    )

    return tmp_item
