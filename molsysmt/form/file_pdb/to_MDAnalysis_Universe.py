from depdigest import dep_digest

from molsysmt._private.argdigest import arg_digest


@arg_digest(form="file:pdb")
@dep_digest("MDAnalysis")
def to_MDAnalysis_Universe(
    item, atom_indices="all", structure_indices="all", skip_digestion=False
):
    """
    Converting from file:pdb to MDAnalysis.Universe.


    Parameters
    ----------
    item : molecular system
        Argument item.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Retain unique atoms in source topology order.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Structure indices (0-based) to include or process.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    MDAnalysis.Universe
        Resulting object in MDAnalysis.Universe form.


    .. versionadded:: 1.0.0
    """

    from MDAnalysis import Universe

    from molsysmt._private.resident_inventory import retained_atoms

    from ..MDAnalysis_Universe.extract import extract
    from ._model_records import check_model_order, record_projection

    check_model_order(item)
    source = Universe(item)
    result = None
    try:
        atoms = retained_atoms(
            source._topology,
            atom_indices,
            to_MDAnalysis_Universe,
            provider="mdanalysis",
        )
        record_projection("MDAnalysis.Universe", structure_indices)
        result = extract(
            source,
            atom_indices=atoms,
            structure_indices=structure_indices,
            copy_if_all=False,
            skip_digestion=True,
        )
        return result
    finally:
        if result is not source:
            source.trajectory.close()
