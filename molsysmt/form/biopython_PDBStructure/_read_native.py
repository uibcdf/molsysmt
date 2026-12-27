import numpy as np

from molsysmt._private.name_resolution import (
    classify_group_name as get_group_type_from_group_name,
)


def read_native(item, atom_indices="all", skip_digestion=False):
    """Read the first Bio.PDB model as the stable inventory."""
    from molsysmt._private.variables import is_all
    from molsysmt.native import MolSys

    from ._models import first_model

    model = first_model(item)

    atoms = list(model.get_atoms())
    residues = list(model.get_residues())
    chains = list(model.get_chains())

    n_atoms = len(atoms)
    n_groups = len(residues)
    n_chains = len(chains)

    native = MolSys(n_atoms=n_atoms, n_groups=n_groups, n_chains=n_chains)
    tmp_item = native.topology

    atom_id = []
    atom_name = []
    atom_type = []
    # Bio.PDB may expose a selected residue through a DisorderedResidue
    # wrapper. Its atoms point to the child, not the wrapper.
    group_index_of_atoms = [i for i, residue in enumerate(residues) for _ in residue]
    chain_to_index = {ch: i for i, ch in enumerate(chains)}

    for atom in atoms:
        atom_id.append(None if atom.serial_number is None else str(atom.serial_number))
        atom_name.append(atom.name)
        atom_type.append(atom.element)

    tmp_item.atoms["atom_id"] = atom_id
    tmp_item.atoms["atom_name"] = atom_name
    tmp_item.atoms["atom_type"] = atom_type
    tmp_item.atoms["group_index"] = group_index_of_atoms

    group_id = []
    group_name = []
    group_type = []
    chain_index_of_groups = []

    for res in residues:
        group_id.append(f"{res.id[1]}{res.id[2].strip()}")
        group_name.append(res.resname)
        group_type.append(get_group_type_from_group_name(res.resname))
        chain_index_of_groups.append(chain_to_index[res.parent])

    tmp_item.groups["group_id"] = group_id
    tmp_item.groups["group_name"] = group_name
    tmp_item.groups["group_type"] = group_type
    # chain_index lives on atoms only
    _ci_grp = np.array(chain_index_of_groups, dtype=int)
    _gi_atom = np.array(group_index_of_atoms, dtype=int)
    tmp_item.atoms["chain_index"] = _ci_grp[_gi_atom]

    chain_id = []
    chain_name = []
    for ch in chains:
        chain_id.append(str(ch.id))
        chain_name.append(str(ch.id))

    tmp_item.chains["chain_id"] = chain_id
    tmp_item.chains["chain_name"] = chain_name

    # Rebuild hierarchy
    native.rebuild_components()
    native.rebuild_molecules()
    tmp_item.rebuild_entities()

    if not is_all(atom_indices):
        native = native.extract(atom_indices=atom_indices, skip_digestion=True)

    return native
