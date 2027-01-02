"""Project hierarchy labels on the native inventory of a resident provider."""

from molsysmt._private.variables import is_all


def project_inventory_field(read_native, item, indices, attribute, element):
    """Derive provider labels once on the full inventory before gathering rows.

    The same hierarchy supplies grouped requests. Reconstructing IDs from a
    subset or grouping by display name can merge distinct source entities.
    """
    from . import molsysmt_MolSys

    if not is_all(indices) and len(indices) == 0:
        return []
    native = read_native(item, skip_digestion=True)
    if native.topology.n_atoms == 0:
        return []
    getter = getattr(molsysmt_MolSys, f"get_{attribute}_from_{element}")
    return getter(native, indices=indices, skip_digestion=True)


def distinct_parents(rows):
    """Count the union of compact parent memberships across selected rows."""
    parents = set()
    for row in rows:
        if isinstance(row, list):
            parents.update(row)
        elif row is not None:
            parents.add(row)
    return len(parents)
