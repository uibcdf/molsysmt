"""Reading the VMD index subset without a runtime VMD dependency."""

from molsysmt._private.smonitor import ArgumentError
from molsysmt._recorda import record_execution, record_selection

from ._indices import atom_indices_for_export

_MAX_VMD_INDEX = 2**31 - 1


def _position(text):
    if not text.isascii() or not text.isdecimal():
        raise ValueError("VMD indices must be non-negative decimal integers.")
    index = int(text)
    if index > _MAX_VMD_INDEX:
        raise ValueError("A VMD index must fit in a signed 32-bit integer.")
    return index


def select(molecular_system, selection="all", structure_indices="all"):
    from molsysmt.basic import get

    fields = selection.split()
    if fields == ["none"]:
        atom_indices = []
    elif fields == ["all"]:
        atom_indices = list(range(get(molecular_system, n_atoms=True)))
    elif len(fields) > 1 and fields[0] == "index":
        tokens = iter(fields[1:])
        token = next(tokens, None)
        spans = []
        while token is not None:
            first = last = _position(token)
            token = next(tokens, None)
            if token == "to":
                last = _position(next(tokens, ""))
                token = next(tokens, None)
            spans.append((first, last))

        size = get(molecular_system, n_atoms=True)
        atom_indices = []
        next_unused = 0
        for first, last in sorted(spans):
            start, stop = max(first, next_unused), min(last + 1, size)
            if start < stop:
                atom_indices.extend(range(start, stop))
                next_unused = stop
    else:
        raise ValueError(
            "VMD input supports only 'all', 'none' and 'index' lists or ranges."
        )

    record_execution(
        "vmd_selection", engine="MolSysMT", dialect="VMD", method="atom_indices"
    )
    record_selection("vmd_selection_axes", atom_indices=atom_indices)
    return atom_indices


def indices_to_selection(molecular_system, indices, element="atom"):
    atoms = atom_indices_for_export(molecular_system, indices, element, "VMD")
    if len(atoms) == 0:
        return "none"
    if max(atoms) > _MAX_VMD_INDEX:
        raise ArgumentError(
            argument="selection",
            caller="molsysmt.select",
            message="A VMD index must fit in a signed 32-bit integer.",
        )
    return "index " + " ".join(map(str, atoms))
