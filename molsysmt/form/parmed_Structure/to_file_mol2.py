from depdigest import dep_digest

from molsysmt._private.argdigest import arg_digest


@arg_digest(form="parmed.Structure")
@dep_digest("parmed")
def to_file_mol2(
    item,
    atom_indices="all",
    structure_indices="all",
    output_filename=None,
    skip_digestion=False,
):
    """
    Converting from parmed.Structure to file:mol2.


    Parameters
    ----------
    item : molecular system
        Argument item.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Retain unique atoms in source topology order. MOL2 numbers them from one.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Supply one structure index. The default 'all' exports the first structure.
    output_filename : str or pathlib.Path, default=None
        New .mol2 file to publish after writing the complete record.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    file:mol2
        Resulting object in file:mol2 form.


    Notes
    -----
    The file represents one ParmEd structure. Missing atom types fall back
    to element labels. Bond orders describe the ParmEd model, including any
    inferred connectivity. All-zero charges become NO_CHARGES. Partial
    coverage is refused before writing the charge column. This export
    does not assign Tripos hybridization or parameterize a molecule.

    .. versionadded:: 1.0.0
    """

    from parmed.formats.mol2 import Mol2File
    from parmed.periodic_table import Element

    from molsysmt._private.files_and_directories import atomic_new_file
    from molsysmt._recorda import captures_outputs, record_conversion_result

    from ._file_export import incompatible, select_for_file
    from ._projection import record_projection

    selected, atoms, rows = select_for_file(
        item,
        atom_indices,
        structure_indices,
        output_filename,
        "file:mol2",
        to_file_mol2,
    )
    fallback = 0
    for atom in selected.atoms:
        if not str(atom.type or "").strip():
            if not 0 < atom.atomic_number < len(Element):
                incompatible(
                    "file:mol2",
                    "atom_type",
                    "An untyped MOL2 atom requires a known element.",
                )
            atom.type = Element[atom.atomic_number]
            fallback += 1
        labels = (atom.name, atom.type, atom.residue.name)
        if any(
            not isinstance(label, str) or not label or any(c.isspace() for c in label)
            for label in labels
        ):
            incompatible(
                "file:mol2",
                "atom_type",
                "MOL2 atom, type and group labels must be nonempty single tokens.",
            )
    if any(bond.order not in (1, 2, 3, 4, 1.5, 1.25) for bond in selected.bonds):
        incompatible(
            "file:mol2",
            "bond_order",
            "MOL2 export requires an integral order from 1 to 4, aromatic 1.5 or amide 1.25.",
        )

    with atomic_new_file(output_filename, suffix=".mol2") as staged:
        Mol2File.write(selected, str(staged))

    record_projection(item, atoms, "file:mol2", structure_indices)
    if captures_outputs():
        record_conversion_result(
            "mol2_projection",
            source_structure_index=int(rows[0]),
            atom_numbering="one_based_in_retained_order",
            n_element_fallbacks=fallback,
            charge_type="USER_CHARGES"
            if any(a.charge for a in selected.atoms)
            else "NO_CHARGES",
            bond_orders="parmed.Structure",
            n_bonds=len(selected.bonds),
            has_cell=selected.box is not None,
        )
    return output_filename
