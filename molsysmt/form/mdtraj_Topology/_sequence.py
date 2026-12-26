"""Select the group inventory of an MDTraj topology without copying the graph."""

from molsysmt._private.variables import is_all


def selected_groups(item, atom_indices):
    from molsysmt._private.name_resolution import classify_group_name

    from . import get_group_index_from_atom

    if is_all(atom_indices):
        positions = range(item.n_residues)
        names = [residue.name for residue in item.residues]
    else:
        positions = sorted(
            set(
                get_group_index_from_atom(
                    item, indices=atom_indices, skip_digestion=True
                )
            )
        )
        names = [item.residue(index).name for index in positions]
    return names, [classify_group_name(name) for name in names], positions
