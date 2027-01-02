import numpy as np
import pandas as pd

from molsysmt._private.name_resolution import (
    classify_group_name as get_group_type_from_group_name,
)


def read_native(
    item, atom_indices="all", skip_digestion=False, *, provider_graph=False
):
    """
    Converting from mdtraj.Topology to molsysmt.Topology.


    Parameters
    ----------
    item : molecular system
        Argument item.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Atom indices (0-based) to include.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    molsysmt.Topology
        Resulting object in molsysmt.Topology form.


    .. versionadded:: 1.0.0
    """

    from molsysmt._private.variables import is_all
    from molsysmt.basic.get import _coerce_ids_to_string
    from molsysmt.native import MolSys

    if hasattr(item, "topology"):
        item = item.topology

    n_atoms = item.n_atoms
    n_groups = item.n_residues
    n_chains = item.n_chains

    native = MolSys(n_atoms=n_atoms, n_groups=n_groups, n_chains=n_chains)

    tmp_item = native.topology

    # Atoms and Groups
    atom_id = []
    atom_name = []
    atom_type = []
    group_id = []
    group_name = []
    group_type = []
    group_index_of_atoms = []

    for atom in item.atoms:
        atom_id.append(atom.serial)
        atom_name.append(atom.name)
        atom_type.append(atom.element.symbol if atom.element else None)
        group_index_of_atoms.append(atom.residue.index)

    formal_charge = [
        pd.NA
        if getattr(atom, "formal_charge", None) is None
        else int(atom.formal_charge)
        for atom in item.atoms
    ]

    for residue in item.residues:
        group_id.append(residue.resSeq)
        group_name.append(residue.name)
        group_type.append(get_group_type_from_group_name(residue.name))

    tmp_item.atoms["atom_id"] = _coerce_ids_to_string(atom_id)
    tmp_item.atoms["atom_name"] = atom_name
    tmp_item.atoms["atom_type"] = atom_type
    tmp_item.atoms["group_index"] = group_index_of_atoms
    native.chemical_states._set_chemical_state_atom_attribute(
        "formal_charge", formal_charge
    )

    tmp_item.groups["group_id"] = _coerce_ids_to_string(group_id)
    tmp_item.groups["group_name"] = group_name
    tmp_item.groups["group_type"] = group_type

    # Bonds
    bonds = list(item.bonds)
    if bonds:
        from molsysmt.form._engine_bonds import native_bond_fields

        fields = native_bond_fields(bonds)
        if provider_graph:
            # GRO stores no bond declarations. The reader may infer its graph
            # or receive a topology from the caller.
            fields["evidence"] = ["unknown"] * len(bonds)
        native.chemical_states._append_chemical_state_bonds(
            [[bond.atom1.index, bond.atom2.index] for bond in bonds],
            **fields,
        )
    native.chemical_states._states[0].connectivity_completeness = (
        "partial" if provider_graph else "complete"
    )

    # Chains
    chain_id = []
    chain_name = []
    group_index_of_chains = [[] for _ in range(n_chains)]
    for residue in item.residues:
        group_index_of_chains[residue.chain.index].append(residue.index)

    for chain in item.chains:
        chain_id.append(getattr(chain, "chain_id", None))
        chain_name.append(str(chain.index))

    tmp_item.chains["chain_id"] = _coerce_ids_to_string(chain_id)
    tmp_item.chains["chain_name"] = chain_name
    # chain_index lives on atoms only
    chain_index_of_groups = np.zeros(n_groups, dtype=int)
    for ii in range(n_chains):
        for jj in group_index_of_chains[ii]:
            chain_index_of_groups[jj] = ii
    atom_group_arr = np.array(group_index_of_atoms, dtype=int)
    tmp_item.atoms["chain_index"] = chain_index_of_groups[atom_group_arr]

    # Rebuild metadata
    native.rebuild_components()
    native.rebuild_molecules()
    tmp_item.rebuild_entities()
    tmp_item.rebuild_chains(
        redefine_indices=False,
        redefine_ids=False,
        redefine_names=False,
        redefine_types=True,
    )

    if not is_all(atom_indices):
        native = native.extract(atom_indices=atom_indices, skip_digestion=True)

    return native
