from depdigest import dep_digest

from molsysmt._private.argdigest import arg_digest
from molsysmt._private.smonitor import NotImplementedMethodError
from molsysmt._private.variables import is_all


@arg_digest(form="file:inpcrd")
@dep_digest("openmm")
def to_openmm_AmberInpcrdFile(
    item, atom_indices="all", structure_indices="all", skip_digestion=False
):
    """Opening a complete AMBER coordinate record in OpenMM.

    Parameters
    ----------
    item : str or pathlib.Path
        Path to an AMBER coordinate file.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Complete atom inventory in source order.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        The single source structure, represented by 'all' or [0].
    skip_digestion : bool, default=False
        Skip argument digestion for validated inputs.

    Returns
    -------
    openmm.AmberInpcrdFile
        Coordinates, optional velocities and periodic box from the file.

    Raises
    ------
    NotImplementedMethodError
        If the requested atom or structure selection cannot be represented by
        the complete coordinate record. Use molsysmt.Structures for selections.

    Examples
    --------
    >>> import molsysmt as msm
    >>> source = msm.systems['pentalanine']['pentalanine.inpcrd']
    >>> reader = msm.convert(source, to_form='openmm.AmberInpcrdFile')
    >>> len(reader.getPositions())
    5207

    .. versionadded:: 1.0.0
    """

    from openmm.app import AmberInpcrdFile

    from molsysmt._private.query_readers import read_input

    if not is_all(structure_indices) and (
        len(structure_indices) != 1 or structure_indices[0] != 0
    ):
        raise NotImplementedMethodError(
            method="file:inpcrd to openmm.AmberInpcrdFile",
            message="The AMBER coordinate reader requires the single source structure.",
        )
    reader = read_input(str(item), AmberInpcrdFile)
    if not is_all(atom_indices) and (
        len(atom_indices) != len(reader.getPositions())
        or any(index != position for position, index in enumerate(atom_indices))
    ):
        raise NotImplementedMethodError(
            method="file:inpcrd to openmm.AmberInpcrdFile",
            message="The AMBER coordinate reader requires the complete atom inventory in source order.",
        )
    return reader
