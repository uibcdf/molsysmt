import numpy as np
from depdigest import dep_digest

from molsysmt._private.argdigest import arg_digest
from molsysmt._private.variables import is_all


@arg_digest(form="molsysmt.MolSys")
@dep_digest("pdbfixer")
@dep_digest("openmm")
def to_pdbfixer_PDBFixer(
    item,
    atom_indices="all",
    structure_indices="all",
    pdb_chain_id="chain_name",
    skip_digestion=False,
):
    """
    Converting from molsysmt.MolSys to pdbfixer.PDBFixer.


    Parameters
    ----------
    item : molecular system
        Native system with coordinates and optional periodic cells.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Atom positions to retain once each in source order.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Positions on the native structure axis. The first selected pose supplies
        coordinates and box. The reference chemical state supplies the bonds.
    pdb_chain_id : object, default='chain_name'
        Select chain_name or chain_id as the PDB chain label.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    pdbfixer.PDBFixer
        Pose with the first selected structure's native periodic cell, if
        present. For single-location atoms, verified serials and coordinates
        allow recovery of full-precision positions, atom IDs, known formal
        charges and representable bond annotations from the exported state.
        The PDB reader supplies alternate-location interpretation and can
        infer additional bonds. OpenMM requires periodic vectors in its
        reduced form.


    .. versionadded:: 1.0.0
    """

    from io import StringIO

    from pdbfixer.pdbfixer import PDBFixer

    from molsysmt._private.resident_inventory import record_inventory
    from molsysmt._private.smonitor import (
        NotCompatibleConversionError,
        StructuralInconsistencyError,
    )
    from molsysmt._recorda import record_conversion_result
    from molsysmt.basic._index_validation import validate_structure_indices
    from molsysmt.form.openmm_Topology._from_native import native_atom_order
    from molsysmt.form.pdbfixer_PDBFixer._from_openmm import apply_pose_box

    from .to_string_pdb_text import to_string_pdb_text

    # Use the same projected chemistry for the PDB records and bond recovery.
    if (
        item.structures is None
        or item.structures.coordinates is None
        or not item.structures.n_structures
        or structure_indices is None
        or (not is_all(structure_indices) and not len(structure_indices))
    ):
        raise NotCompatibleConversionError(
            "molsysmt.MolSys",
            "pdbfixer.PDBFixer",
            {"coordinates"},
            caller=to_pdbfixer_PDBFixer,
            message="PDBFixer requires a coordinate structure.",
        )
    rows = validate_structure_indices(
        item,
        structure_indices,
        to_pdbfixer_PDBFixer,
        count_getter=lambda _: item.structures.n_structures,
    )
    first = 0 if is_all(rows) else rows[0]
    atom_indices = native_atom_order(atom_indices)
    record_inventory("openmm", atom_indices, item.topology.n_atoms)
    if not is_all(atom_indices) or item.structures.n_structures > 1:
        item = item.extract(
            atom_indices=atom_indices,
            structure_indices=[first],
            copy_if_all=True,
            skip_digestion=True,
        )
    text = to_string_pdb_text(item, pdb_chain_id=pdb_chain_id, skip_digestion=True)
    with StringIO(text) as handle:
        fixer = PDBFixer(pdbfile=handle)

    atoms = list(fixer.topology.atoms())
    if len(atoms) != item.topology.n_atoms:
        raise StructuralInconsistencyError(
            reason="PDBFixer changed the selected atom count.", caller=__name__
        )
    box = item.structures.get_box(structure_indices=[0])
    apply_pose_box(fixer, box, "molsysmt.MolSys", [first])
    verified = item.structures.alternate_location is None
    n_charges = _restore_pose(item, fixer, atoms) if verified else 0
    existing = {
        tuple(sorted((bond.atom1.index, bond.atom2.index))): bond
        for bond in fixer.topology.bonds()
    }
    stored = set()
    n_annotated = 0
    if item.chemical_states is not None:
        from openmm import app

        from molsysmt.form._engine_bonds import engine_bond

        bonds = item.chemical_states._get_chemical_state_bonds()
        for bond in bonds.itertuples(index=False):
            i, j = sorted((int(bond.atom1_index), int(bond.atom2_index)))
            if (i, j) in stored:
                continue
            stored.add((i, j))
            kind, order = None, None
            if verified and str(getattr(bond, "bond_type", None)) != "dative":
                kind, order = engine_bond(bond, app, target="openmm.Topology")
            annotated = kind is not None or order is not None
            if (i, j) not in existing:
                fixer.topology.addBond(atoms[i], atoms[j], type=kind, order=order)
            elif annotated:
                parsed = existing[i, j]
                parsed.type, parsed.order = kind, order
            n_annotated += int(annotated)
    record_conversion_result(
        "pdbfixer_pose",
        source_structure_index=first,
        positions="native_positions" if verified else "pdb_alternate_location",
        chemical_state_index=(
            None
            if item.chemical_states is None
            else item.chemical_states._resolve_index()
        ),
        n_restored_formal_charges=n_charges,
        n_annotated_bonds=n_annotated,
        n_atoms=len(atoms),
        n_restored_bonds=len(stored - existing.keys()),
        n_parser_only_bonds=len(existing.keys() - stored),
    )
    return fixer


def _restore_pose(item, fixer, atoms):
    import pandas as pd
    from openmm import unit

    from molsysmt import pyunitwizard as puw
    from molsysmt._private.smonitor import StructuralInconsistencyError

    # The writer numbers the selected atoms from one. The parser can rename
    # atoms, so use serials and the expected PDB rounding error as witnesses.
    xyz = puw.get_value(
        item.structures.get_coordinates(structure_indices=[0]), to_unit="nm"
    )[0]
    parsed = np.asarray(fixer.positions.value_in_unit(unit.nanometer))
    if (
        any(atom.id != str(i) for i, atom in enumerate(atoms, start=1))
        or parsed.shape != xyz.shape
        or not np.allclose(parsed, xyz, rtol=0, atol=5.00001e-5)
    ):
        raise StructuralInconsistencyError(
            reason="PDBFixer positions do not match the selected source atom axis.",
            caller=__name__,
        )
    for atom, label in zip(atoms, item.topology.atoms.atom_id, strict=True):
        if not pd.isna(label):
            atom.id = str(label)
    fixer.positions = unit.Quantity(
        np.array(xyz, copy=True, dtype=float), unit.nanometer
    )
    n_charges = 0
    if item.chemical_states is not None:
        charges = item.chemical_states._get_chemical_state_atom_attribute(
            "formal_charge"
        )
        if charges is not None:
            for atom, charge in zip(atoms, charges, strict=True):
                if pd.notna(charge):
                    atom.formalCharge = int(charge)
                    n_charges += 1
    return n_charges
