"""Public geometric overlap assessment."""

from smonitor import signal

from molsysmt._private.argdigest import arg_digest
from molsysmt._private.argdigest.steric import DIGEST_OPTIONS
from molsysmt._recorda import (
    captures_outputs,
    record_execution,
    record_selection,
    recorded_call,
)

from ._steric import StericScreen, radius_receipt

_CALLER = "molsysmt.structure.get_steric_overlaps"


def _record(report):
    record_selection(
        "steric_axes",
        selection=report["selection"],
        selection_2=report["selection_2"],
        mobile_selection=report["mobile_selection"] or [],
        overlapping_group_indices_a=report["overlapping_group_indices"]["A"],
        overlapping_group_indices_b=report["overlapping_group_indices"]["B"],
    )
    facts = {
        key: value
        for key, value in report.items()
        if key
        not in {
            "selection",
            "selection_2",
            "mobile_selection",
            "overlapping_group_indices",
            "unassessed_atom_indices",
            "unassessed_reasons",
            "radius_assignment",
            "excluded_pairs",
            "exception_pairs",
            "witnesses",
            "excluded_witnesses",
        }
    }
    if "radius_assignment" in report:
        facts["radius_assignment"] = radius_receipt(report)
    facts["mobility_specified"] = report["mobile_selection"] is not None
    for key in ("excluded_pairs", "exception_pairs", "witnesses", "excluded_witnesses"):
        facts[key] = report[key][:8]
        facts[key + "_supplied_count"] = len(report[key])
    facts["unassessed_atoms"] = {
        side: {
            "count": len(ids),
            "examples": {
                str(i): report["unassessed_reasons"][side][str(i)] for i in ids[:8]
            },
        }
        for side, ids in report["unassessed_atom_indices"].items()
    }
    record_execution("steric_overlaps", **facts)


