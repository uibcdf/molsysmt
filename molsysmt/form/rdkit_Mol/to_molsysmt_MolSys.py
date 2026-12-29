from molsysmt._private.argdigest import arg_digest


@arg_digest(form="rdkit.Mol")
def to_molsysmt_MolSys(
    item, atom_indices="all", structure_indices="all", skip_digestion=False
):
    """
    Converting from rdkit.Mol to molsysmt.MolSys.


    Parameters
    ----------
    item : molecular system
        RDKit molecule with a chemical graph and optional conformers.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Atom indices (0-based) to include.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Structure indices (0-based) to include or process.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    molsysmt.MolSys
        Chemical state and coordinates in source order. Native charge gaps
        remain unassigned independently of external charge properties.


    .. versionadded:: 1.0.0
    """

    return _assemble(item, atom_indices, structure_indices)


def _assemble(item, atom_indices, structure_indices, *, multiplicity_basis=None):
    """Build all native domains, optionally with source-aligned bond evidence."""
    from molsysmt._private.variables import is_all

    # Match the canonical native topology order across every source domain.
    if not is_all(atom_indices):
        atom_indices = sorted(atom_indices)

    from .._charge_import import mechanics_from_charges
    from ._read_native import read_native
    from .get_mechanical_attributes import _partial_charge_series
    from .to_molsysmt_Structures import to_molsysmt_Structures

    tmp_item = read_native(
        item,
        atom_indices=atom_indices,
        skip_digestion=True,
        multiplicity_basis=multiplicity_basis,
    )
    tmp_item.structures = to_molsysmt_Structures(
        item,
        atom_indices=atom_indices,
        structure_indices=structure_indices,
        skip_digestion=True,
    )

    charge_source, partial_charge = _partial_charge_series(item)
    if partial_charge is not None and not is_all(atom_indices):
        partial_charge = partial_charge[atom_indices]
    tmp_item.molecular_mechanics = mechanics_from_charges(
        partial_charge,
        tmp_item.topology.n_atoms,
        "rdkit_partial_charges",
        property_name=charge_source,
    )

    return tmp_item
