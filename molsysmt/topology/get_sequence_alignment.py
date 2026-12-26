from depdigest import dep_digest
from smonitor import signal

from molsysmt._private.argdigest import arg_digest
from molsysmt._private.smonitor import ArgumentError, NotImplementedMethodError
from molsysmt._recorda import (
    captures_outputs,
    record_execution,
    record_selection,
    recorded_call,
)
from molsysmt.basic import convert


@signal(tags=["api", "topology"])
@recorded_call("molsysmt.topology.get_sequence_alignment", "sequence_alignment")
@arg_digest()
@dep_digest("Bio", when={"engine": "Biopython"})
def get_sequence_alignment(
    molecular_system,
    selection="all",
    reference_molecular_system=None,
    reference_selection="all",
    engine="Biopython",
    syntax="MolSysMT",
    prettyprint=False,
    alignment_index=0,
    skip_digestion=False,
    *,
    scoring_profile="default",
    end_gap_policy=None,
    return_report=False,
    return_recorda=False,
):
    """
    Aligning sequences between a query and reference molecular system.


    Parameters
    ----------
    molecular_system : molecular system
        Molecular system in any supported MolSysMT format.
    selection : str, list, tuple, or numpy.ndarray, default='all'
        Selection string or boolean/integer array specifying elements.
    reference_molecular_system : molecular system, default=None
        Reference system or sequence to align against the query. Supply it
        explicitly.
    reference_selection : str, list, tuple, or numpy.ndarray, default='all'
        Independent selection in the reference system.
    engine : str, default='Biopython'
        Provider of global pairwise sequence alignment.
    syntax : str, default='MolSysMT'
        Selection syntax used to evaluate `selection` (e.g., 'MolSysMT', 'MDTraj').
    prettyprint : bool, default=False
        Print the selected alignment with colored substitutions and gaps.
    alignment_index : int or None, default=0
        Index of the requested optimal alignment. Use None to require a
        unique optimal alignment.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.
    scoring_profile : {'default', 'BLOSUM62'}, default='default'
        Global alignment with match 1, mismatch 0 and gaps opening at -0.5
        and extending at -0.1, or BLOSUM62 with gaps opening at -10 and
        extending at -0.5. Each extension starts at the second gap letter.
    end_gap_policy : {'free', 'penalized'} or None, default=None
        Apply zero or internal gap scores at both ends of both sequences.
        None selects free ends for 'default' and penalized ends for 'BLOSUM62'.
    return_report : bool, default=False
        Return the alignment, per-column source positions and coverage counts.
    return_recorda : bool, default=False
        Return the native result and a Recorda operation record as a pair.

    Returns
    -------
    tuple of str, dict, or None
        By default, the aligned query and reference strings, or None when
        printing. With ``return_report=True``, a dictionary with these fields.

        - ``aligned_query`` and ``aligned_reference``, the selected gapped strings.
        - ``query_indices`` and ``reference_indices``, tuples in alignment-column
          order. An entry is a zero-based original molecular group index or
          sequence position. A gap has entry None. Repeated positions are retained.
        - ``query_length`` and ``reference_length``, the numbers of letters before
          alignment, excluding molecular groups that contribute no letter.
        - ``paired_positions``, the number of columns with a letter on both sides.
        - ``identical_pairs`` and ``substitutions``, the numbers of equal and unequal
          letters in paired columns.
        - ``query_gaps`` and ``reference_gaps``, the numbers of gap characters on
          each side, including terminal gaps.
        - ``query_coverage`` and ``reference_coverage``, fractions from 0 to 1.
          Each equals ``paired_positions`` divided by that side's sequence length.
        - For non-default scoring, ``scoring``, ``alignment_score`` and ``software``
          describe the resolved profile, optimum and provider.


    Raises
    ------
    NotImplementedMethodError
        If an unsupported engine is requested.
    LibraryNotFoundError
        If the requested Biopython engine is unavailable.
    ArgumentError
        If sequence conversion requires missing naming context or cannot project
        a declared component to an amino-acid sequence, or if a unique
        alignment is required and several optimal alignments exist. Report mode
        also requires a nonempty, ungapped sequence from each selection.

    Notes
    -----
    Native sequence conversion reads group-aligned naming declarations. A group
    label is not an implicit choice of protonation state or chemical parent.
    Biopython is imported lazily and checked only for its selected engine;
    another engine is not substituted when it is unavailable.
    Optional Ackredit records the actual Biopython version after a successful
    alignment, without changing scoring, rendering or the returned strings.
    The report includes matches, substitutions and gaps from one alignment.
    Sequence identity counts only identical pairs and uses the query length as
    its denominator.
    An active Recorda session can record the executed alignment. With
    ``return_recorda=True``, the complete native return is the first element of
    the pair, including the dictionary when ``return_report=True``.

    See Also
    --------
    get_sequence_identity
        Calculating query-normalized identity and the source positions of matches.
    assess_sequence_alignment_region
        Checking whether optimal alignments agree at selected query positions.

    Examples
    --------
    >>> from molsysmt.topology import get_sequence_alignment
    >>> get_sequence_alignment('AG', reference_molecular_system='AG')
    ('AG', 'AG')
    >>> report = get_sequence_alignment('ACD', reference_molecular_system='MACDE',
    ...                                 return_report=True)
    >>> report['aligned_query'], report['reference_coverage'], report['query_indices']
    ('-ACD-', 0.6, (None, 0, 1, 2, None))

    .. admonition:: User guide

       See :ref:`Tutorial_Get_sequence_alignment`.

    .. versionadded:: 1.0.0
    """

    caller = "molsysmt.topology.get_sequence_alignment"
    if engine == "Biopython":
        # from ensembler.modeling.align_target_template
        # (https://github.com/choderalab/ensembler/blob/master/ensembler/modeling.py)

        from Bio import __version__ as biopython_version

        from ._alignment_scoring import DEFAULT, resolve_scoring
        from ._sequence import global_sequence_aligner

        if return_report:
            from ._sequence import sequence_with_groups

            tmp_seq, query_groups = sequence_with_groups(
                molecular_system, selection, syntax, caller=caller
            )
            tmp_ref_seq, reference_groups = sequence_with_groups(
                reference_molecular_system, reference_selection, syntax, caller=caller
            )
        else:
            tmp_ref_seq = convert(
                reference_molecular_system,
                to_form="biopython.Seq",
                selection=reference_selection,
                syntax=syntax,
            )
            tmp_seq = convert(
                molecular_system,
                to_form="biopython.Seq",
                selection=selection,
                syntax=syntax,
            )

        profile = resolve_scoring(
            scoring_profile, end_gap_policy, tmp_seq, tmp_ref_seq, caller=caller
        )
        aligner = global_sequence_aligner(profile)
        alignment = aligner.align(tmp_ref_seq, tmp_seq)
        scoring_facts = {}
        if profile != DEFAULT:
            scoring_facts = dict(
                scoring=profile.describe(aligner),
                alignment_score=float(alignment.score),
                software={"biopython": biopython_version},
            )
        if captures_outputs():
            record_execution(
                "alignment",
                engine=engine,
                engine_version=biopython_version,
                algorithm=aligner.algorithm,
                alignment_index=0 if alignment_index is None else int(alignment_index),
                query_length=len(tmp_seq),
                reference_length=len(tmp_ref_seq),
                **scoring_facts,
            )
        del (aligner, tmp_ref_seq, tmp_seq)

        if alignment_index is None:
            chosen = next(alignment)
            if next(alignment, None) is not None:
                raise ArgumentError(
                    "alignment_index",
                    caller=caller,
                    message="Several optimal alignments exist. Supply an explicit alignment_index.",
                )
        else:
            chosen = alignment[alignment_index]
        seq_ref, seq = chosen[0], chosen[1]

    else:
        raise NotImplementedMethodError(caller=caller)

    from molsysmt import _ackredit

    from ._sequence import biopython_reference

    with _ackredit.scope(caller) as provider:
        _ackredit.credit(
            provider, [biopython_reference(biopython_version)], caller, contextual=True
        )

    if prettyprint:
        textredbold = "\033[1;31;48m"  # Red bold text
        textbluebold = "\033[1;34;48m"  # Green bold text
        endcolor = "\033[m"  # reset color
        # Color guide in: http://ozzmaker.com/add-colour-to-text-in-python/

        pptxt = ""
        pptxt_ref = ""

        for res, res_ref in zip(seq, seq_ref):
            if res == res_ref:
                pptxt += res
                pptxt_ref += res_ref
            elif res == "-" and res_ref != "-":
                pptxt += res
                pptxt_ref += textbluebold + res_ref + endcolor
            elif res_ref == "-" and res != "-":
                pptxt += textbluebold + res + endcolor
                pptxt_ref += res_ref
            else:
                pptxt += textredbold + res + endcolor
                pptxt_ref += textredbold + res_ref + endcolor

        print(pptxt)
        print()
        print(pptxt_ref)

    if return_report:
        from ._sequence import alignment_report

        report = alignment_report(seq, seq_ref, query_groups, reference_groups)
        report.update(scoring_facts)
        record_selection(
            "alignment_columns",
            query_indices=report["query_indices"],
            reference_indices=report["reference_indices"],
        )
        return report
    if not prettyprint:
        return seq, seq_ref
