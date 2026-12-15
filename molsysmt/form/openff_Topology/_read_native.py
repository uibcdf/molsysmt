from molsysmt._private.variables import is_all


def read_native(item, atom_indices="all", skip_digestion=False):
    """Build native inventory and chemistry without combining molecular conformers."""
    from molsysmt.form.openff_Molecule._read_native import read_native as read_molecule
    from molsysmt.native import MolSys

    molecules = [
        read_molecule(molecule, skip_digestion=True) for molecule in item.molecules
    ]
    if not molecules:
        return MolSys(n_atoms=0)
    if len(molecules) == 1:
        tmp_item = molecules[0]
    else:
        from molsysmt.basic.merge import merge

        tmp_item = merge(molecules, skip_digestion=True)

    if not is_all(atom_indices):
        from molsysmt.form.molsysmt_MolSys.extract import extract

        tmp_item = extract(tmp_item, atom_indices=atom_indices, skip_digestion=True)

    return tmp_item
