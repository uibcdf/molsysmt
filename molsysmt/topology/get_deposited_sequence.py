from smonitor import signal

from molsysmt._private.argdigest import arg_digest


def _read_positions(source, form):
    from molsysmt.basic import convert

    if form in (
        "file:pdb",
        "file:pdb.gz",
        "string:pdb_text",
        "molsysmt.PDBFileHandler",
    ):
        owned = form != "molsysmt.PDBFileHandler"
        handler = (
            convert(source, to_form="molsysmt.PDBFileHandler", skip_digestion=True)
            if owned
            else source
        )
        try:
            if handler.entry is None:
                return {}
            return {
                record.chainId: [(None, [name], ()) for name in record.resName]
                for record in (handler.entry.primary_structure.seqres or ())
            }
        finally:
            if owned:
                handler.close()

    container_form = "mmcif.PdbxContainers.DataContainer"
    if form in (
        "string:pdb_id",
        "file:cif",
        "file:cif.gz",
        "file:bcif",
        "file:bcif.gz",
        container_form,
    ):
        from molsysmt.form.mmcif_PdbxContainers_DataContainer._polymer_reference import (
            read_polymer_reference,
        )

        container = (
            source
            if form == container_form
            else convert(source, to_form=container_form, skip_digestion=True)
        )
        return read_polymer_reference(container)

    return {}


def _position(index, label_id, names, numbering):
    pdb_id = author_id = code = None
    if len(numbering) > 1:
        status = "ambiguous"
    elif numbering:
        ((pdb_id, author_id, code),) = numbering
        status = (
            "available" if pdb_id is not None and author_id is not None else "partial"
        )
        if pdb_id is None and author_id is None and code is None:
            status = "unavailable"
    else:
        status = "unavailable"
    row = {
        "reference_index": index,
        "label_sequence_id": label_id,
        "name": names[0] if len(names) == 1 else None,
        "pdb_sequence_id": pdb_id,
        "author_sequence_id": author_id,
        "insertion_code": code,
        "numbering_status": status,
    }
    if len(names) > 1:
        row["alternative_names"] = names
    return row


@signal(tags=["api", "topology"])
@arg_digest()
def get_deposited_sequence(molecular_system, *, skip_digestion=False):
    """Reading the polymer sequence and numbering declared by a structure depositor.

    Parameters
    ----------
    molecular_system : molecular system
        Original PDB or PDBx/mmCIF document, including BinaryCIF, gzip files,
        parsed PDB handlers and in-memory mmCIF data containers. A PDB ID
        uses the PDBx document reader. Other recognized forms can lack a declaration.
    skip_digestion : bool, default=False
        Skip input validation for a trusted internal call.

    Returns
    -------
    dict
        Detached, JSON-compatible report with schema
        ``molsysmt.deposited_sequence@1``, status ('available' or 'unavailable')
        and ``chains``, keyed by deposited chain ID. Each ordered position has a
        zero-based reference index, monomer name, label, PDB and author sequence
        IDs (strings or None), insertion code and numbering status.

    Notes
    -----
    PDB SEQRES declares monomer order only. PDBx uses entity_poly_seq and
    pdbx_poly_seq_scheme, keyed by label asym ID when available. A unique
    scheme row can have partial numbering. Missing numbering is 'unavailable'.
    Conflicting rows are 'ambiguous' and their numbering fields are None.
    Alternative deposited monomers occupy one position with name None and
    an alternative_names list. Coordinates are never used to infer a label.

    See Also
    --------
    molsysmt.build.get_missing_residues
        Locate gaps in the observed groups using a deposited or explicit sequence.

    Examples
    --------
    >>> import molsysmt as msm
    >>> source = msm.systems["TcTIM"]["1tcd.bcif.gz"]
    >>> chains = msm.topology.get_deposited_sequence(source)["chains"]
    >>> [(chain, len(rows)) for chain, rows in chains.items()]
    [('A', 249), ('B', 249)]
    >>> first = chains["A"][0]
    >>> first["name"], first["pdb_sequence_id"], first["author_sequence_id"]
    ('SER', '3', None)

    .. admonition:: User guide

       See :ref:`Tutorial_Get_Deposited_Sequence` for numbering and ambiguity.

    .. versionadded:: Unreleased
    """
    from molsysmt.basic import get_form

    positions = _read_positions(molecular_system, get_form(molecular_system))
    chains = {
        chain: [
            _position(i, label, names, numbering)
            for i, (label, names, numbering) in enumerate(rows)
        ]
        for chain, rows in positions.items()
        if rows
    }
    return {
        "schema": "molsysmt.deposited_sequence@1",
        "status": "available" if chains else "unavailable",
        "chains": chains,
    }
