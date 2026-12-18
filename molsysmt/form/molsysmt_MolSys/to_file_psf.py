from depdigest import dep_digest

from molsysmt._private.argdigest import arg_digest


@arg_digest(form="molsysmt.MolSys")
@dep_digest("parmed")
def to_file_psf(item, atom_indices="all", output_filename=None, skip_digestion=False):
    """
    Writing a native chemical graph and working atom assignments to PSF.

    Parameters
    ----------
    item : molecular system
        Source inventory and its available assignments.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Select the native inventory before converting to ParmEd.
    output_filename : str or pathlib.Path, default=None
        New .psf path to publish after successful serialization.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    str or pathlib.Path
        Supplied destination path.

    Notes
    -----
    The structural ParmEd adapter validates the reference state, labels
    and bonds. Supply partial charges and force-field types for all
    selected atoms. Each atom needs an element for its reference mass in daltons.
    Keep the parameter source separately for force-field calculations.

    .. versionadded:: 1.0.0
    """

    import parmed as pmd

    from molsysmt._private.smonitor import NotCompatibleConversionError
    from molsysmt._recorda import record_conversion_result
    from molsysmt.form.file_psf._projection import inventory
    from molsysmt.form.parmed_Structure._from_native import export_native
    from molsysmt.form.parmed_Structure.to_file_psf import to_file_psf as write_psf

    selected, bonds, issues = inventory(item, atom_indices)
    if issues:
        raise NotCompatibleConversionError(
            "molsysmt.MolSys",
            "file:psf",
            {issue.attribute for issue in issues},
            message=" ".join(issue.reason for issue in issues),
        )
    structure = export_native(
        selected.topology, molecular_mechanics=selected.molecular_mechanics
    )
    # PSF uses only the endpoints of each Bond. Keep this temporary graph
    # private so ParmEd's default order cannot become a chemical assignment.
    for bond in bonds.itertuples(index=False):
        a = structure.atoms[int(bond.atom1_index)]
        b = structure.atoms[int(bond.atom2_index)]
        structure.bonds.append(pmd.Bond(a, b))
    result = write_psf(structure, output_filename=output_filename, skip_digestion=True)
    record_conversion_result(
        "psf_source",
        mass_source="element_reference",
        bond_order_encoded=False,
        n_bonds=len(bonds),
        chemical_state_index=selected.chemical_states.reference_chemical_state_index,
        coordinates_omitted=item.structures is not None
        and item.structures.coordinates is not None,
    )
    return result
