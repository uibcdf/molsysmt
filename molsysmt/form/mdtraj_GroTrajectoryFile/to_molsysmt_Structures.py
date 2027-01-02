from molsysmt._private.argdigest import arg_digest


@arg_digest(form="mdtraj.GroTrajectoryFile")
def to_molsysmt_Structures(
    item, atom_indices="all", structure_indices="all", skip_digestion=False
):
    """
    Converting from mdtraj.GroTrajectoryFile to molsysmt.Structures.


    Parameters
    ----------
    item : molecular system
        Argument item.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Atom indices (0-based) to include.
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

    from molsysmt import pyunitwizard as puw
    from molsysmt._private.variables import is_all
    from molsysmt._recorda import captures_outputs, record_conversion_result
    from molsysmt.native import Structures

    from .get_structural_attributes import _read_complete_source

    xyz, time, box = _read_complete_source(
        item, None if is_all(atom_indices) else atom_indices, structure_indices
    )
    if captures_outputs():
        record_conversion_result(
            "mdtraj_gro",
            source="independent_reader",
            time="complete_title_series" if time is not None else "unavailable",
            velocities="unavailable_from_reader",
            structure_id="unavailable_from_reader",
            n_structures=xyz.shape[0],
            n_atoms=xyz.shape[1],
        )
    return Structures(
        coordinates=puw.quantity(xyz, "nm"),
        time=None if time is None else puw.quantity(time, "ps"),
        box=None if box is None else puw.quantity(box, "nm"),
    )
