from depdigest import dep_digest

from molsysmt._private.argdigest import arg_digest


@arg_digest(form="file:pdb")
@dep_digest("parmed")
def to_file_mol2(
    item,
    atom_indices="all",
    structure_indices="all",
    output_filename=None,
    skip_digestion=False,
):
    """
    Converting from file:pdb to file:mol2.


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

    from molsysmt.form.parmed_Structure.to_file_mol2 import (
        to_file_mol2 as parmed_Structure_to_file_mol2,
    )

    from .to_parmed_Structure import to_parmed_Structure

    tmp_item = to_parmed_Structure(item, skip_digestion=True)
    from molsysmt._private.variables import is_all

    from ._model_records import record_projection

    record_projection(
        "parmed.Structure",
        [0] if is_all(structure_indices) else structure_indices,
        connectivity="parmed_pdb_reader",
    )
    tmp_item = parmed_Structure_to_file_mol2(
        tmp_item,
        atom_indices=atom_indices,
        structure_indices=structure_indices,
        output_filename=output_filename,
        skip_digestion=True,
    )

    return tmp_item
