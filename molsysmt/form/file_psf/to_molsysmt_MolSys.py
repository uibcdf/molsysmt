from depdigest import dep_digest

from molsysmt._private.argdigest import arg_digest


@arg_digest(form="file:psf")
@dep_digest("openmm")
def to_molsysmt_MolSys(
    item,
    atom_indices="all",
    structure_indices="all",
    coordinates=None,
    structure_id=None,
    box=None,
    time=None,
    skip_digestion=False,
):
    """
    Reading PSF assignments and explicit connectivity into native domains.


    Parameters
    ----------
    item : molecular system
        Argument item.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Atom indices (0-based) to include.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Structure indices (0-based) to include or process.
    coordinates : object, default=None
        Argument coordinates.
    structure_id : object, default=None
        Argument structure_id.
    box : object, default=None
        Argument box.
    time : object, default=None
        Argument time.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    molsysmt.MolSys
        Selected atoms with partial charges in elementary charge units,
        force-field labels and explicit covalent bonds. Keep the source
        PSF for particle masses and higher-order terms.


    .. versionadded:: 1.0.0
    """

    from molsysmt.form.openmm_CharmmPsfFile._projection import read_native

    from .to_openmm_CharmmPsfFile import to_openmm_CharmmPsfFile

    return read_native(
        to_openmm_CharmmPsfFile(item, skip_digestion=True),
        atom_indices,
        structure_indices,
        coordinates=coordinates,
        structure_id=structure_id,
        box=box,
        time=time,
    )
