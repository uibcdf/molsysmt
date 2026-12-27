from molsysmt._private.argdigest import arg_digest


@arg_digest(form="openmm.CharmmCrdFile")
def to_molsysmt_MolSys(
    item, atom_indices="all", structure_indices="all", skip_digestion=False
):
    """Reading an OpenMM CHARMM coordinate card into one native system.

    Parameters
    ----------
    item : openmm.CharmmCrdFile
        Parsed card with atom numbers, names, segment and group labels,
        and Cartesian positions.
    atom_indices : int, list, tuple or numpy.ndarray, default='all'
        Positions to keep in native inventory order.
    structure_indices : int, list, tuple or numpy.ndarray, default='all'
        Occurrences of the only structure at position zero.
    skip_digestion : bool, default=False
        Skip validation for previously checked arguments.

    Returns
    -------
    molsysmt.MolSys
        Independent inventory and coordinates, in nm by default. Segment
        names delimit chains. No chemical state or box is inferred.

    Notes
    -----
    Keep the source for card titles, per-atom weights and additional
    provider properties. The conversion report identifies these omissions.

    Examples
    --------
    >>> import molsysmt as msm
    >>> card = msm.convert(msm.systems["POPC"]["popc.crd"], to_form="openmm.CharmmCrdFile")
    >>> msm.get(msm.convert(card), n_atoms=True, n_structures=True)
    [134, 1]

    .. versionadded:: 1.0.0
    """
    from molsysmt._recorda import record_conversion_result
    from molsysmt.form.file_crd._card import topology
    from molsysmt.native import MolSys, Structures

    from ._projection import omitted_fields
    from .get_structural_attributes import get_coordinates_from_atom

    inventory = topology(item)
    structures = Structures()
    structures.append(coordinates=get_coordinates_from_atom(item, skip_digestion=True))
    result = MolSys._from_partial_domains(
        topology=inventory, structures=structures
    ).extract(
        atom_indices=atom_indices,
        structure_indices=structure_indices,
        copy_if_all=False,
        skip_digestion=True,
    )
    record_conversion_result(
        "crd_coordinates",
        reader="openmm.app.CharmmCrdFile",
        n_source_structures=1,
        stored_structure_id=False,
        n_selected_atoms=result.topology.n_atoms,
        n_selected_structures=result.structures.n_structures,
        omitted_fields=[field for field, _ in omitted_fields(item)],
    )
    return result
