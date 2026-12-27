from molsysmt._private.argdigest import arg_digest


@arg_digest(form="file:crd")
def to_molsysmt_Structures(
    item, atom_indices="all", structure_indices="all", skip_digestion=False
):
    """
    Converting from file:crd to molsysmt.Structures.


    Parameters
    ----------
    item : file:crd
        Input CHARMM coordinate file in standard or extended format.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Source atom positions to retain, in the requested order.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Structure indices to retain from the single available structure.
        An empty selection returns zero structures.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    molsysmt.Structures
        Resulting object in molsysmt.Structures form.


    Notes
    -----
    The coordinate file stores angstroms. Output coordinates are unit-bearing
    quantities standardized with PyUnitWizard; no box or time is inferred.

    Examples
    --------
    >>> import molsysmt as msm
    >>> molsys = msm.systems['POPC']['popc.crd']
    >>> converted = to_molsysmt_Structures(molsys, atom_indices=[2, 0])
    >>> converted.n_atoms
    2

    .. versionadded:: 1.0.0
    """

    from molsysmt._recorda import record_conversion_result
    from molsysmt.native.structures import Structures

    from ._card import read_card

    tmp_item = Structures()
    card = read_card(item)
    tmp_item.append(coordinates=card.coordinates())
    record_conversion_result(
        "crd_coordinates",
        source_unit="angstrom",
        n_source_atoms=card.natom,
        n_source_structures=1,
        stored_structure_id=False,
    )
    return tmp_item.extract(
        atom_indices=atom_indices,
        structure_indices=structure_indices,
        copy_if_all=False,
        skip_digestion=True,
    )
