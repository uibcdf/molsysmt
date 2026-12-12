from depdigest import dep_digest

from molsysmt._private.argdigest import arg_digest


@arg_digest(form="file:mol2")
@dep_digest("parmed")
def to_parmed_Structure(
    item, atom_indices="all", structure_indices="all", skip_digestion=False
):
    """
    Converting from file:mol2 to parmed.Structure.


    Parameters
    ----------
    item : molecular system
        Argument item.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Atom indices (0-based) to include.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Structure indices (0-based) to include or process.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    parmed.Structure
        Resulting object in parmed.Structure form.


    .. versionadded:: 1.0.0
    """

    from molsysmt._private.resident_inventory import retained_atoms
    from molsysmt.basic._index_validation import validate_structure_indices
    from molsysmt.form.parmed_Structure import extract

    from ._reader import read_mol2

    tmp_item, _ = read_mol2(item)
    atom_indices = retained_atoms(
        tmp_item, atom_indices, to_parmed_Structure, provider="parmed"
    )
    structure_indices = validate_structure_indices(
        tmp_item, structure_indices, to_parmed_Structure, count_getter=lambda _: 1
    )
    tmp_item = extract(
        tmp_item,
        atom_indices=atom_indices,
        structure_indices=structure_indices,
        copy_if_all=False,
        skip_digestion=True,
    )

    return tmp_item
