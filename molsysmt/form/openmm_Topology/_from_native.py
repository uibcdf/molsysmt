import numpy as np
import pandas as pd
from depdigest import dep_digest

from molsysmt._private.variables import is_all


def native_atom_order(atom_indices):
    """Return the source order used by native Topology extraction."""
    if is_all(atom_indices):
        return atom_indices
    return np.sort(np.asarray(atom_indices, dtype=np.int64))


def _openmm_element(atom_type, app):
    """Resolve direct symbols and unambiguous dotted Tripos atom types."""

    if atom_type is None or pd.isna(atom_type):
        return None
    value = str(atom_type).strip()
    candidates = [value]
    if "." in value:
        candidates.append(value.split(".", maxsplit=1)[0])
    for candidate in candidates:
        try:
            return app.Element.getBySymbol(candidate)
        except KeyError:
            continue
    return None


@dep_digest("openmm")
def export_native(
    item,
    box=None,
    atom_indices="all",
    skip_digestion=False,
    *,
    chemical_states=None,
    chemical_state_index=None,
    box_basis="preserve",
):
    """
    Converting from molsysmt.Topology to openmm.Topology.


    Parameters
    ----------
    item : molecular system
        Argument item.
    box : object, default=None
        Argument box.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Atom indices (0-based) to include.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.
    box_basis : {'preserve', 'reduce'}, default='preserve'
        Control the representation of the box passed to OpenMM. 'reduce'
        applies integer shears to an already aligned triclinic box.

    Returns
    -------
    openmm.Topology
        Resulting object in openmm.Topology form.

    Raises
    ------
    ArgumentError
        If a selected atom lacks a valid declared group. OpenMM requires
        group membership for every atom in its topology.


    .. versionadded:: 1.0.0
    """
    from molsysmt._private.argdigest.argument.box_basis import digest_box_basis

    box_basis = digest_box_basis(box_basis, caller=__name__)
    if box is not None and box_basis == "reduce":
        from molsysmt.pbc import reduce_triclinic_box

        box = reduce_triclinic_box(box)

    atom_indices = native_atom_order(atom_indices)
    if chemical_states is not None and not is_all(atom_indices):
        chemical_states = chemical_states._extract_atoms(atom_indices)
    import openmm.app as app

    from molsysmt._private.smonitor import ArgumentError

    if not is_all(atom_indices):
        from molsysmt.form.molsysmt_Topology.extract import extract

        item = extract(item, atom_indices=atom_indices, skip_digestion=True)
    groups = item.atoms["group_index"]
    if groups.isna().any() or ((groups < 0) | (groups >= item.n_groups)).any():
        raise ArgumentError(
            "molecular_system",
            caller="molsysmt.form.openmm_Topology.export_native",
            message="OpenMM export requires every selected atom to belong to a declared group.",
        )
    tmp_item = app.Topology()
    list_new_atoms = []
    list_new_residues = []
    list_new_chains = []
    for chain in item.chains.itertuples(index=True):
        tmp_chain = tmp_item.addChain(id=str(chain.chain_id))
        list_new_chains.append(tmp_chain)
    if len(list_new_chains) == 0:
        tmp_chain = tmp_item.addChain(id=" ")
        list_new_chains.append(tmp_chain)
    group_chain_mapping = (
        item.atoms.groupby("group_index")["chain_index"].agg("first").to_dict()
    )
    for group in item.groups.itertuples(index=True):
        chain_idx = group_chain_mapping.get(group.Index, 0)
        if chain_idx is None or pd.isna(chain_idx):
            chain_idx = 0
        tmp_residue = tmp_item.addResidue(
            group.group_name, list_new_chains[int(chain_idx)], id=str(group.group_id)
        )
        list_new_residues.append(tmp_residue)
    formal_charges = (
        None
        if chemical_states is None
        else chemical_states._get_chemical_state_atom_attribute(
            "formal_charge", state_index=chemical_state_index
        )
    )
    for atom in item.atoms.itertuples(index=True):
        tmp_element = _openmm_element(atom.atom_type, app)
        formal_charge = None
        if formal_charges is not None and (
            not pd.isna(formal_charges.iloc[atom.Index])
        ):
            formal_charge = int(formal_charges.iloc[atom.Index])
        tmp_atom = tmp_item.addAtom(
            atom.atom_name,
            tmp_element,
            list_new_residues[int(atom.group_index)],
            id=str(atom.atom_id),
            formalCharge=formal_charge,
        )
        list_new_atoms.append(tmp_atom)
    from molsysmt.native._chemical_state import Bonds_DataFrame

    bonds = (
        Bonds_DataFrame()
        if chemical_states is None
        else chemical_states._resolve_chemical_state(chemical_state_index).bonds
    )
    type_by_order = {1: app.Single, 2: app.Double, 3: app.Triple}
    for bond in bonds.itertuples(index=True):
        order = None
        bond_type = None
        if hasattr(bond, "bond_order") and (not pd.isna(bond.bond_order)):
            order = int(bond.bond_order)
            bond_type = type_by_order.get(order)
        if (
            hasattr(bond, "is_aromatic")
            and (not pd.isna(bond.is_aromatic))
            and bond.is_aromatic
        ):
            bond_type = app.Aromatic
        tmp_item.addBond(
            list_new_atoms[int(bond.atom1_index)],
            list_new_atoms[int(bond.atom2_index)],
            type=bond_type,
            order=order,
        )
    del list_new_atoms, list_new_residues, list_new_chains
    if box is not None:
        from molsysmt.form.openmm_Topology.set import set_box_to_system

        set_box_to_system(tmp_item, value=box, skip_digestion=True)
    return tmp_item
