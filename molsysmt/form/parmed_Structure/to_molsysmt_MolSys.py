from molsysmt._private.argdigest import arg_digest


@arg_digest(form="parmed.Structure")
def to_molsysmt_MolSys(
    item, atom_indices="all", structure_indices="all", skip_digestion=False
):
    """
    Converting from parmed.Structure to molsysmt.MolSys.


    Parameters
    ----------
    item : molecular system
        ParmEd structure supplying explicit elements, chemistry, optional
        coordinate structures/cells and available mechanical atom assignments.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Atom indices (0-based) to include.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Structure indices (0-based) to include or process.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    molsysmt.MolSys
        Native domains with element symbols in Topology and force-field labels
        and partial charges in MolecularMechanics. Unassigned provider charge
        defaults do not create known zero charges. Mixed assignments retain
        None in the existing nullable mechanics column. Box-only objects retain
        their structure axis without invented coordinates. Repeated atom
        positions retain each selected atom once in source order.
        Contiguous runs of chain labels are distinct even after selection.
        Group boundaries survive but insertion codes do not. The conversion
        imports no effective particle table, bonded force constants or
        nonbonded exceptions. Inspect the original with get_conversion_report
        before relying on a structural projection.


    .. versionadded:: 1.0.0
    """

    from molsysmt._private.resident_inventory import retained_atoms
    from molsysmt._private.variables import is_all

    from ._mechanical import atom_assignments
    from ._projection import record_projection
    from ._read_native import read_native
    from .to_molsysmt_Structures import _read_structures

    atom_indices = retained_atoms(
        item, atom_indices, to_molsysmt_MolSys, provider="parmed"
    )
    tmp_item = read_native(item, skip_digestion=True)
    tmp_item.molecular_mechanics = atom_assignments(item)

    if not is_all(atom_indices):
        from molsysmt.form.molsysmt_MolSys.extract import extract

        tmp_item = extract(
            tmp_item,
            atom_indices=atom_indices,
            skip_digestion=True,
        )

    # Project geometry once, after establishing the retained inventory.
    tmp_item.structures = _read_structures(item, atom_indices, structure_indices)
    record_projection(item, atom_indices, "molsysmt.MolSys")
    return tmp_item
