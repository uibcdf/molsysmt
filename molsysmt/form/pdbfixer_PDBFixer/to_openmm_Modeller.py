from depdigest import dep_digest

from molsysmt._private.argdigest import arg_digest


@arg_digest(form="pdbfixer.PDBFixer")
@dep_digest("openmm")
def to_openmm_Modeller(
    item, atom_indices="all", skip_digestion=False, *, structure_indices="all"
):
    """
    Converting from pdbfixer.PDBFixer to openmm.Modeller.


    Parameters
    ----------
    item : molecular system
        PDBFixer object supplying an OpenMM topology and one set of positions.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Atoms to retain once each in source order.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    structure_indices : int or array_like or str, default='all'
        The sole represented structure, either 'all' or [0].

    Returns
    -------
    openmm.Modeller
        Independent topology and matching positions in nanometers, with shape
        (n_retained_atoms, 3).


    .. versionadded:: 1.0.0
    """

    from openmm.app import Modeller

    from ..openmm_Modeller.extract import extract

    return extract(
        Modeller(item.topology, item.positions),
        atom_indices=atom_indices,
        structure_indices=structure_indices,
        skip_digestion=True,
    )
