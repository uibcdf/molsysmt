from depdigest import dep_digest

from molsysmt._private.argdigest import arg_digest


@arg_digest(form="file:mol2")
@dep_digest("parmed")
def to_molsysmt_MolSys(
    item, atom_indices="all", structure_indices="all", skip_digestion=False
):
    """
    Converting from file:mol2 to molsysmt.MolSys.


    Parameters
    ----------
    item : molecular system
        Single Tripos MOL2 record with explicit, unique atom identifiers.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Retain unique atoms in source topology order.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Select the single pose by position. Repeated zeros repeat the pose.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    molsysmt.MolSys
        Selected inventory with its declared Tripos types, explicit bonds,
        coordinates, available partial charges and optional unit cell.


    .. versionadded:: 1.0.0
    """

    import numpy as np
    import pandas as pd

    from molsysmt import pyunitwizard as puw
    from molsysmt._private.variables import is_all
    from molsysmt.form.parmed_Structure._read_native import _read_inventory
    from molsysmt.native import MolecularMechanics, Structures

    from ._reader import _format_error, read_mol2

    structure, metadata = read_mol2(item)
    from molsysmt._private.resident_inventory import retained_atoms
    from molsysmt.basic._index_validation import validate_structure_indices

    atom_indices = retained_atoms(
        structure, atom_indices, to_molsysmt_MolSys, provider="parmed"
    )
    structure_indices = validate_structure_indices(
        structure, structure_indices, to_molsysmt_MolSys, count_getter=lambda _: 1
    )
    # The Tripos records below own the bond tokens and endpoint IDs.
    output = _read_inventory(structure)
    topology = output.topology
    topology.atoms["atom_type"] = [str(atom.type) for atom in structure.atoms]

    atom_id_to_index = {str(atom.number): atom.idx for atom in structure.atoms}
    bond_rows = []
    seen_pairs = set()
    for raw_bond in metadata["bonds"]:
        try:
            atom1 = atom_id_to_index[raw_bond["atom1_id"]]
            atom2 = atom_id_to_index[raw_bond["atom2_id"]]
        except KeyError as error:
            _format_error(
                item,
                f"bond {raw_bond['bond_id']!r} references unknown atom "
                f"{error.args[0]!r}.",
            )
        pair = tuple(sorted((atom1, atom2)))
        if pair in seen_pairs:
            _format_error(item, f"duplicate bond for atom pair {pair}.")
        seen_pairs.add(pair)

        token = raw_bond["token"]
        row = {
            "atom1_index": atom1,
            "atom2_index": atom2,
            "bond_id": str(raw_bond["bond_id"]),
            "bond_type": "covalent",
            "evidence": "explicit",
        }
        if token in {"1", "2", "3", "4"}:
            row["bond_order"] = int(token)
        elif token == "ar":
            row["fractional_bond_order"] = 1.5
            row["is_aromatic"] = True
        elif token == "am":
            row["fractional_bond_order"] = 1.25
            row["is_aromatic"] = False
        else:
            _format_error(
                item,
                f"unsupported bond token {token!r} at line "
                f"{raw_bond['line_number']}; MolSysMT will not invent its chemistry.",
            )
        bond_rows.append(row)

    if bond_rows:
        output.chemical_states._set_chemical_state_bonds(pd.DataFrame(bond_rows))
    output.chemical_states._states[0].connectivity_completeness = "complete"
    output.rebuild_components()
    output.rebuild_molecules()
    topology.rebuild_entities()
    if topology.n_molecules == 1:
        topology.molecules.loc[0, "molecule_id"] = metadata["molecule_name"]
        topology.molecules.loc[0, "molecule_name"] = metadata["molecule_name"]

    structures = Structures()
    coordinates = getattr(structure, "coordinates", None)
    if coordinates is not None:
        coordinates = puw.standardize(
            puw.quantity(
                np.asarray(coordinates, dtype=np.float64)[None, :, :],
                "angstrom",
            )
        )
        box = None
        if structure.box is not None:
            from molsysmt.pbc import get_box_from_lengths_and_angles

            box_values = np.asarray(structure.box, dtype=np.float64)
            box = get_box_from_lengths_and_angles(
                puw.quantity(box_values[None, :3], "angstrom"),
                puw.quantity(box_values[None, 3:], "degree"),
            )
        structures.append(
            structure_id=np.asarray([0], dtype=np.int64),
            coordinates=coordinates,
            box=box,
            skip_digestion=True,
        )
    partial_charge = None
    if metadata["charge_type"] != "NO_CHARGES":
        partial_charge = [float(atom.charge) for atom in structure.atoms]

    output.structures = structures
    output.molecular_mechanics = MolecularMechanics(partial_charge=partial_charge)
    if not is_all(atom_indices) or not is_all(structure_indices):
        from molsysmt.form.molsysmt_MolSys.extract import extract

        output = extract(
            output,
            atom_indices=atom_indices,
            structure_indices=structure_indices,
            skip_digestion=True,
        )
    return output
