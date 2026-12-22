"""Project source hierarchy selections onto an external atom-index axis."""

from itertools import chain

from molsysmt._private.smonitor import ArgumentError
from molsysmt._recorda import record_selection


def atom_indices_for_export(molecular_system, indices, element, syntax):
    if element == "atom":
        return indices
    if element not in ("group", "chain"):
        raise ArgumentError(
            argument="element",
            value=element,
            caller="molsysmt.select",
            message=f"{syntax} output supports atom, group and chain selections.",
        )
    if len(indices) == 0:
        return []

    from molsysmt.basic import get

    memberships = get(
        molecular_system, element=element, selection=indices, atom_index=True
    )
    missing = [
        index
        for index, members in zip(indices, memberships, strict=True)
        if len(members) == 0
    ]
    if missing:
        raise ArgumentError(
            argument="selection",
            value=indices,
            caller="molsysmt.select",
            message=f"{syntax} atom selection cannot represent {element} indices without atoms: {missing}.",
        )
    atoms = sorted(set(chain.from_iterable(memberships)))
    record_selection("selection_translation_atom_projection", atom_indices=atoms)
    return atoms
