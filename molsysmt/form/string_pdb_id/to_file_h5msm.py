from molsysmt._private.argdigest import arg_digest


@arg_digest(form="string:pdb_id")
def to_file_h5msm(
    item,
    atom_indices="all",
    structure_indices="all",
    output_filename=None,
    skip_digestion=False,
):
    """
    Converting from string:pdb_id to file:h5msm.


    Parameters
    ----------
    item : str
        PDB accession such as ``1VII`` or ``pdb_id:1VII``.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Atom indices (0-based) to include.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Structure indices (0-based) to include or process.
    output_filename : str or pathlib.Path, default=None
        Output file path for serialization.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    file:h5msm
        Selected native data in the current default H5MSM schema.


    .. versionadded:: 1.0.0
    """

    from molsysmt import h5msm

    from ._entry import project

    return h5msm.write(project(item, atom_indices, structure_indices), output_filename)
