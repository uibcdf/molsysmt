"""Select unique atoms in source order for mdtraj inventories."""

from molsysmt._private.resident_inventory import retained_atoms as _retained_atoms


def retained_atoms(item, indices, caller):
    return _retained_atoms(item, indices, caller, provider="mdtraj")
