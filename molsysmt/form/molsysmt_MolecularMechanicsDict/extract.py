from copy import deepcopy

from molsysmt._private.argdigest import arg_digest
from molsysmt._private.mechanics_parameters import (
    ATOM_UNITS,
    atom_count,
    checked_positions,
    take_vector,
)
from molsysmt._private.smonitor import NotWithThisFormError
from molsysmt._private.variables import is_all


@arg_digest(form="molsysmt.MolecularMechanicsDict")
def extract(
    item,
    atom_indices="all",
    structure_indices="all",
    copy_if_all=True,
    skip_digestion=False,
):
    """
    Extracting a subset of elements or structures from form molsysmt.MolecularMechanicsDict.


    Parameters
    ----------
    item : molecular system
        Argument item.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Atom indices (0-based) to include.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Structure indices (0-based) to include or process.
    copy_if_all : object, default=True
        Argument copy_if_all.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    molsysmt.MolecularMechanicsDict
        Resulting object in molsysmt.MolecularMechanicsDict form.


    .. versionadded:: 1.0.0
    """

    form = "molsysmt.MolecularMechanicsDict"

    if not is_all(structure_indices):
        raise NotWithThisFormError(
            caller="molsysmt.extract",
            form=form,
            requested_attribute="structure_indices",
            message=f"Form {form!r} does not contain structures to extract.",
        )

    from molsysmt.native.molecular_mechanics_dict import (
        MolecularMechanicsDict,
        _encode_mechanics,
    )

    if isinstance(item, MolecularMechanicsDict):
        from .to_molsysmt_MolecularMechanics import to_molsysmt_MolecularMechanics

        selected = to_molsysmt_MolecularMechanics(
            item, atom_indices=atom_indices, skip_digestion=True
        )
        if is_all(atom_indices) and not copy_if_all:
            return item
        return _encode_mechanics(selected)

    size = atom_count(item)
    if is_all(atom_indices):
        return deepcopy(item) if copy_if_all else item

    if size is None:
        raise NotWithThisFormError(
            caller="molsysmt.extract",
            form=form,
            requested_attribute="atom_indices",
            message=f"Form {form!r} has no per-atom parameters to extract.",
        )

    positions = checked_positions(atom_indices, size)
    return deepcopy(
        {
            key: take_vector(value, positions)
            if key in ATOM_UNITS and value is not None
            else value
            for key, value in item.items()
        }
    )
