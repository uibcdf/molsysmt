from depdigest import dep_digest

from molsysmt._private.argdigest import arg_digest


@arg_digest(form="string:pdb_text")
@dep_digest("openmm")
def to_openmm_Modeller(
    item, atom_indices="all", structure_indices="all", skip_digestion=False
):
    """
    Converting from string:pdb_text to openmm.Modeller.


    Parameters
    ----------
    item : molecular system
        Source PDB text. OpenMM reads a common topology for all models.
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
    from molsysmt.form.file_pdb._openmm_models import read_openmm
    from molsysmt.form.openmm_PDBFile.to_openmm_Modeller import (
        to_openmm_Modeller as as_modeller,
    )

    reader, atoms, rows = read_openmm(
        item,
        atom_indices,
        structure_indices,
        to_openmm_Modeller,
        single=True,
        text=True,
    )
    return as_modeller(
        reader,
        atom_indices=atoms,
        structure_indices=rows,
        skip_digestion=True,
    )
