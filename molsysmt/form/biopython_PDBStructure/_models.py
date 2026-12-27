"""Resolve Bio.PDB models on the atom inventory of the first model."""

import numpy as np

from molsysmt._private.smonitor import StructuralInconsistencyError
from molsysmt._private.variables import is_all
from molsysmt._recorda import record_conversion_result

_CALLER = "molsysmt.form.biopython_PDBStructure"


def first_model(item):
    model = next(item.get_models(), None)
    if model is None:
        raise StructuralInconsistencyError(
            reason="Bio.PDB structure contains no models.", caller=_CALLER
        )
    return model


def _identity(atom):
    residue = atom.get_parent()
    return (
        residue.get_parent().id,
        residue.id,
        residue.resname,
        atom.name,
        atom.element,
    )


def _observation(values):
    return None if np.isnan(values).all() else values


def read_models(item, atom_indices, structure_indices):
    """Align selected models by identity, separately from serial numbers."""
    from molsysmt import pyunitwizard as puw
    from molsysmt.basic._index_validation import (
        validate_element_indices,
        validate_structure_indices,
    )
    from molsysmt.native import Structures

    first = first_model(item)
    models = list(item.get_models())
    keys = [_identity(atom) for atom in first.get_atoms()]
    inventory = set(keys)
    if len(inventory) != len(keys):
        raise StructuralInconsistencyError(
            reason="Bio.PDB reference atoms have ambiguous identities.", caller=_CALLER
        )
    rows = validate_structure_indices(
        item, structure_indices, _CALLER, count_getter=lambda _: len(models)
    )
    if rows is None or is_all(rows):
        rows = range(len(models))
    cols = validate_element_indices(
        item,
        atom_indices,
        "atom",
        "atom_indices",
        _CALLER,
        count_getter=lambda _: len(keys),
    )
    selected = keys if is_all(cols) else [keys[i] for i in cols]
    shape = (len(rows), len(selected))
    xyz = np.empty((*shape, 3), dtype=float)
    occupancies = np.empty(shape, dtype=float)
    factors = np.empty(shape, dtype=float)
    labels = []
    reordered = 0
    for i, index in enumerate(rows):
        model = models[index]
        ordered = list(model.get_atoms())
        atoms = {_identity(atom): atom for atom in ordered}
        if len(ordered) != len(keys) or atoms.keys() != inventory:
            raise StructuralInconsistencyError(
                reason=f"Bio.PDB model {model.id!r} has a different atom inventory.",
                caller=_CALLER,
            )
        reordered += list(atoms) != keys
        labels.append(str(model.serial_num))
        for j, key in enumerate(selected):
            atom = atoms[key]
            xyz[i, j] = atom.coord
            occupancies[i, j] = atom.get_occupancy()
            factors[i, j] = atom.get_bfactor()

    factors = _observation(factors)
    record_conversion_result(
        "biopython_models",
        n_source_models=len(models),
        n_selected_models=len(rows),
        n_reordered_models=reordered,
        n_selected_atoms=len(selected),
        correspondence="chain_residue_atom_element",
        alternate_locations="biopython_selected_child",
    )
    return Structures(
        structure_id=np.asarray(labels, dtype=object),
        coordinates=puw.quantity(xyz, "angstrom"),
        occupancy=_observation(occupancies),
        b_factor=None if factors is None else puw.quantity(factors, "angstrom**2"),
    )
