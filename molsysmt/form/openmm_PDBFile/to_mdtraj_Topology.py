from depdigest import dep_digest

from molsysmt._private.argdigest import arg_digest


@arg_digest(form="openmm.PDBFile")
@dep_digest("mdtraj")
def to_mdtraj_Topology(
    item, atom_indices="all", syntax="MolSysMT", skip_digestion=False
):
    """
    Converting from openmm.PDBFile to mdtraj.Topology.


    Parameters
    ----------
    item : openmm.app.PDBFile
        Loaded PDB models with a shared atom inventory.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Atom positions to retain once each in source order.
    syntax : str, default='MolSysMT'
        Retained for compatibility. Public conversion evaluates the selection
        before supplying atom indices to this adapter.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    mdtraj.Topology
        MDTraj hierarchy with the bonds between retained atoms.

    Examples
    --------
    >>> import molsysmt as msm
    >>> from openmm.app import PDBFile
    >>> source = PDBFile(str(msm.systems["Trp-Cage"]["1l2y.pdb"]))
    >>> result = msm.convert(source, to_form="mdtraj.Topology", selection=[2, 0, 2])
    >>> result.n_atoms
    2

    .. versionadded:: 1.0.0
    """

    from molsysmt.form.openmm_Topology.to_mdtraj_Topology import (
        to_mdtraj_Topology as openmm_Topology_to_mdtraj_Topology,
    )

    return openmm_Topology_to_mdtraj_Topology(
        item.topology, atom_indices=atom_indices, skip_digestion=True
    )
