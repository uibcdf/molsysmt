from molsysmt._private.argdigest import arg_digest


@arg_digest(form="mmcif.PdbxContainers.DataContainer")
def to_molsysmt_Structures(
    item, atom_indices="all", structure_indices="all", skip_digestion=False
):
    """
    Converting from mmcif.PdbxContainers.DataContainer to molsysmt.Structures.


    Parameters
    ----------
    item : mmcif.PdbxContainers.DataContainer
        Parsed categories for one deposited entry.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Atom indices (0-based) to include.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Structure indices (0-based) to include or process.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    molsysmt.Structures
        Independent structure series in the requested atom and model order.
        Both axes allow repetitions.


    .. versionadded:: 1.0.0
    """

    from molsysmt._private.variables import is_all
    from molsysmt.native._bioassembly import restrict_to_atoms

    from ._model_axis import project_ensemble

    native = project_ensemble(item, structure_indices=structure_indices)
    series = native.structures.extract(
        atom_indices=atom_indices, copy_if_all=False, skip_digestion=True
    )
    if not is_all(atom_indices) and series.bioassembly is not None:
        series.bioassembly = restrict_to_atoms(
            series.bioassembly, native.topology, atom_indices
        )
    return series
