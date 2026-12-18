from depdigest import dep_digest

from molsysmt._private.argdigest import arg_digest


@arg_digest(form="file:psf")
@dep_digest("openmm")
def to_openmm_Topology(item, atom_indices="all", skip_digestion=False):
    """
    Converting from file:psf to openmm.Topology.


    Parameters
    ----------
    item : molecular system
        Argument item.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Atom indices (0-based) to include.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    openmm.Topology
        Selected inventory without PSF partial charges, force-field labels or masses.


    .. versionadded:: 1.0.0
    """

    from molsysmt.form.openmm_CharmmPsfFile.to_openmm_Topology import (
        to_openmm_Topology as project,
    )

    from .to_openmm_CharmmPsfFile import to_openmm_CharmmPsfFile

    return project(
        to_openmm_CharmmPsfFile(item, skip_digestion=True),
        atom_indices=atom_indices,
        skip_digestion=True,
    )
