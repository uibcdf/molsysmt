from molsysmt._private.argdigest import arg_digest
from molsysmt._private.smonitor import NotImplementedMethodError


def _get_missing_residues_from_sequence(
    molecular_system, sequence, selection, syntax, report=None
):
    """Align a declared text reference to the selected amino-acid chain."""
    from molsysmt._private.name_resolution import native_sequence
    from molsysmt._private.smonitor import ArgumentError, NotSupportedFormError
    from molsysmt.basic import convert, get_form
    from molsysmt.topology import get_sequence_alignment

    caller = "molsysmt.build.get_missing_residues"
    form_error = None
    try:
        form = get_form(sequence)
    except NotSupportedFormError as error:
        form = None
        form_error = error
    if form not in {"string:amino_acids_1", "string:amino_acids_3"}:
        raise ArgumentError(
            "sequence",
            caller=caller,
            message="Provide an amino-acid sequence in one-letter or three-letter form.",
        ) from form_error

    topology = (
        convert(
            molecular_system,
            to_form="molsysmt.Topology",
            selection=selection,
            syntax=syntax,
            skip_digestion=True,
        )
        if report is None
        else report.topology
    )
    group_types = topology.groups["group_type"]
    amino_acids = group_types.eq("amino acid").to_numpy(dtype=bool, na_value=False)
    chains = []
    for chain, group_indices in enumerate(topology.chain_groups):
        members = [index for index in group_indices if amino_acids[index]]
        if members:
            chains.append((chain, members))
    if (
        len(chains) != 1
        or len(chains[0][1]) != amino_acids.sum()
        or group_types.eq("nucleotide").any()
    ):
        raise ArgumentError(
            "selection",
            caller=caller,
            message="A text reference requires a selection of one amino-acid chain.",
        )
    chain, members = chains[0]
    observed = native_sequence(topology, members, caller=caller)

    reference = convert(sequence, to_form="molsysmt.Topology", skip_digestion=True)
    if (
        not reference.n_groups
        or not reference.groups["group_type"]
        .eq("amino acid")
        .to_numpy(dtype=bool, na_value=False)
        .all()
    ):
        raise ArgumentError(
            "sequence",
            caller=caller,
            message="The reference must contain a nonempty sequence of amino acids.",
        )
    expected = native_sequence(reference, "all", caller=caller)
    names = reference.groups["group_name"].tolist()
    aligned_observed, aligned_expected = get_sequence_alignment(
        f"amino_acids_1:{observed}",
        reference_molecular_system=f"amino_acids_1:{expected}",
        skip_digestion=True,
    )

    gaps = {}
    insertion_position = reference_position = 0
    for actual, declared in zip(aligned_observed, aligned_expected, strict=True):
        if declared != "-":
            if actual == "-":
                gaps.setdefault(insertion_position, []).append(reference_position)
            reference_position += 1
        insertion_position += actual != "-"
    missing = {
        (chain, position): [names[index] for index in indices]
        for position, indices in gaps.items()
    }
    if report is not None:
        for index, chain_groups in enumerate(topology.chain_groups):
            if index == chain:
                report.add_chain(chain, members, names, gaps)
            else:
                report.add_chain(index, chain_groups, None, {})
        return report.result(missing, "explicit")
    return missing


def _get_reference_sequence(molecular_system, *, include_numbering=False):
    """Read deposited per-chain sequences and optional numbering."""
    from molsysmt.basic import convert, get_form

    form = get_form(molecular_system)
    if form == "file:pdb":
        handler = convert(
            molecular_system, to_form="molsysmt.PDBFileHandler", skip_digestion=True
        )
        references = {
            record.chainId: list(record.resName)
            for record in (handler.entry.primary_structure.seqres or ())
        }
        return references or None, {}

    if form == "string:pdb_id":
        import tempfile
        from pathlib import Path

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "source.bcif"
            convert(molecular_system, to_form=path, skip_digestion=True)
            return _get_reference_sequence(path, include_numbering=include_numbering)

    if form in ("file:bcif", "file:bcif.gz", "mmcif.PdbxContainers.DataContainer"):
        from molsysmt.form.mmcif_PdbxContainers_DataContainer._polymer_reference import (
            read_polymer_reference,
        )

        container = (
            molecular_system
            if form == "mmcif.PdbxContainers.DataContainer"
            else convert(
                molecular_system,
                to_form="mmcif.PdbxContainers.DataContainer",
                skip_digestion=True,
            )
        )
        return read_polymer_reference(container, include_numbering=include_numbering)

    return None, {}


