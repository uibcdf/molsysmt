from molsysmt._private.argdigest import arg_digest


@arg_digest(form="parmed.Structure")
def to_molsysmt_Structures(
    item, atom_indices="all", structure_indices="all", skip_digestion=False
):
    """
    Converting from parmed.Structure to molsysmt.Structures.


    Parameters
    ----------
    item : molecular system
        ParmEd structure with optional coordinate structures and per-structure
        or shared crystallographic cells.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Atom indices (0-based) to include.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Structure indices (0-based) to include or process.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    molsysmt.Structures
        Selected structures with coordinates and cell vectors in nanometers.
        A box-only source retains its selected structure axis and has no
        coordinates. Absent coordinates are never synthesized. Use the
        conversion report to check omitted ParmEd assignments.


    .. versionadded:: 1.0.0
    """

    from ._projection import record_projection

    result = _read_structures(item, atom_indices, structure_indices)
    record_projection(item, atom_indices, "molsysmt.Structures")
    return result


def _read_structures(item, atom_indices, structure_indices):
    """Read coordinates and cells for either a full import or a structures projection."""
    from molsysmt.native.structures import Structures

    from . import (
        get_b_factor_from_atom,
        get_box_from_system,
        get_coordinates_from_atom,
        get_structure_id_from_system,
        get_time_from_system,
    )

    tmp_item = Structures()

    coordinates = get_coordinates_from_atom(
        item,
        indices=atom_indices,
        structure_indices=structure_indices,
        skip_digestion=True,
    )
    structure_id = get_structure_id_from_system(
        item, structure_indices=structure_indices, skip_digestion=True
    )
    time = get_time_from_system(
        item, structure_indices=structure_indices, skip_digestion=True
    )
    box = get_box_from_system(
        item, structure_indices=structure_indices, skip_digestion=True
    )
    b_factor = get_b_factor_from_atom(
        item,
        indices=atom_indices,
        structure_indices=structure_indices,
        skip_digestion=True,
    )

    tmp_item.append(
        structure_id=structure_id,
        time=time,
        coordinates=coordinates,
        box=box,
        b_factor=b_factor,
        skip_digestion=True,
    )

    return tmp_item
