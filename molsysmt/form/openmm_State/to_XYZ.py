from molsysmt._private.argdigest import arg_digest

from .get_structural_attributes import (
    get_coordinates_from_atom,
)


@arg_digest(form="openmm.State")
def to_XYZ(item, atom_indices="all", structure_indices="all", skip_digestion=False):
    """
    Extracting captured positions from an OpenMM State.

    Parameters
    ----------
    item : molecular system
        OpenMM State with the fields requested at capture time.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Keep selected particles in the requested order, including repeats.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Select structure zero, repeat it or supply an empty sequence.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    quantity
        Coordinates with shape (n_structures, n_atoms, 3) in standard length units.

    Raises
    ------
    NotCompatibleConversionError
        If the State was captured without positions.

    Notes
    -----
    The conversion report identifies captured fields omitted by the coordinate
    array. Recorda retains the simulation step and records the projection.

    .. admonition:: User guide

        See :ref:`Tutorial_Form_openmm_State`.

    .. versionadded:: 1.0.0
    """

    from molsysmt._private.smonitor import NotCompatibleConversionError

    from ._snapshot import record_snapshot, selected_axes

    atoms, models = selected_axes(item, atom_indices, structure_indices, to_XYZ)
    coordinates = get_coordinates_from_atom(
        item, indices=atoms, structure_indices=models, skip_digestion=True
    )
    if coordinates is None:
        raise NotCompatibleConversionError(
            "openmm.State", "XYZ", {"coordinates"}, caller=to_XYZ
        )
    record_snapshot(
        item,
        coordinates=True,
        velocities=False,
        cell=False,
        projection=("XYZ", atoms, models),
    )
    return coordinates
