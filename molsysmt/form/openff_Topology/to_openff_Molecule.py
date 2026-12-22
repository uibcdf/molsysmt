from molsysmt._private.argdigest import arg_digest


@arg_digest(form="openff.Topology")
def to_openff_Molecule(
    item,
    skip_digestion=False,
    *,
    atom_indices="all",
    structure_indices="all",
    copy_if_all=True,
):
    """Converting an OpenFF topology containing one molecule to that molecular form.

    Parameters
    ----------
    item : molecular system
        OpenFF topology containing exactly one OpenFF Molecule.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Complete atom inventory in source order.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Selecting ``'all'`` copies the molecule's embedded conformers. An
        explicit selection indexes the topology's single exposed position
        set and can repeat it. An empty selection excludes all conformers.
    copy_if_all : bool, default=True
        Whether to copy the contained molecule when retaining all conformers.

    Returns
    -------
    openff.Molecule
        Molecule with its original atom and bond metadata. Periodic box
        vectors belong to the source topology and are reported as omitted.

    Raises
    ------
    NotCompatibleConversionError
        If the topology does not contain one OpenFF Molecule, or the atom
        selection changes the inventory or its order.

    .. versionadded:: 1.0.0
    """

    from molsysmt._private.smonitor import NotCompatibleConversionError
    from molsysmt._recorda import captures_outputs, record_conversion_result
    from molsysmt.basic._index_validation import (
        validate_element_indices,
        validate_structure_indices,
    )

    from ..openff_Molecule._projection import (
        COMPLETE_ATOM_INVENTORY,
        SINGLE_MOLECULE,
        has_full_atom_axis,
        select_conformers,
        single_molecule,
    )
    from ._geometry import describe_geometry

    molecule = single_molecule(item)
    atoms = validate_element_indices(
        item,
        atom_indices,
        "atom",
        "atom_indices",
        to_openff_Molecule,
        count_getter=lambda _: item.n_atoms,
    )
    if molecule is None or not has_full_atom_axis(atoms, item.n_atoms):
        raise NotCompatibleConversionError(
            "openff.Topology",
            "openff.Molecule",
            {"molecules" if molecule is None else "atom_indices"},
            caller=to_openff_Molecule,
            message=SINGLE_MOLECULE if molecule is None else COMPLETE_ATOM_INVENTORY,
        )

    rows = validate_structure_indices(
        item,
        structure_indices,
        to_openff_Molecule,
        count_getter=lambda _: describe_geometry(item).n_structures,
    )
    result = select_conformers(molecule, rows, copy_if_all=copy_if_all)
    if captures_outputs():
        record_conversion_result(
            "openff_molecule_projection",
            n_atoms=result.n_atoms,
            n_conformers=result.n_conformers,
            shares_source_molecule=result is molecule,
            omitted_periodic_box=item.box_vectors is not None,
        )
    return result
