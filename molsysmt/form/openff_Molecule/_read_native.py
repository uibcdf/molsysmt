"""Converting an OpenFF molecule into normalized native chemical-state storage."""

from numbers import Real

import numpy as np
from depdigest import dep_digest

from molsysmt._private.smonitor import StructuralInconsistencyError
from molsysmt._private.variables import is_all

from ._atom_data import formal_charge_value
from ._hierarchy import assign_hierarchy


def _fractional_order_value(bond):
    value = bond.fractional_bond_order
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, Real) or not np.isfinite(value):
        raise StructuralInconsistencyError(
            reason="OpenFF fractional bond orders must be finite numbers"
        )
    return float(value)


@dep_digest("rdkit")
def _bond_stereo_metadata(item):
    """Return OpenFF E/Z labels with the reference atoms chosen by RDKit."""

    molecule = item.to_rdkit()
    metadata = {}
    for bond in molecule.GetBonds():
        stereo = str(bond.GetStereo())
        if stereo not in {"STEREOE", "STEREOZ"}:
            continue
        references = list(bond.GetStereoAtoms())
        if len(references) != 2:
            continue
        first, second = bond.GetBeginAtomIdx(), bond.GetEndAtomIdx()
        metadata[first, second] = (stereo[-1], references[0], references[1])
        metadata[second, first] = (stereo[-1], references[1], references[0])
    return metadata


def read_native(item, atom_indices="all", skip_digestion=False):
    """Build a MolSys inventory and chemical state before adding poses and mechanics."""
    import pandas as pd

    from molsysmt.native import MolSys

    native = MolSys(n_atoms=item.n_atoms, n_molecules=int(item.n_atoms > 0))

    tmp_item = native.topology
    atoms = list(item.atoms)
    tmp_item.atoms["atom_id"] = [str(atom.molecule_atom_index) for atom in atoms]
    tmp_item.atoms["atom_name"] = [
        atom.name if atom.name else f"{atom.symbol}{atom.molecule_atom_index}"
        for atom in atoms
    ]
    tmp_item.atoms["atom_type"] = [atom.symbol for atom in atoms]
    assign_hierarchy(tmp_item, atoms)

    atom_attributes = {
        "formal_charge": [formal_charge_value(atom) for atom in atoms],
        # OpenFF represents every hydrogen by a graph atom, including on export.
        "allows_implicit_hydrogens": [False] * item.n_atoms,
        "is_aromatic": [bool(atom.is_aromatic) for atom in atoms],
        "stereochemistry": [
            atom.stereochemistry if atom.stereochemistry is not None else pd.NA
            for atom in atoms
        ],
    }
    for attribute, values in atom_attributes.items():
        native.chemical_states._set_chemical_state_atom_attribute(attribute, values)

    bonds = list(item.bonds)
    if bonds:
        stereo_metadata = {}
        if any(bond.stereochemistry is not None for bond in bonds):
            stereo_metadata = _bond_stereo_metadata(item)
        stereo_rows = [
            stereo_metadata.get(
                (bond.atom1_index, bond.atom2_index),
                (pd.NA, pd.NA, pd.NA),
            )
            for bond in bonds
        ]
        native.chemical_states._append_chemical_state_bonds(
            [[bond.atom1_index, bond.atom2_index] for bond in bonds],
            bond_id=[str(index) for index in range(len(bonds))],
            bond_order=[
                pd.NA if bond.bond_order is None else bond.bond_order for bond in bonds
            ],
            fractional_bond_order=[_fractional_order_value(bond) for bond in bonds],
            bond_type=["covalent"] * len(bonds),
            is_aromatic=[bool(bond.is_aromatic) for bond in bonds],
            stereochemistry=[row[0] for row in stereo_rows],
            stereo_atom1_index=[row[1] for row in stereo_rows],
            stereo_atom2_index=[row[2] for row in stereo_rows],
            evidence=["explicit"] * len(bonds),
        )
    native.chemical_states._states[0].connectivity_completeness = "complete"

    native.rebuild_components()
    # The source declares one molecule, independent of group boundaries or
    # missing group labels. Preserve that ownership through later selections.
    if atoms:
        if tmp_item.n_groups:
            tmp_item.groups["molecule_index"] = pd.array(
                [0] * tmp_item.n_groups, dtype="Int64"
            )
        tmp_item.set_atom_molecules(
            np.zeros(item.n_atoms, dtype=np.int64), skip_digestion=True
        )
    tmp_item.rebuild_molecules(redefine_indices=False)
    tmp_item.rebuild_entities()

    if not is_all(atom_indices):
        native = native.extract(atom_indices=atom_indices, skip_digestion=True)

    return native
