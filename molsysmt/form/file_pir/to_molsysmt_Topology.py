from depdigest import dep_digest

from molsysmt._private.argdigest import arg_digest


@arg_digest(form="file:pir")
@dep_digest("Bio")
def to_molsysmt_Topology(
    item, atom_indices="all", skip_digestion=False, *, structure_indices="all"
):
    """Converting complete PIR protein records into an ordered group inventory.

    Parameters
    ----------
    item : str or pathlib.Path
        Path to a PIR file with protein or untyped amino-acid records.
    atom_indices : str, default='all'
        Only 'all' is supported because records contain no atomic inventory.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.
    structure_indices : str, default='all'
        Only 'all' is supported because records have no coordinates.

    Returns
    -------
    molsysmt.Topology
        One chain, molecule and entity per occurrence, including empty records.
        The record ID supplies the chain ID and chain and molecule names.
        The description supplies the entity name. Local entity IDs are strings.

    Raises
    ------
    ArgumentError
        If the request selects atoms, a PIR header declares nucleic acid or
        a sequence contains a gap, stop or unsupported code.
    NotWithThisFormError
        If specific coordinate structures are requested.

    Notes
    -----
    Biopython removes each terminal asterisk. The native hierarchy omits the
    PIR type annotation. Keep the SeqRecord to distinguish P1, F1 and XX.
    Untyped XX records use the same amino-acid interpretation as FASTA.

    Examples
    --------
    >>> import molsysmt as msm
    >>> from pathlib import Path
    >>> from tempfile import TemporaryDirectory
    >>> with TemporaryDirectory() as directory:
    ...     path = Path(directory) / 'library.pir'
    ...     _ = path.write_text('>P1;x\\nfirst\\nAG*\\n>F1;x\\nsecond\\nW*\\n')
    ...     top = msm.convert(str(path), to_form='molsysmt.Topology')
    >>> top.chain_groups
    ((0, 1), (2,))

    .. admonition:: User guide

       See :ref:`Tutorial_Form_file_pir` for source labels and native membership.

    .. versionadded:: 1.0.0
    """
    from .._sequence_topology import from_file

    return from_file(item, "pir", atom_indices, structure_indices, caller=__name__)
