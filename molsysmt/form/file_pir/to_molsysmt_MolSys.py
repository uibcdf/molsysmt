from depdigest import dep_digest

from molsysmt._private.argdigest import arg_digest


@arg_digest(form="file:pir")
@dep_digest("Bio")
def to_molsysmt_MolSys(
    item, atom_indices="all", skip_digestion=False, *, structure_indices="all"
):
    """Converting PIR protein records to a group-only molecular system.

    Parameters
    ----------
    item : str or pathlib.Path
        Path to the PIR file. Each occurrence supplies a separate molecule.
    atom_indices : str, default='all'
        Only 'all' is accepted on this sequence inventory.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.
    structure_indices : str, default='all'
        Only 'all' is accepted because the records contain no coordinates.

    Returns
    -------
    molsysmt.MolSys
        The PIR sequence topology with zero stored atoms and structures.
        Chemical states are unspecified.

    Raises
    ------
    ArgumentError
        If the source declares nucleic acid, contains unsupported positions
        or the request specifies atomic indices.
    NotWithThisFormError
        If the request specifies coordinate structures.

    See Also
    --------
    molsysmt.form.file_pir.to_molsysmt_Topology.to_molsysmt_Topology
        Interpreting sequence letters, labels and PIR annotations.

    Examples
    --------
    >>> import molsysmt as msm
    >>> from pathlib import Path
    >>> from tempfile import TemporaryDirectory
    >>> with TemporaryDirectory() as directory:
    ...     path = Path(directory) / 'input.pir'
    ...     _ = path.write_text('>P1;alpha\\nfirst\\nAG*\\n')
    ...     molsys = msm.convert(str(path), to_form='molsysmt.MolSys')
    >>> molsys.topology.n_groups, molsys.structures.n_structures
    (2, 0)

    .. admonition:: User guide

       See :ref:`Tutorial_Form_file_pir` for PIR record conversion.

    .. versionadded:: 1.0.0
    """
    from molsysmt.native import MolSys, Structures

    from .to_molsysmt_Topology import to_molsysmt_Topology

    topology = to_molsysmt_Topology(
        item, atom_indices=atom_indices, structure_indices=structure_indices
    )
    return MolSys._from_partial_domains(topology=topology, structures=Structures())
