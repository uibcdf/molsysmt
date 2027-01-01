import pandas as pd

from molsysmt._private.name_resolution import classify_group_name

_CHARMM_ION_ELEMENTS = {"POT": "K", "CLA": "Cl"}


def _isolated_charmm_ions(topology, groups):
    """Map unambiguous CHARMM group positions to their sole source atom."""
    ions = {}
    for group in groups:
        symbol = _CHARMM_ION_ELEMENTS.get(group.name)
        if symbol is None:
            continue
        atoms = iter(group.atoms())
        atom = next(atoms, None)
        if (
            atom is not None
            and atom.element is not None
            and atom.element.symbol == symbol
            and next(atoms, None) is None
        ):
            ions[group.index] = atom.index
    if ions:
        for left, right in topology.bonds():
            ions.pop(left.residue.index, None)
            ions.pop(right.residue.index, None)
            if not ions:
                break
    return ions


def _group_type(group, ions):
    return "ion" if group.index in ions else classify_group_name(group.name)


def read_native(
    item,
    atom_indices="all",
    get_missing_bonds=True,
    skip_digestion=False,
    *,
    retained_for_report=None,
    assign_hierarchy=None,
):
    """
    Reading OpenMM inventory and declared or template-inferred chemistry.


    Parameters
    ----------
    item : molecular system
        Argument item.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Atom indices (0-based) to include.
    get_missing_bonds : object, default=True
        Argument get_missing_bonds.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.
    retained_for_report : array-like or str, optional
        Final source positions when a caller must attach assignments before
        selecting the inventory. Defaults to the positions selected here.
    assign_hierarchy : callable, optional
        Assign molecule and entity membership on the full topology when a
        reader retains more information than the OpenMM topology alone.

    Returns
    -------
    molsysmt.MolSys
        Native inventory and independent chemical-state domain, without coordinates.


    .. versionadded:: 1.0.0
    """

    from molsysmt._private.variables import is_all
    from molsysmt.native import MolSys

    n_atoms = item.getNumAtoms()
    n_groups = item.getNumResidues()
    n_chains = item.getNumChains()
    n_bonds = item.getNumBonds()

    native = MolSys(n_atoms=n_atoms, n_groups=n_groups, n_chains=n_chains)

    tmp_item = native.topology

    # Atoms and Groups
    atom_id = []
    atom_name = []
    atom_type = []
    group_index_of_atoms = []
    chain_index_of_atoms = []

    group_id = []
    group_name = []
    group_type = []
    chain_index_of_groups = []

    for atom in item.atoms():
        atom_id.append(str(atom.id))
        atom_name.append(atom.name)
        atom_type.append(atom.element.symbol if atom.element else None)
        group_index_of_atoms.append(atom.residue.index)
        chain_index_of_atoms.append(atom.residue.chain.index)

    formal_charge = [
        pd.NA if getattr(atom, "formalCharge", None) is None else int(atom.formalCharge)
        for atom in item.atoms()
    ]

    ions = _isolated_charmm_ions(item, item.residues())
    for residue in item.residues():
        group_id.append(str(residue.id))
        group_name.append(residue.name)
        group_type.append(_group_type(residue, ions))
        chain_index_of_groups.append(residue.chain.index)

    tmp_item.atoms["atom_id"] = atom_id
    tmp_item.atoms["atom_name"] = atom_name
    tmp_item.atoms["atom_type"] = atom_type
    tmp_item.atoms["group_index"] = group_index_of_atoms
    tmp_item.atoms["chain_index"] = chain_index_of_atoms
    native.chemical_states._set_chemical_state_atom_attribute(
        "formal_charge", formal_charge
    )

    tmp_item.groups["group_id"] = group_id
    tmp_item.groups["group_name"] = group_name
    tmp_item.groups["group_type"] = group_type

    # Chains
    chain_id = []
    chain_name = []
    for chain in item.chains():
        chain_id.append(str(chain.id))
        chain_name.append(str(chain.id))

    tmp_item.chains["chain_id"] = chain_id
    tmp_item.chains["chain_name"] = chain_name

    # Bonds
    inferred_count = 0
    if n_bonds > 0:
        bonds = list(item.bonds())
        from molsysmt.form._engine_bonds import native_bond_fields

        native.chemical_states._append_chemical_state_bonds(
            [[bond.atom1.index, bond.atom2.index] for bond in bonds],
            **native_bond_fields(bonds),
        )
        native.chemical_states._states[0].connectivity_completeness = "complete"
    elif get_missing_bonds:
        from molsysmt._private.amino_acid_templates import inference_selection
        from molsysmt.build import get_missing_bonds as _get_missing_bonds

        # Query the already constructed domains: querying the foreign source
        # would pipe back into this reader. OpenMM Topology has no coordinates.
        bonded_atoms = _get_missing_bonds(
            native,
            selection=inference_selection(native.topology),
            with_distances=False,
            skip_digestion=True,
        )
        if bonded_atoms is not None and len(bonded_atoms) > 0:
            inferred_count = len(bonded_atoms)
            native.chemical_states._append_chemical_state_bonds(
                bonded_atoms, evidence=["inferred"] * len(bonded_atoms)
            )
            native.chemical_states._states[0].connectivity_completeness = "partial"
    else:
        native.chemical_states._states[0].connectivity_completeness = "complete"

    # Rebuild remaining hierarchy
    native.rebuild_components()
    if assign_hierarchy is None:
        native.rebuild_molecules()
        tmp_item.rebuild_entities()
    else:
        assign_hierarchy(tmp_item)
    tmp_item.rebuild_chains(
        redefine_indices=False,
        redefine_ids=False,
        redefine_names=False,
        redefine_types=True,
    )

    if not is_all(atom_indices):
        native = native.extract(atom_indices=atom_indices, skip_digestion=True)

    from molsysmt._recorda import captures_outputs, record_conversion_result

    if captures_outputs():
        from ._selection import count_insertion_codes

        retained = atom_indices if retained_for_report is None else retained_for_report
        bonds = native.chemical_states._resolve_chemical_state().bonds
        retained_count = len(bonds)
        if retained_for_report is not None and not is_all(retained_for_report):
            # PSF and GROMACS readers slice after attaching the assignments.
            retained_count = int(
                (
                    bonds["atom1_index"].isin(retained_for_report)
                    & bonds["atom2_index"].isin(retained_for_report)
                ).sum()
            )
        record_conversion_result(
            "openmm_connectivity",
            scope="complete_topology_before_atom_selection",
            inference_enabled=bool(get_missing_bonds),
            inference_attempted=bool(get_missing_bonds and not n_bonds),
            n_declared_bonds=n_bonds,
            n_inferred_bonds=inferred_count,
            n_retained_bonds=retained_count,
        )
        facts = {}
        count = count_insertion_codes(item, retained)
        if count:
            facts["n_groups_with_omitted_insertion_codes"] = count
        if ions:
            from collections import Counter

            selected = None if retained is None or is_all(retained) else set(retained)
            counts = Counter(
                group_name[group]
                for group, atom in ions.items()
                if selected is None or atom in selected
            )
            if counts:
                facts["isolated_charmm_ions"] = dict(counts)
        if facts:
            record_conversion_result("openmm_native_inventory", **facts)

    return native