@signal(tags=["api", "structure"])
@recorded_call(_CALLER, "steric_overlaps")
@arg_digest(**DIGEST_OPTIONS)
def get_steric_overlaps(
    molecular_system,
    selection="all",
    selection_2=None,
    *,
    structure_index=0,
    radius_definition="vdw",
    overlap_threshold="0 nm",
    exclude_bonded_within=0,
    excluded_pairs=None,
    exception_pairs=None,
    include_hydrogens=True,
    mobile_selection=None,
    pbc=False,
    max_witnesses=100,
    pair_minima=False,
    syntax="MolSysMT",
    skip_digestion=False,
    return_recorda=False,
):
    """Measuring signed steric overlaps between two atom selections.

    Parameters
    ----------
    molecular_system : molecular system
        Native MolSys with coordinates in the desired geometry.
    selection : str, list, tuple or numpy.ndarray, default='all'
        First atom population (A), on the original axis.
    selection_2 : str, list, tuple, numpy.ndarray or None, default=None
        Second population (B). None compares A with itself.
    structure_index : int, default=0
        Source structure whose coordinates, box and state assignment apply.
    radius_definition : str, default='vdw'
        Use elemental 'vdw' or implicit-hydrogen 'protor' radii. ProtOr
        requires heavy atoms only. Set include_hydrogens=False to filter them.
    overlap_threshold : quantity or str, default='0 nm'
        Inclusive minimum of radius sum minus distance, as a finite length.
    exclude_bonded_within : int, default=0
        Exclude pairs with paths up to this many stored bonds (0 through 3).
    excluded_pairs : sequence or None, default=None
        Unordered source atom pairs to omit from evaluation.
    exception_pairs : sequence or None, default=None
        Mark these pairs without changing radii or overriding exclusions.
    include_hydrogens : bool, default=True
        Include supplied hydrogen atoms. No hydrogens are generated.
    mobile_selection : str, list, tuple, numpy.ndarray or None, default=None
        Label potentially movable atoms. None leaves mobility unspecified.
    pbc : bool, default=False
        Use minimum-image distances in the supplied periodic box.
    max_witnesses : int, default=100
        Maximum number of examples per list. Counts cover the full domain.
    pair_minima : bool, default=False
        Return limiting pairs over the entire evaluated domain, independently
        of the overlap threshold and witness limit.
    syntax : str, default='MolSysMT'
        Selection syntax for string expressions.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.
    return_recorda : bool, default=False
        Return the operation's Recorda view alongside the result.

    Returns
    -------
    dict or tuple
        JSON-compatible report in nm, or the report and its Recorda view.
        The evaluated, excluded and unassessed counts partition the pair
        domain. Each of ``n_pairs_excluded_by_reason`` and
        ``n_pairs_unassessed_by_reason`` sums to its corresponding total.
        ``overlapping_group_indices`` lists all known groups by oriented side
        A and B even when ``witnesses_truncated`` is true.

    Raises
    ------
    ArgumentError
        For invalid axes, settings or an absent requested box.

    Notes
    -----
    Count each distinct unordered pair once. Orient A to B, preferring the
    lower atom index first when both orders qualify. Witnesses sort by
    decreasing overlap then by the oriented indices. A pair qualifies if
    its signed overlap reaches the threshold within 1e-12 nm, including
    equality. ``max_overlap_nm`` covers all evaluated pairs before thresholding
    and can be negative. It is None exactly when ``n_pairs_evaluated`` is zero.

    With ``pair_minima=True``, the additional ``pair_minima`` dictionary reports
    ``minimum_distance_ratio`` over all evaluated pairs and
    ``minimum_heavy_atom_ratio`` over pairs without H, D or T. Both minimize
    distance divided by the radius sum. ``minimum_hydrogen_distance`` minimizes
    distance in nm over pairs with at least one H, D or T. Each minimum is a
    witness with ``radius_sum_nm`` and dimensionless ``distance_ratio``, or None
    for an empty domain. Exact ties use the lowest oriented atom indices.
    The counts ``n_heavy_atom_pairs_evaluated`` and ``n_hydrogen_pairs_evaluated``
    partition the evaluated pairs. Check coverage before interpreting minima.

    Explicit exclusions take precedence over bond paths. Of the remaining
    pairs, those lacking a radius, finite coordinates or both are counted
    separately. A nonfinite distance also leaves a pair unassessed.
    This screen does not infer bonds or evaluate energy.

    For ProtOr, ``radius_assignment`` gives the complete lookup on the union
    of both effective axes, even with no witnesses. Element approximations
    contribute to the score. Unsupported and placeholder entries remain
    unassessed. No single radius per element describes ProtOr.

    See Also
    --------
    molsysmt.physchem.get_atomic_radius
    molsysmt.physchem.get_protor_vdw_radius
    molsysmt.structure.get_contacts

    Examples
    --------
    >>> import molsysmt as msm
    >>> system = msm.build.build_peptide("AceSerNme")
    >>> result = msm.structure.get_steric_overlaps(system, [0, 1], [1, 0])
    >>> result["n_pairs_evaluated"]
    1
    >>> excluded = msm.structure.get_steric_overlaps(system, [0], [1], excluded_pairs=[[0, 1]])
    >>> excluded["n_pairs_evaluated"], excluded["max_overlap_nm"]
    (0, None)
    >>> check = msm.structure.get_steric_overlaps(system, [0], [1], pair_minima=True, max_witnesses=0)
    >>> check["pair_minima"]["minimum_distance_ratio"]["atom_indices"]
    [0, 1]

    .. admonition:: User guide

       See :ref:`Tutorial_Get_steric_overlaps` for coverage and exclusions.

    .. versionadded:: Unreleased
    """
    screen = StericScreen(
        molecular_system,
        selection,
        selection_2,
        structure_index=structure_index,
        radius_definition=radius_definition,
        overlap_threshold=overlap_threshold,
        exclude_bonded_within=exclude_bonded_within,
        excluded_pairs=excluded_pairs or [],
        exception_pairs=exception_pairs or [],
        include_hydrogens=include_hydrogens,
        mobile_selection=mobile_selection,
        pbc=pbc,
        max_witnesses=max_witnesses,
        syntax=syntax,
    )
    report = screen.evaluate(screen.xyz, pair_minima=pair_minima)
    if captures_outputs():
        _record(report)
    return report
