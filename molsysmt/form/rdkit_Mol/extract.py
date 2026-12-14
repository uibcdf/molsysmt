from molsysmt._private.argdigest import arg_digest
from molsysmt._private.variables import is_all


@arg_digest(form="rdkit.Mol")
def extract(
    item,
    atom_indices="all",
    structure_indices="all",
    copy_if_all=True,
    skip_digestion=False,
):
    """
    Extracting a subset of elements or structures from form rdkit.Mol.


    Parameters
    ----------
    item : molecular system
        Argument item.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Unique atom positions in the requested output order.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Structure indices (0-based) to include or process.
    copy_if_all : object, default=True
        Argument copy_if_all.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    rdkit.Mol
        Resulting object in rdkit.Mol form.


    .. versionadded:: 1.0.0
    """

    if is_all(atom_indices) and is_all(structure_indices):
        if copy_if_all:
            from rdkit import Chem

            return Chem.Mol(item)
        return item

    from rdkit import Chem

    output = Chem.Mol(item)
    if not is_all(atom_indices):
        from molsysmt._private.smonitor import ArgumentError
        from molsysmt.basic._index_validation import validate_element_indices

        selected = validate_element_indices(
            item,
            atom_indices,
            "atom",
            "atom_indices",
            extract,
            count_getter=lambda _: item.GetNumAtoms(),
        )
        retained = set(selected)
        if len(retained) != len(selected):
            raise ArgumentError(
                "atom_indices",
                caller=extract,
                message="RDKit atom selections require unique positions.",
            )
        remaining = [
            index for index in range(item.GetNumAtoms()) if index not in retained
        ]
        try:
            Chem.Kekulize(output, clearAromaticFlags=True)
        except Chem.KekulizeException:
            pass
        output = Chem.RenumberAtoms(output, list(selected) + remaining)
        editable = Chem.RWMol(output)
        for index in range(editable.GetNumAtoms() - 1, len(selected) - 1, -1):
            editable.RemoveAtom(index)
        output = editable.GetMol()
        Chem.SanitizeMol(output)
        Chem.AssignStereochemistry(output, cleanIt=True, force=True)

    if not is_all(structure_indices):
        conformers = list(output.GetConformers())
        selected_conformers = [
            Chem.Conformer(conformers[index]) for index in structure_indices
        ]
        output.RemoveAllConformers()
        for conformer in selected_conformers:
            output.AddConformer(conformer, assignId=False)

    return output
