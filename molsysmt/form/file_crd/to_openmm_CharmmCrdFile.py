from depdigest import dep_digest

from molsysmt._private.argdigest import arg_digest


@arg_digest(form="file:crd")
@dep_digest("openmm")
def to_openmm_CharmmCrdFile(
    item, atom_indices="all", structure_indices="all", skip_digestion=False
):
    """
    Converting from file:crd to openmm.CharmmCrdFile.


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
    openmm.CharmmCrdFile
        Resulting object in openmm.CharmmCrdFile form.


    .. versionadded:: 1.0.0
    """

    from openmm.app import CharmmCrdFile
    from openmm.app.internal.charmm.exceptions import CharmmFileError

    from molsysmt._private.smonitor import FormatError

    from ..openmm_CharmmCrdFile.extract import extract as extract_openmm_CharmmCrdFile
    from ._card import count_atoms

    # An empty or title-only input can leave the provider searching for
    # a header indefinitely. Require one before entering its parser.
    count = count_atoms(item)
    try:
        tmp_item = CharmmCrdFile(str(item))
    except (ValueError, IndexError, CharmmFileError) as error:
        raise FormatError(
            "OpenMM could not read the CHARMM card. For fixed-width coordinates "
            "without separating spaces, convert the path to molsysmt.MolSys."
        ) from error
    if tmp_item.natom != count:
        raise FormatError(
            "The OpenMM CHARMM card atom count differs from the source header."
        )
    tmp_item = extract_openmm_CharmmCrdFile(
        tmp_item,
        atom_indices=atom_indices,
        structure_indices=structure_indices,
        copy_if_all=False,
    )

    return tmp_item
