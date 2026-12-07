"""Reading the complete particle inventory of a parameterized AMBER file."""

from depdigest import dep_digest

from molsysmt._private.argdigest import arg_digest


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

    .. versionadded:: 0.6.5
    """

    from openmm.app import AmberPrmtopFile

    from ..openmm_AmberPrmtopFile._particle_selection import require_complete_inventory

    reader = AmberPrmtopFile(item)
    require_complete_inventory(
        reader.topology, atom_indices, method="file:prmtop to openmm.AmberPrmtopFile"
    )
    return reader
