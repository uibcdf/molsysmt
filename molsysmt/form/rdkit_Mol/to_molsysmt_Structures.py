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

    from molsysmt._recorda import record_conversion_result
    from molsysmt.native import Structures

    from ._conformers import conformers, coordinates

    result = Structures()
    if structure_indices is not None and item.GetNumConformers():
        records = conformers(item, structure_indices)
        result.append(
            structure_id=np.asarray([conf.GetId() for conf in records], dtype=np.int64),
            coordinates=coordinates(records, item.GetNumAtoms(), atom_indices),
            skip_digestion=True,
        )
    record_conversion_result(
        "rdkit_conformers",
        axis="position",
        source_unit="angstrom",
        n_source_conformers=item.GetNumConformers(),
        n_delivered_conformers=result.n_structures,
    )
    return result
