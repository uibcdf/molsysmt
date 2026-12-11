from molsysmt._private.argdigest import arg_digest


@arg_digest(form="openmm.PDBFile")
def to_molsysmt_Structures(
    item, atom_indices="all", structure_indices="all", skip_digestion=False
):
    """
    Converting from openmm.PDBFile to molsysmt.Structures.


    Parameters
    ----------
    item : openmm.app.PDBFile
        Loaded coordinate models and an optional shared periodic cell.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Atom positions in the requested order, including repetitions.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Model positions in the requested order, including repetitions. An
        empty list preserves the selected atom dimension.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    molsysmt.Structures
        Selected coordinates and the shared box repeated for each model.

    Examples
    --------
    >>> import molsysmt as msm
    >>> from openmm.app import PDBFile
    >>> source = PDBFile(str(msm.systems["Trp-Cage"]["1l2y.pdb"]))
    >>> result = msm.convert(source, to_form="molsysmt.Structures",
    ...                      selection=[2, 0, 2], structure_indices=[])
    >>> result.coordinates.shape
    (0, 3, 3)

    .. versionadded:: 1.0.0
    """

    from molsysmt.native.structures import Structures

    from .get_structural_attributes import (
        get_box_from_system,
        get_coordinates_from_atom,
        get_structure_id_from_system,
        get_time_from_system,
    )

    coordinates = get_coordinates_from_atom(
        item,
        indices=atom_indices,
        structure_indices=structure_indices,
        skip_digestion=True,
    )
    box = get_box_from_system(
        item, structure_indices=structure_indices, skip_digestion=True
    )
    structure_id = get_structure_id_from_system(
        item, structure_indices=structure_indices, skip_digestion=True
    )
    time = get_time_from_system(
        item, structure_indices=structure_indices, skip_digestion=True
    )

    return Structures(
        coordinates=coordinates,
        structure_id=structure_id,
        time=time,
        box=box,
        skip_digestion=True,
    )
