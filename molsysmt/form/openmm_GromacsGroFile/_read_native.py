from depdigest import dep_digest

from molsysmt._private.variables import is_all


@dep_digest("openmm")
def read_native(item, atom_indices="all", skip_digestion=False):
    """
    Converting from openmm.GromacsGroFile to molsysmt.Topology.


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

    from molsysmt._private.name_resolution import (
        classify_group_name as get_group_type_from_group_name,
    )
    from molsysmt.form.molsysmt_MolSys.extract import (
        extract as extract_molsysmt_Topology,
    )
    from molsysmt.native import MolSys

    from .get_topological_attributes import _build_group_info

    n_atoms = len(item.atomNames)
    group_index_of_atoms, group_ids, group_names = _build_group_info(item)
    n_groups = len(group_names)
    group_types = [get_group_type_from_group_name(name) for name in group_names]

    native = MolSys(n_atoms=n_atoms, n_groups=n_groups)
    tmp_item = native.topology

    tmp_item.atoms["atom_name"] = list(item.atomNames)
    tmp_item.atoms["group_index"] = group_index_of_atoms

    tmp_item.groups["group_id"] = group_ids
    tmp_item.groups["group_name"] = group_names
    tmp_item.groups["group_type"] = group_types

    native.rebuild_components()
    native.rebuild_molecules()
    tmp_item.rebuild_entities()

    if not is_all(atom_indices):
        native = extract_molsysmt_Topology(
            native, atom_indices=atom_indices, skip_digestion=True
        )

    return native
