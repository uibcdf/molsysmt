from depdigest import dep_digest

from molsysmt._private.argdigest import arg_digest


@arg_digest(form="file:pdb")
@dep_digest("openmm")
def to_openmm_Modeller(
    item, atom_indices="all", structure_indices="all", skip_digestion=False
):
    """
    Converting from file:pdb to openmm.Modeller.


    Parameters
    ----------
    item : molecular system
        Source PDB path. OpenMM reads a common topology for all models.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Source positions to retain once each in topology order.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        The first selected model supplies the pose. The default uses model zero.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    openmm.Modeller
        Resulting object in openmm.Modeller form.


    Raises
    ------
    StructuralInconsistencyError
        If the PDB models differ in atom record identity or order.

    .. versionadded:: 1.0.0
    """
    from molsysmt.form.openmm_PDBFile.to_openmm_Modeller import (
        to_openmm_Modeller as as_modeller,
    )

    from ._openmm_models import read_openmm

    reader, atoms, rows = read_openmm(
        item, atom_indices, structure_indices, to_openmm_Modeller, single=True
    )
    return as_modeller(
        reader,
        atom_indices=atoms,
        structure_indices=rows,
        skip_digestion=True,
    )
