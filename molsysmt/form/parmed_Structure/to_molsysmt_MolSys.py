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

    import numpy as np

    from molsysmt._private.resident_inventory import retained_atoms
    from molsysmt._private.variables import is_all
    from molsysmt.native import MolecularMechanics

    from ._mechanical import assigned_partial_charges
    from ._projection import record_projection
    from ._read_native import read_native
    from .to_molsysmt_Structures import _read_structures

    atom_indices = retained_atoms(
        item, atom_indices, to_molsysmt_MolSys, provider="parmed"
    )
    tmp_item = read_native(item, skip_digestion=True)
    tmp_item.structures = _read_structures(item, "all", "all")
    partial_charge = assigned_partial_charges(item)
    ff_types = [
        None if atom.type in {None, ""} else str(atom.type) for atom in item.atoms
    ]
    tmp_item.molecular_mechanics = MolecularMechanics(
        partial_charge=None
        if all(value is None for value in partial_charge)
        else np.asarray(partial_charge, dtype=object),
        atom_ff_type=None if all(value is None for value in ff_types) else ff_types,
    )

    if not is_all(atom_indices) or not is_all(structure_indices):
        from molsysmt.form.molsysmt_MolSys.extract import extract

        tmp_item = extract(
            tmp_item,
            atom_indices=atom_indices,
            structure_indices=structure_indices,
            skip_digestion=True,
        )

    record_projection(item, atom_indices, "molsysmt.MolSys")
    return tmp_item
