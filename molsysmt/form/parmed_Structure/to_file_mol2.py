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
    inferred connectivity. All-zero charges become NO_CHARGES. This export
    does not assign Tripos hybridization or parameterize a molecule.

    .. versionadded:: 1.0.0
    """

    from pathlib import Path

    import numpy as np
    from parmed.formats.mol2 import Mol2File
    from parmed.periodic_table import Element

    from molsysmt._private.files_and_directories import atomic_new_file
    from molsysmt._private.resident_inventory import retained_atoms
    from molsysmt._private.smonitor import ArgumentError, NotCompatibleConversionError
    from molsysmt._private.variables import is_all
    from molsysmt._recorda import captures_outputs, record_conversion_result
    from molsysmt.basic._index_validation import validate_structure_indices

    from .extract import extract

    def incompatible(reason):
        raise NotCompatibleConversionError(
            "parmed.Structure",
            "file:mol2",
            {"coordinates", "atom_type", "bond_order"},
            caller=to_file_mol2,
            message=reason,
        )

    if output_filename is None or Path(output_filename).suffix.lower() != ".mol2":
        raise ArgumentError(
            "output_filename",
            caller=to_file_mol2,
            message="Supply a new .mol2 file path.",
        )
    atoms = retained_atoms(item, atom_indices, to_file_mol2, provider="parmed")
    if not item.atoms or (not is_all(atoms) and not atoms) or item.coordinates is None:
        incompatible("A MOL2 record needs at least one atom with coordinates.")
    rows = validate_structure_indices(
        item,
        structure_indices,
        to_file_mol2,
        count_getter=lambda _: len(item.get_coordinates("all")),
    )
    if is_all(rows):
        rows = [0]
    if rows is None or len(rows) != 1:
        raise ArgumentError(
            "structure_indices",
            caller=to_file_mol2,
            message="Select exactly one structure for MOL2 export.",
        )

    selected = extract(
        item,
        atom_indices=atoms,
        structure_indices=rows,
        copy_if_all=True,
        skip_digestion=True,
    )
    if not np.isfinite(selected.coordinates).all() or (
        selected.box is not None and not np.isfinite(selected.box).all()
    ):
        incompatible("MOL2 coordinates and cell values must be finite.")
    # ParmEd writes atom records in residue order but indexes bonds in atom order.
    if [atom.idx for residue in selected.residues for atom in residue] != list(
        range(len(selected.atoms))
    ):
        incompatible(
            "MOL2 requires atoms grouped by residue for unambiguous bond endpoints."
        )
    fallback = 0
    for atom in selected.atoms:
        if not str(atom.type or "").strip():
            if not 0 < atom.atomic_number < len(Element):
                incompatible("An untyped MOL2 atom requires a known element.")
            atom.type = Element[atom.atomic_number]
            fallback += 1
        labels = (atom.name, atom.type, atom.residue.name)
        if any(
            not isinstance(label, str) or not label or any(c.isspace() for c in label)
            for label in labels
        ):
            incompatible(
                "MOL2 atom, type and group labels must be nonempty single tokens."
            )
        if not np.isfinite(atom.charge):
            incompatible("MOL2 charges must be finite.")
    if any(bond.order not in (1, 2, 3, 4, 1.5, 1.25) for bond in selected.bonds):
        incompatible(
            "MOL2 export requires an integral order from 1 to 4, aromatic 1.5 or amide 1.25."
        )

    with atomic_new_file(output_filename, suffix=".mol2") as staged:
        Mol2File.write(selected, str(staged))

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
