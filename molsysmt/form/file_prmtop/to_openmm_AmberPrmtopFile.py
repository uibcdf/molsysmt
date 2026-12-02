from depdigest import dep_digest

from molsysmt._private.argdigest import arg_digest
from molsysmt._private.smonitor import NotImplementedMethodError
from molsysmt._private.variables import is_all


@arg_digest(form="file:prmtop")
@dep_digest("openmm")
def to_openmm_AmberPrmtopFile(item, atom_indices="all", skip_digestion=False):
    """
    Converting from file:prmtop to openmm.AmberPrmtopFile.


    Parameters
    ----------
    item : molecular system
        Path to an AMBER parameter/topology file.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Complete particle inventory in source order. The default reads all particles.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    openmm.AmberPrmtopFile
        OpenMM reader retaining the original particle order and force-field parameters.

    Raises
    ------
    NotImplementedMethodError
        If a subset or reordering would require a new parameterized topology.

    .. versionadded:: 0.18.0
    """

    from openmm.app import AmberPrmtopFile

    reader = AmberPrmtopFile(item)
    if not is_all(atom_indices) and (
        len(atom_indices) != reader.topology.getNumAtoms()
        or any(index != position for position, index in enumerate(atom_indices))
    ):
        raise NotImplementedMethodError(
            method="file:prmtop to openmm.AmberPrmtopFile",
            message="The AMBER parameter reader requires the complete atom inventory in source order.",
        )
    return reader
