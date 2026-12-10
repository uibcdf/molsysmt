from molsysmt._private.argdigest import arg_digest


@arg_digest(form="openmm.Modeller")
def to_pdbfixer_PDBFixer(
    item, atom_indices="all", structure_indices="all", skip_digestion=False
):
    """
    Converting from openmm.Modeller to pdbfixer.PDBFixer.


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
    pdbfixer.PDBFixer
        Resulting object in pdbfixer.PDBFixer form.


    .. versionadded:: 1.0.0
    """

    from ..openmm_Topology.to_pdbfixer_PDBFixer import (
        to_pdbfixer_PDBFixer as from_topology,
    )
    from .extract import extract
    from .get_structural_attributes import get_coordinates_from_atom

    selected = extract(
        item,
        atom_indices=atom_indices,
        structure_indices=structure_indices,
        copy_if_all=False,
        skip_digestion=True,
    )
    return from_topology(
        selected.topology,
        coordinates=get_coordinates_from_atom(selected, skip_digestion=True),
        skip_digestion=True,
    )
