import numpy as np

from molsysmt._private.argdigest import arg_digest


@arg_digest(form="rdkit.Mol")
def to_molsysmt_Structures(
    item, atom_indices="all", structure_indices="all", skip_digestion=False
):
    """
    Converting from rdkit.Mol to molsysmt.Structures.


    Parameters
    ----------
    item : molecular system
        Argument item.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Atom indices (0-based) to include.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Conformer positions to retain in request order. None omits coordinates.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    molsysmt.Structures
        Resulting object in molsysmt.Structures form.


    .. versionadded:: 1.0.0
    """

    from molsysmt import pyunitwizard as puw
    from molsysmt._private.variables import is_all
    from molsysmt.native import Structures

    tmp_item = Structures()
    if structure_indices is None:
        return tmp_item

    conformers = list(item.GetConformers())
    n_conformers = len(conformers)

    if n_conformers > 0:
        if is_all(structure_indices):
            structure_indices = range(n_conformers)

        coords = []
        structure_id = []
        for conformer_index in structure_indices:
            conf = conformers[conformer_index]
            coords.append(conf.GetPositions())
            structure_id.append(conf.GetId())

        # RDKit uses Angstroms
        output = np.asarray(coords, dtype=float).reshape(
            len(coords), item.GetNumAtoms(), 3
        )
        output = puw.quantity(output, "angstroms")
        output = puw.standardize(output)

        if not is_all(atom_indices):
            output = output[:, atom_indices, :]

        tmp_item.append(
            structure_id=np.asarray(structure_id, dtype=np.int64),
            coordinates=output,
            skip_digestion=True,
        )

    return tmp_item
