from molsysmt._private.argdigest import arg_digest
from molsysmt._private.smonitor import NotImplementedMethodError


@arg_digest()
def get_disulfide_bonds(
    molecular_system,
    selection="all",
    structure_index=0,
    max_bond_length=None,
    group_names=None,
    pbc=True,
    syntax="MolSysMT",
    engine="MolSysMT",
    sorted=True,
    skip_digestion=False,
):
    """
    Identifying candidate disulfide bonds between sulfur atoms.

    This build-oriented compatibility function returns S–S pairs inferred from
    group identity and distance in one structure. A candidate is not proof of a
    covalent bond in the stored chemical state.


    Parameters
    ----------
    molecular_system : molecular system
        Molecular system in any supported MolSysMT format.
    selection : str, list, tuple, or numpy.ndarray, default='all'
        Selection string or boolean/integer array specifying elements.
    structure_index : int, default=0
        Zero-based index of the structure used for distance measurements.
    max_bond_length : quantity or None, default=None
        Inclusive upper limit on S–S separation. The default is 0.205 nm.
    group_names : list of str or None, default=None
        Group names eligible for pairing. The default selects only CYS.
    pbc : bool, default=True
        Whether to take periodic boundary conditions into account.
    syntax : str, default='MolSysMT'
        Selection syntax used to evaluate `selection` (e.g., 'MolSysMT', 'MDTraj').
    engine : str, default='MolSysMT'
        Detector for sulfur pairs. Only 'MolSysMT' is supported.
    sorted : bool, default=True
        Whether to sort the returned bonded atom pairs.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    list of [int, int]
        Candidate atom-index pairs in the selected structure.


    Raises
    ------
    NotSupportedFormError
        If the molecular system format is not supported.

    ArgumentError
        If input values do not meet required conditions.


    Notes
    -----
    - Sulfur atoms are identified based on element type and filtered by group name (e.g., `'CYS'`).
    - The default group name is ``CYS``. Other eligible names may be supplied.
    - Distance units are internally standardized to nanometers.


    See Also
    --------
    :func:`molsysmt.interactions.disulfides.get_disulfide_candidates`
        Report candidate pairs and distances across multiple structures.

    :func:`molsysmt.structure.get_neighbors`
        Find neighboring atoms within a distance or bond limit.

    :func:`molsysmt.build.get_missing_bonds`
        Automatically infer missing covalent bonds.

    Examples
    --------
    >>> import molsysmt as msm
    >>> molsys = msm.build.build_peptide("CysGlyCys")
    >>> sulfur = msm.select(molsys, selection='atom_name == "SG"')
    >>> xyz = msm.pyunitwizard.quantity([[[0., 0., 0.], [0.20, 0., 0.]]], "nm")
    >>> msm.set(molsys, selection=sulfur, coordinates=xyz)
    >>> msm.build.get_disulfide_bonds(molsys, max_bond_length="0.21 nm")
    [[7, 25]]
    >>> msm.build.get_disulfide_bonds(molsys, max_bond_length="0.19 nm")
    []

    .. admonition:: User guide

       Follow this link for a tutorial on how to work with this function:
       :ref:`User Guide > Tools > Build > Get disulfide bonds <Tutorial_Get_disulfide_bonds>`

    .. versionadded:: 1.0.0
    """

    if engine != "MolSysMT":
        raise NotImplementedMethodError(caller="molsysmt.build.get_disulfide_bonds")

    from molsysmt.interactions.disulfides.get_disulfide_candidates import (
        get_disulfide_candidates,
    )

    pairs_by_structure, _ = get_disulfide_candidates(
        molecular_system,
        selection=selection,
        structure_indices=structure_index,
        max_bond_length=max_bond_length,
        group_names=group_names,
        pbc=pbc,
        syntax=syntax,
        sorted=sorted,
        skip_digestion=True,
    )
    return pairs_by_structure[0].tolist()
