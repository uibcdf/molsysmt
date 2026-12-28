import numpy as np

from molsysmt._private.argdigest import arg_digest


@arg_digest(form="molsysmt.GROFileHandler")
def to_molsysmt_MolSys(
    item,
    atom_indices="all",
    structure_indices="all",
    get_missing_bonds=True,
    skip_digestion=False,
    *,
    from_naming_scheme=None,
):
    """
    Converting from molsysmt.GROFileHandler to molsysmt.MolSys.


    Parameters
    ----------
    item : molecular system
        Parsed native GRO handler.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Source atom positions retained after inventory reconstruction.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Positions in the single-entry structure axis. Zero may repeat.
    get_missing_bonds : bool, default=True
        Infer candidate bonds on the complete first entry. Group-based
        molecule membership is reconstructed independently of this option.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.
    from_naming_scheme : str or none, optional
        Explicit source group-name convention, applied before classification
        and candidate connectivity inference. Defaults to None (undeclared).
        No convention is inferred from the GRO file extension.

    Returns
    -------
    molsysmt.MolSys
        Selected system with inferred molecule membership. The reader
        separates lipid groups named POPC, DOPC, DSPC or DMPC.

    Notes
    -----
    Reads the first GRO entry. Coordinate and velocity fields share the
    precision inferred from the coordinate columns. Unreported velocity
    vectors remain missing. An available title time is in ps, and the
    title step supplies the structure ID.

    .. versionadded:: 1.0.0
    """

    from molsysmt import pyunitwizard as puw
    from molsysmt.build import get_missing_bonds as _get_missing_bonds
    from molsysmt.native import MolSys

    entry = item.entry
    tmp_item = MolSys(
        n_atoms=item.entry.n_atoms, n_groups=item.entry.n_groups, n_chains=1
    )

    tmp_item.topology.reset_groups(n_groups=item.entry.n_groups)
    tmp_item.topology.reset_chains(n_chains=1)

    tmp_item.topology.atoms.atom_id = item.entry.atom_ids
    tmp_item.topology.atoms.atom_name = item.entry.atom_names
    tmp_item.topology.atoms.group_index = item.entry.atom_group_index
    tmp_item.topology.atoms.chain_index = np.zeros(
        shape=[item.entry.n_atoms], dtype=int
    )

    tmp_item.topology.rebuild_atoms(redefine_ids=False, redefine_types=True)

    tmp_item.topology.groups.group_id = item.entry.group_ids
    tmp_item.topology.groups.group_name = item.entry.group_names

    if from_naming_scheme is not None:
        tmp_item.topology.set_group_naming_schemes(from_naming_scheme)

    tmp_item.topology.rebuild_groups(redefine_ids=False, redefine_types=True)

    tmp_item.topology.chains.iloc[0, 0] = "0"
    tmp_item.topology.chains.iloc[0, 1] = "A"

    tmp_item.structures.append(
        coordinates=entry.coordinates,
        box=entry.box,
        velocities=entry.velocities,
        time=entry.time,
    )
    if entry.step is not None:
        tmp_item.structures.structure_id = np.array([entry.step], dtype=np.int64)

    n_inferred = 0
    if get_missing_bonds:
        from molsysmt._private.amino_acid_templates import inference_selection

        bonds = _get_missing_bonds(
            tmp_item, selection=inference_selection(tmp_item.topology)
        )
        n_inferred = len(bonds)
        if n_inferred:
            tmp_item.chemical_states._append_chemical_state_bonds(
                bonds, types="covalent", evidence="inferred", sort=False
            )
            tmp_item.chemical_states._resolve_chemical_state().connectivity_completeness = "partial"

        tmp_item.rebuild_components()

    tmp_item.topology.rebuild_molecules()
    tmp_item.topology.rebuild_chains(
        redefine_indices=False,
        redefine_ids=False,
        redefine_types=True,
        redefine_names=False,
    )
    tmp_item.topology.rebuild_entities()

    from molsysmt._recorda import captures_outputs, record_conversion_result

    if captures_outputs():
        from molsysmt.native._topology_infer import single_group_lipid_mask

        n_velocities = (
            0
            if entry.velocities is None
            else int(
                np.count_nonzero(
                    np.isfinite(puw.get_value(entry.velocities, to_unit="nm/ps")).all(
                        axis=1
                    )
                )
            )
        )
        n_lipids = int(single_group_lipid_mask(tmp_item.topology).sum())
        policy = {}
        if n_lipids and get_missing_bonds:
            from molsysmt.element.bond import (
                bond_length_tolerance,
                max_expected_bond_length,
            )

            nitrogen = max_expected_bond_length["lipid"]["N"]
            policy["lipid_nitrogen_pair_limits_nm"] = {
                f"N-{other}": float(
                    puw.get_value(nitrogen[other] + bond_length_tolerance, to_unit="nm")
                )
                for other in ("C", "H")
            }
        record_conversion_result(
            "gro_read",
            scope="native_first_entry_before_output_selection",
            n_atoms=entry.n_atoms,
            coordinate_field_width=entry.coordinate_field_width,
            velocity_atom_count=n_velocities,
            time_source="title" if entry.time is not None else "absent",
            step_source="title" if entry.step is not None else "absent",
            inference_enabled=get_missing_bonds,
            inferred_bond_count=n_inferred,
            molecule_membership="inferred_from_group_and_chain_inventory",
            n_molecules=tmp_item.topology.n_molecules,
            n_single_group_lipids=n_lipids,
            **policy,
        )

    tmp_item = tmp_item.extract(
        atom_indices=atom_indices,
        structure_indices=structure_indices,
        copy_if_all=False,
        skip_digestion=True,
    )

    return tmp_item