def _compare_sequences(reference, observed):
    """Map an insertion position to the missing reference positions."""
    from difflib import SequenceMatcher

    return {
        position: list(range(start, stop))
        for tag, start, stop, position, _ in SequenceMatcher(
            None, reference, observed, autojunk=False
        ).get_opcodes()
        if tag == "delete"
    }


@arg_digest()
def get_missing_residues(
    molecular_system,
    sequence=None,
    selection="all",
    syntax="MolSysMT",
    engine="MolSysMT",
    *,
    return_report=False,
):
    """
    Identifying residues missing from a molecular system relative to a reference sequence.

    This function compares the residues present in the molecular system against a
    reference sequence and returns a mapping of insertion positions to the names of the
    residues that are absent.


    Parameters
    ----------
    molecular_system : molecular system
        Molecular system in any supported MolSysMT format.
    sequence : str or dict or none, default=None
        An amino-acid sequence in one-letter (for example, 'MASKPQ') or
        three-letter form (for example, 'MetAlaSerLysProGln') for one selected chain.
        A dictionary maps chain IDs to ordered lists of group names.
        None reads the deposited reference sequence when available in the
        input PDB, BinaryCIF (``.bcif`` or ``.bcif.gz``), an mmCIF
        DataContainer, or a PDB ID.
        This argument applies to the MolSysMT engine.
    selection : str, list, tuple, or numpy.ndarray, default='all'
        Selection string or boolean/integer array specifying elements.
    syntax : str, default='MolSysMT'
        Selection syntax used to evaluate `selection` (e.g., 'MolSysMT', 'MDTraj').
    engine : str, default='MolSysMT'
        Detection engine, either 'MolSysMT' or 'PDBFixer'.
    return_report : bool, default=False
        Return the result together with a correspondence and coverage report
        when using the MolSysMT engine. Requires a readable group and chain
        hierarchy.

    Returns
    -------
    dict or tuple of (dict, dict)
        Dictionary mapping ``(chain_index, insertion_position)`` tuples to lists
        of residue names (str).  ``chain_index`` is the 0-based index of the chain
        in the (sub)system; ``insertion_position`` is the 0-based index within that
        chain's *structural* sequence before which the missing residues should be
        inserted.  For insertions after the last residue of a chain the
        ``insertion_position`` equals the number of residues in that chain.
        With ``return_report=True``, the second dictionary uses schema
        ``molsysmt.missing_residue_report@1``. It records ``reference_source``
        ('deposited', 'explicit' or 'unavailable') and a list of ``chains``.
        Each chain record links its local ``chain_index`` to the
        ``source_chain_index`` on the input axis, identifies its coverage
        and includes any ``gaps``. Each gap records its insertion position,
        available flanking groups and the reference positions and labels
        of the missing residues.


    Raises
    ------
    ArgumentError
        If a text reference is not an amino-acid sequence or the selection
        does not identify one amino-acid chain.
    LibraryNotFoundError
        If the optional Biopython dependency for text-reference alignment is
        unavailable.
    NotImplementedMethodError
        If the requested engine is unsupported or the report is requested
        with the PDBFixer engine.


    Notes
    -----
    Text references use the global alignment from
    :func:`molsysmt.topology.get_sequence_alignment`. Only amino-acid groups
    contribute to the observed sequence. A gap in that sequence counts as a
    missing residue. An aligned substitution represents a present residue.
    The supplied reference determines which internal and terminal groups are
    expected. Insertion positions count amino acids in the observed sequence.
    Text alignment uses the optional Biopython provider.

    The report uses the input hierarchy as its source axis. A previously
    extracted input has its own source axis. A chain with status 'evaluated'
    and an empty gap list completed the comparison. Status 'unevaluated'
    carries a reason, such as 'missing_reference'. The
    ``selection_covers_source_groups`` field identifies whether the selection
    retained every observed group in that input chain. Residues excluded
    by a partial selection can appear as gaps relative to that selection.
    Reference indices are 0-based positions in the selected reference sequence.
    BinaryCIF numbering uses available labels from ``_pdbx_poly_seq_scheme``.
    Author sequence IDs, PDB sequence IDs and insertion codes are distinct.

    **engine='MolSysMT' limitations:**
    Only amino-acid and nucleotide chains with a detectable reference sequence are
    analysed.  Non-standard residues in the reference that are absent from the
    structure will be reported as missing; non-standard residues present in the
    structure but absent from the reference will be silently ignored.

    **Post-1.0 roadmap:**
    When ``sequence=None`` and the molecular system has no embedded sequence
    information, a future version will optionally query UniProt or the PDB REST API
    using the entity name or PDB ID.

    Examples
    --------
    >>> import molsysmt as msm
    >>> molsys = msm.convert("EACFGH", to_form="molsysmt.Topology")
    >>> msm.build.get_missing_residues(molsys, selection="chain_index==0",
    ...                               sequence="MEACDFGHK")
    {(0, 0): ['MET'], (0, 3): ['ASP'], (0, 6): ['LYS']}
    >>> missing, report = msm.build.get_missing_residues(
    ...     molsys, sequence="EACDFGH", return_report=True)
    >>> report['chains'][0]['gaps'][0]['next_group']['source_group_index']
    3

    .. admonition:: User guide

       See :ref:`Tutorial_Get_missing_residues` for an explicit reference and
       the interpretation of insertion positions.

    .. versionadded:: 1.0.0
    """

    output = {}

    if engine == "MolSysMT":
        report = None
        if return_report:
            from ._missing_residue_report import _MissingResidueReport

            report = _MissingResidueReport(molecular_system, selection, syntax)
        if isinstance(sequence, str):
            return _get_missing_residues_from_sequence(
                molecular_system, sequence, selection, syntax, report
            )

        import warnings

        from molsysmt.basic import convert, get

        # Step 1: extract reference sequence from the *original* form (before conversion)
        ref_sequence = sequence
        numbering = {}
        if ref_sequence is None:
            ref_sequence, numbering = _get_reference_sequence(
                molecular_system, include_numbering=return_report
            )

        if ref_sequence is None and report is None:
            warnings.warn(
                "get_missing_residues(engine='MolSysMT'): no reference sequence "
                "available.  Pass a 'sequence' argument or use a PDB/BCIF input "
                "that contains SEQRES / _entity_poly_seq records.  "
                "Returning empty dict.",
                UserWarning,
                stacklevel=2,
            )
            return output

        # Use a native hierarchy for the selected chain and group queries.
        native = (
            convert(
                molecular_system,
                to_form="molsysmt.MolSys",
                selection=selection,
                syntax=syntax,
                skip_digestion=True,
            )
            if report is None
            else report.topology
        )

        chain_indices = get(
            native, element="chain", chain_index=True, skip_digestion=True
        )
        chain_ids = get(native, element="chain", chain_id=True, skip_digestion=True)

        for chain_idx, chain_id in zip(chain_indices, chain_ids):
            ref_seq = None if ref_sequence is None else ref_sequence.get(chain_id)
            if ref_seq is None and report is None:
                continue

            structural = get(
                native,
                element="group",
                selection=f"chain_index=={chain_idx}",
                group_index=return_report,
                group_name=True,
                skip_digestion=True,
            )
            observed, struct_seq = (None, structural) if report is None else structural
            gaps = (
                _compare_sequences(ref_seq, struct_seq)
                if ref_seq is not None and struct_seq
                else {}
            )
            for position, indices in gaps.items():
                output[(int(chain_idx), position)] = [
                    ref_seq[index] for index in indices
                ]
            if report is not None:
                report.add_chain(
                    chain_idx, observed, ref_seq, gaps, numbering.get(chain_id)
                )
        if report is not None:
            reference_source = "explicit" if sequence is not None else "deposited"
            return report.result(
                output, "unavailable" if ref_sequence is None else reference_source
            )

    elif engine == "PDBFixer":
        from molsysmt.basic import convert

        if return_report:
            raise NotImplementedMethodError(
                method=engine,
                caller="molsysmt.build.get_missing_residues",
                message="Use engine='MolSysMT' to request a missing-residue report.",
            )
        temp_molecular_system = convert(
            molecular_system,
            to_form="pdbfixer.PDBFixer",
            selection=selection,
            syntax=syntax,
        )
        temp_molecular_system.findMissingResidues()

        for (
            chain_index,
            insertion_position,
        ), residue_names in temp_molecular_system.missingResidues.items():
            output[(chain_index, insertion_position)] = residue_names

    else:
        raise NotImplementedMethodError

    return output
