from molsysmt._private.argdigest import arg_digest
from molsysmt._private.variables import is_all


@arg_digest(form="molsysmt.MolSysBuilder")
def to_molsysmt_MolSysBuilder(
    item, skip_digestion=False, *, atom_indices="all", structure_indices="all"
):
    """Copying a builder or selecting a subset of its declared domains.

    Parameters
    ----------
    item : molsysmt.MolSysBuilder
        Editable system whose current assignments must be preserved.
    skip_digestion : bool, default=False
        Skip validation only for previously validated arguments.
    atom_indices : list of int or 'all', default='all'
        Atom positions retained in the editable copy.
    structure_indices : list of int or 'all', default='all'
        Structures to retain in the copy, in the requested order.

    Returns
    -------
    molsysmt.MolSysBuilder
        Independent editable copy. Pending reconstruction stays pending.

    .. versionadded:: 1.0.0
    """
    if is_all(atom_indices) and is_all(structure_indices):
        return item.copy()

    subset = item._query_view().extract(
        atom_indices=atom_indices,
        structure_indices=structure_indices,
        skip_digestion=True,
    )
    output = type(item)(subset, skip_digestion=True)
    output._dirty_chemical_states = item._dirty_chemical_states.copy()
    return output
