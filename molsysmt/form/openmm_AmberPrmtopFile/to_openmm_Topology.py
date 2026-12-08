from depdigest import dep_digest

from molsysmt._private.argdigest import arg_digest


@arg_digest(form="openmm.AmberPrmtopFile")
@dep_digest("openmm")
def to_openmm_Topology(
    item, atom_indices="all", structure_indices="all", skip_digestion=False
):
    """
    Converting from openmm.AmberPrmtopFile to openmm.Topology.


    Parameters
    ----------
    item : molecular system
        Argument item.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Atom indices (0-based) to retain. Explicit subsets follow source order.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Unused compatibility argument. The parameter reader has no structures.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    openmm.Topology
        Resulting object in openmm.Topology form.


    .. versionadded:: 1.0.0
    """

    from ..openmm_Topology.extract import extract

    return extract(
        item.topology, atom_indices=atom_indices, copy_if_all=False, skip_digestion=True
    )
