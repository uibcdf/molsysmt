from molsysmt._private.argdigest import arg_digest


@arg_digest(form="openff.Molecule")
def to_openff_Topology(
    item, skip_digestion=False, *, atom_indices="all", structure_indices="all"
):
    """Converting an OpenFF molecule into an independent single-molecule topology.

    Parameters
    ----------
    item : molecular system
        OpenFF molecule supplying the atom inventory and any conformers.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Complete atom inventory in source order.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Conformers to keep in the contained molecule, in the requested order.
        An empty selection excludes all conformers.

    Returns
    -------
    openff.Topology
        Independent topology retaining the selected conformers in its
        molecule. The topology-level position query exposes the first one.

    Raises
    ------
    NotCompatibleConversionError
        If the atom selection changes the inventory or its order.

    .. versionadded:: 1.0.0
    """

    from molsysmt._private.smonitor import NotCompatibleConversionError
    from molsysmt._recorda import captures_outputs, record_conversion_result
    from molsysmt.basic._index_validation import (
        validate_element_indices,
        validate_structure_indices,
    )

    from ._projection import (
        COMPLETE_ATOM_INVENTORY,
        has_full_atom_axis,
        select_conformers,
    )

    atoms = validate_element_indices(
        item,
        atom_indices,
        "atom",
        "atom_indices",
        to_openff_Topology,
        count_getter=lambda _: item.n_atoms,
    )
    if not has_full_atom_axis(atoms, item.n_atoms):
        raise NotCompatibleConversionError(
            "openff.Molecule",
            "openff.Topology",
            {"atom_indices"},
            caller=to_openff_Topology,
            message=COMPLETE_ATOM_INVENTORY,
        )

    rows = validate_structure_indices(
        item,
        structure_indices,
        to_openff_Topology,
        count_getter=lambda _: item.n_conformers,
    )
    molecule = select_conformers(item, rows, copy_if_all=False)
    topology = molecule.to_topology()
    if captures_outputs():
        record_conversion_result(
            "openff_topology_projection",
            n_atoms=topology.n_atoms,
            n_embedded_conformers=molecule.n_conformers,
        )
    return topology
