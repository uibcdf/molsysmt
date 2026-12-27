"""Update independent atom labels and existing RDKit conformer positions."""

import numpy as np

from molsysmt import pyunitwizard as puw
from molsysmt._private.argdigest import arg_digest
from molsysmt._private.smonitor import ArgumentError
from molsysmt.form._resident_edits import atom_labels, destinations

form = "rdkit.Mol"
__all__ = [
    "set_atom_id_to_atom",
    "set_atom_name_to_atom",
    "set_coordinates_to_atom",
    "set_coordinates_to_system",
]


@arg_digest(form=form)
def set_atom_id_to_atom(item, indices="all", value=None, skip_digestion=False):
    """Setting MolSysMT atom ID labels independently of RDKit atom maps.

    Parameters
    ----------
    item : rdkit.Mol
        Molecule receiving the private _MolSysMTAtomID property.
    indices : int, list, tuple or numpy.ndarray, default='all'
        Distinct atom positions in assignment order.
    value : int, str or list, default=None
        One label or one per selected atom. IDs are stored as text.
    skip_digestion : bool, default=False
        Skip validation for previously checked arguments.

    .. versionadded:: 1.0.0
    """
    for i, label in atom_labels(indices, item.GetNumAtoms(), value, "atom_id"):
        item.GetAtomWithIdx(int(i)).SetProp("_MolSysMTAtomID", label)


@arg_digest(form=form)
def set_atom_name_to_atom(item, indices="all", value=None, skip_digestion=False):
    """Setting MolSysMT atom names while preserving provider annotations.

    Parameters
    ----------
    item : rdkit.Mol
        Molecule receiving the private _MolSysMTAtomName property.
    indices : int, list, tuple or numpy.ndarray, default='all'
        Distinct atom positions in assignment order.
    value : str or list of str, default=None
        One name or one per selected atom.
    skip_digestion : bool, default=False
        Skip validation for previously checked arguments.

    .. versionadded:: 1.0.0
    """
    for i, label in atom_labels(indices, item.GetNumAtoms(), value, "atom_name"):
        item.GetAtomWithIdx(int(i)).SetProp("_MolSysMTAtomName", label)


@arg_digest(form=form)
def set_coordinates_to_atom(
    item, indices="all", structure_indices="all", value=None, skip_digestion=False
):
    """Setting atom positions on existing RDKit conformers.

    Parameters
    ----------
    item : rdkit.Mol
        Molecule with one or more resident conformers.
    indices : int, list, tuple or numpy.ndarray, default='all'
        Distinct atoms in assignment order.
    structure_indices : int, list, tuple or numpy.ndarray, default='all'
        Distinct conformer positions. Conformer IDs can repeat.
    value : quantity, default=None
        Finite coordinates broadcastable to (n_structures, n_atoms, 3).
        RDKit stores the converted values in angstroms.
    skip_digestion : bool, default=False
        Skip validation for previously checked arguments.

    .. versionadded:: 1.0.0
    """
    if not item.GetNumConformers():
        raise ArgumentError(
            "coordinates",
            caller="molsysmt.set",
            message="Provide an existing RDKit conformer.",
        )
    rows = destinations(structure_indices, item.GetNumConformers(), "structure_indices")
    atoms = destinations(indices, item.GetNumAtoms(), "indices")
    if len(rows) == 0 or len(atoms) == 0:
        return
    shape = (len(rows), len(atoms), 3)
    try:
        xyz = np.asarray(puw.get_value(value, to_unit="angstroms"), dtype=float)
        if not np.isfinite(xyz).all():
            raise ValueError
        values = np.broadcast_to(xyz, shape)
    except (ValueError, TypeError, OverflowError) as error:
        raise ArgumentError(
            "coordinates",
            caller="molsysmt.set",
            message=f"Supply finite Cartesian lengths broadcastable to {shape}.",
        ) from error
    records = item.GetConformers()
    columns = list(atoms)
    for index, row in zip(rows, values, strict=True):
        record = records[int(index)]
        positions = record.GetPositions()
        positions[columns] = row
        record.SetPositions(positions)


@arg_digest(form=form)
def set_coordinates_to_system(
    item, structure_indices="all", value=None, skip_digestion=False
):
    """Setting all atom positions on selected RDKit conformers.

    Parameters
    ----------
    item : rdkit.Mol
        Molecule whose existing conformers will be updated.
    structure_indices : int, list, tuple or numpy.ndarray, default='all'
        Distinct conformer positions in assignment order.
    value : quantity, default=None
        Finite Cartesian coordinates convertible to angstroms.
    skip_digestion : bool, default=False
        Skip validation for previously checked arguments.

    .. versionadded:: 1.0.0
    """
    set_coordinates_to_atom(
        item, structure_indices=structure_indices, value=value, skip_digestion=True
    )
