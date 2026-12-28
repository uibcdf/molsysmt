import numpy as np

from molsysmt import pyunitwizard as puw
from molsysmt._private.argdigest import arg_digest
from molsysmt._private.smonitor import ArgumentError, NotImplementedMethodError
from molsysmt._private.variables import is_all

form = "openmm.Context"

###### Set

## to atom


@arg_digest(form=form)
def set_coordinates_to_atom(
    item, indices="all", value=None, skip_digestion=False, *, structure_indices="all"
):
    """
    Setting coordinates to atom on form openmm.Context.


    Parameters
    ----------
    item : openmm.Context
        Live simulation context whose current positions will be changed.
    indices : str or list of int, default='all'
        Distinct particle positions to update in the requested order.
        Other particles retain their current positions.
    value : quantity or none, default=None
        Length coordinates of shape (1, n_selected_atoms, 3), converted to
        OpenMM nm before assignment.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.
    structure_indices : str or list of int, default='all'
        Keyword-only selector for the current pose, either 'all' or [0].

    .. versionadded:: 0.8.3
    """
    if (
        not is_all(structure_indices)
        and (structure_indices is None or list(structure_indices) != [0])
    ) or (value is not None and len(value) != 1):
        raise NotImplementedMethodError(
            method="assigning multiple or absent structures to an openmm.Context",
            caller="molsysmt.form.openmm_Context.set_coordinates_to_atom",
        )
    from molsysmt.basic._index_validation import validate_element_indices

    n_particles = item.getSystem().getNumParticles()
    indices = validate_element_indices(
        item,
        indices,
        "atom",
        "indices",
        set_coordinates_to_atom,
        count_getter=lambda _: n_particles,
    )
    if indices is None or (not is_all(indices) and len(set(indices)) != len(indices)):
        raise ArgumentError(
            "indices",
            caller=set_coordinates_to_atom,
            message="Supply distinct particle indices for assignment.",
        )
    count = n_particles if is_all(indices) else len(indices)
    if value is None or np.shape(puw.get_value(value)) != (1, count, 3):
        raise ArgumentError(
            "value",
            caller=set_coordinates_to_atom,
            message=f"Supply coordinates of shape (1, {count}, 3) in selection order.",
        )
    if count == 0:
        return
    value = puw.convert(value[0], to_unit="nanometers", to_form="openmm.unit")

    if is_all(indices):
        item.setPositions(value)
    else:
        positions = item.getState(getPositions=True).getPositions(asNumpy=True)
        positions[indices, :] = value
        item.setPositions(positions)


###
### System
###


@arg_digest(form=form)
def set_coordinates_to_system(
    item, value=None, skip_digestion=False, *, structure_indices="all"
):
    """
    Setting coordinates to system on form openmm.Context.


    Parameters
    ----------
    item : openmm.Context
        Live simulation context whose current positions will be changed.
    value : quantity or none, default=None
        Length coordinates of shape (1, n_atoms, 3), converted to OpenMM nm.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.
    structure_indices : str or list of int, default='all'
        Keyword-only selector for the current pose, either 'all' or [0].

    .. versionadded:: 0.8.3
    """
    return set_coordinates_to_atom(
        item,
        indices="all",
        value=value,
        structure_indices=structure_indices,
        skip_digestion=True,
    )
