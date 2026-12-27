from molsysmt._private.argdigest import arg_digest


@arg_digest(form="molsysmt.MDCRDFileHandler")
def to_molsysmt_Structures(
    item, atom_indices="all", structure_indices="all", skip_digestion=False
):
    """Reading selected AMBER structures into independent native arrays.

    Parameters
    ----------
    item : molsysmt.MDCRDFileHandler
        File bound to its particle count and box convention.
    atom_indices : array-like of int or str, default='all'
        Zero-based particle positions in requested order.
    structure_indices : array-like of int or str, default='all'
        Zero-based coordinate records in requested order.
    skip_digestion : bool, default=False
        Skip validation of previously checked arguments.

    Returns
    -------
    molsysmt.Structures
        Positions and any orthorhombic box in nm by default. Keep the
        original for the title. There are no stored times or structure IDs.

    .. versionadded:: 1.0.0
    """
    from molsysmt._recorda import record_conversion_result

    output = item._read(atom_indices, structure_indices)
    record_conversion_result(
        "amber_mdcrd",
        n_atoms=item.n_atoms,
        n_structures=len(item),
        box_shape=item.box_shape,
        layout_source="caller",
        source_unit="angstrom",
        title_omitted=bool(item.title.strip()),
        n_selected_atoms=output.n_atoms,
        n_selected_structures=output.n_structures,
    )
    return output
