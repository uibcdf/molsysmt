from molsysmt._private.argdigest import arg_digest


@arg_digest(form="XYZ")
def to_molsysmt_Structures(
    item, atom_indices="all", structure_indices="all", skip_digestion=False
):
    """
    Converting from XYZ to molsysmt.Structures.


    Parameters
    ----------
    item : molecular system
        Argument item.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Atom positions in ascending source order, including repetitions.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Structure indices (0-based) to include or process.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    molsysmt.Structures
        Resulting object in molsysmt.Structures form.


    .. versionadded:: 1.0.0
    """

    import numpy as np

    from molsysmt._private.variables import is_all
    from molsysmt.native.structures import Structures

    from . import get_coordinates_from_atom

    tmp_item = Structures()
    if not is_all(atom_indices):
        atom_indices = np.sort(np.asarray(atom_indices, dtype=int))
    coordinates = get_coordinates_from_atom(
        item,
        indices=atom_indices,
        structure_indices=structure_indices,
        skip_digestion=True,
    )
    if is_all(atom_indices) and is_all(structure_indices):
        coordinates = coordinates.copy()
    tmp_item.append(coordinates=coordinates, skip_digestion=True)
    from molsysmt._recorda import record_conversion_result

    record_conversion_result(
        "coordinate_projection",
        atom_order="source",
        structure_order="requested",
        n_atoms=int(coordinates.shape[1]),
        n_structures=int(coordinates.shape[0]),
    )

    return tmp_item
