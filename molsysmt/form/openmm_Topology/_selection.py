"""Select unique atoms in source order for openmm inventories."""

from molsysmt._private.resident_inventory import retained_atoms as _retained_atoms


def retained_atoms(item, indices, caller):
    return _retained_atoms(item, indices, caller, provider="openmm")


def count_insertion_codes(topology, atom_indices):
    """Count residues with a nonblank insertion code touched by the selection."""
    from molsysmt._private.variables import is_all

    if atom_indices is None or is_all(atom_indices):
        residues = topology.residues()
    else:
        retained = set(atom_indices)
        residues = {atom.residue for atom in topology.atoms() if atom.index in retained}
    return sum(bool((residue.insertionCode or "").strip()) for residue in residues)


def retained_coordinates(topology, coordinates, retained, caller, *, allow_empty=False):
    """Match either full input coordinates or an already gathered companion."""
    from molsysmt._private.smonitor import ArgumentError
    from molsysmt._private.variables import is_all

    if coordinates is None:
        return None
    if not allow_empty and not len(coordinates):
        raise ArgumentError(
            "coordinates", caller=caller, message="Supply a coordinate structure."
        )
    if coordinates.shape[1] == topology.getNumAtoms():
        return coordinates if is_all(retained) else coordinates[:, retained, :]
    if not is_all(retained) and coordinates.shape[1] == len(retained):
        return coordinates
    raise ArgumentError(
        "coordinates",
        caller=caller,
        message="Supply one position per source atom or per retained atom in source order.",
    )
