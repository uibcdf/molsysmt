import numpy as np
import pandas as pd

from molsysmt._private.name_resolution import (
    classify_group_name as get_group_type_from_group_name,
)


def read_native(item, atom_indices="all", skip_digestion=False):
    """
    Converting from parmed.Structure to molsysmt.Topology.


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

    native = _read_inventory(item)

    # Bonds
    if item.bonds:
        from ._chemical_state import bond_table_from_structure

        bond_table, omitted_relationship = bond_table_from_structure(item)
        native.chemical_states._set_chemical_state_bonds(bond_table)
        native.chemical_states._states[0].connectivity_completeness = (
            "partial" if omitted_relationship else "complete"
        )

    # Rebuild remaining hierarchy
    native.rebuild_components()
    from molsysmt.form.parmed_GromacsTopologyFile.is_form import is_form as is_gromacs

    if is_gromacs(item):
        from molsysmt.form._gromacs_inventory import assign_occurrences
        from molsysmt.form.parmed_GromacsTopologyFile._occurrences import (
            match_occurrences,
        )

        assign_occurrences(
            native.topology, match_occurrences(item), source="parmed_template_match"
        )
    else:
        native.rebuild_molecules()
        native.topology.rebuild_entities()

    if not is_all(atom_indices):
        native = native.extract(atom_indices=atom_indices, skip_digestion=True)

    return native


def _read_inventory(item):
    """Read atom and hierarchy labels and atom assignments before resolving bonds."""
    from parmed.periodic_table import Element

    from molsysmt.native import MolSys

    n_atoms = len(item.atoms)
    n_groups = len(item.residues)

    # A chain label can recur after a different chain. Establish the runs
    # before selection so that skipping the separating chain cannot merge them.
    chain_ids = []
    chain_index_of_groups = []
    for residue in item.residues:
        if not chain_ids or residue.chain != chain_ids[-1]:
            chain_ids.append(residue.chain)
        chain_index_of_groups.append(len(chain_ids) - 1)
    n_chains = len(chain_ids)

    native = MolSys(n_atoms=n_atoms, n_groups=n_groups, n_chains=n_chains)

    tmp_item = native.topology

    # Atoms
    atom_id = []
    atom_name = []
    atom_type = []
    group_index_of_atoms = []

    for atom in item.atoms:
        # ParmEd serials start at 1 usually, number attribute is the serial
        atom_id.append(str(atom.number))
        atom_name.append(atom.name)
        # ParmEd's ``type`` is a force-field label. Stable native atom_type is
        # the explicitly supplied element; unknown elements are not perceived.
        number = getattr(atom, "atomic_number", 0)
        atom_type.append(Element[number] if 0 < number < len(Element) else None)
        group_index_of_atoms.append(atom.residue.idx)

    tmp_item.atoms["atom_id"] = atom_id
    tmp_item.atoms["atom_name"] = atom_name
    tmp_item.atoms["atom_type"] = atom_type
    tmp_item.atoms["group_index"] = group_index_of_atoms

    # Groups
    group_id = []
    group_name = []
    group_type = []

    for residue in item.residues:
        group_id.append(str(residue.number))
        group_name.append(residue.name)
        group_type.append(get_group_type_from_group_name(residue.name))

    tmp_item.groups["group_id"] = group_id
    tmp_item.groups["group_name"] = group_name
    tmp_item.groups["group_type"] = group_type
    # chain_index lives on atoms only
    _ci_grp = np.array(chain_index_of_groups, dtype=int)
    _gi_atom = np.array(group_index_of_atoms, dtype=int)
    tmp_item.atoms["chain_index"] = _ci_grp[_gi_atom]

    # Empty external labels stay empty.
    labels = [str(cid) for cid in chain_ids]
    tmp_item.chains["chain_id"] = labels
    tmp_item.chains["chain_name"] = labels

    formal_charges = [getattr(atom, "formal_charge", None) for atom in item.atoms]
    if any(value is not None for value in formal_charges):
        native.chemical_states._set_chemical_state_atom_attribute(
            "formal_charge", pd.array(formal_charges, dtype="Int16")
        )

    aromaticities = [getattr(atom, "aromatic", None) for atom in item.atoms]
    if any(value is not None for value in aromaticities):
        native.chemical_states._set_chemical_state_atom_attribute(
            "is_aromatic", pd.array(aromaticities, dtype="boolean")
        )

    return native
