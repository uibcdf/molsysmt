from molsysmt._private.argdigest import arg_digest


@arg_digest(form="openff.Molecule")
def extract(
    item,
    atom_indices="all",
    structure_indices="all",
    copy_if_all=True,
    skip_digestion=False,
):
    """
    Extracting a subset of elements or structures from form openff.Molecule.


    Parameters
    ----------
    item : molecular system
        Argument item.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Atom indices (0-based) to include.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Structure indices (0-based) to include or process.
    copy_if_all : object, default=True
        Argument copy_if_all.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    openff.Molecule
        Resulting object in openff.Molecule form.

    Notes
    -----
    Whole-inventory copies and conformer selections use the native OpenFF
    molecule and preserve its atom metadata and properties. With all axes
    unchanged, ``copy_if_all=False`` returns the source. Changing the atom
    inventory uses the RDKit graph-subset adapter.

    .. versionadded:: 1.0.0
    """

    from ._projection import has_full_atom_axis, select_conformers

    if has_full_atom_axis(atom_indices, item.n_atoms):
        from molsysmt._recorda import captures_outputs, record_conversion_result

        result = select_conformers(item, structure_indices, copy_if_all=copy_if_all)
        if captures_outputs():
            record_conversion_result(
                "openff_copy",
                ownership="same_object" if result is item else "independent",
                n_conformers=result.n_conformers,
            )
        return result

    from openff.toolkit import Molecule

    from .to_rdkit_Mol import to_rdkit_Mol

    rdkit_molecule = to_rdkit_Mol(
        item,
        atom_indices=atom_indices,
        structure_indices=structure_indices,
        skip_digestion=True,
    )
    return Molecule.from_rdkit(rdkit_molecule, allow_undefined_stereo=True)
