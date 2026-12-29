import numpy as np
from smonitor import signal

from molsysmt._private.argdigest import arg_digest
from molsysmt._private.smonitor import (
    ArgumentError,
    NotImplementedMethodError,
    StructuralInconsistencyError,
)
from molsysmt._recorda import record_execution, record_selection, recorded_call
from molsysmt.configure import with_configure_overrides
from molsysmt.topology._sequence import (
    DEFAULT_ALIGNMENT_BUDGET,
    DEFAULT_ALIGNMENT_CELL_BUDGET,
)

_CALLER = "molsysmt.structure.least_rmsd_align"


def _anchor_population(
    source, selection, structures, syntax, argument, *, allow_empty=False
):
    from molsysmt.basic import get, select
    from molsysmt.basic._index_validation import normalize_mask

    if isinstance(selection, str):
        atoms = select(
            source, selection=selection, structure_indices=structures, syntax=syntax
        )
    else:
        atoms = normalize_mask(source, selection, "atom", _CALLER)
    if allow_empty and atoms is not None and np.asarray(atoms).shape == (0,):
        return None
    if atoms is None or np.asarray(atoms).ndim != 1 or len(atoms) == 0:
        raise ArgumentError(
            argument,
            caller=_CALLER,
            message="Alignment requires one nonempty flat atom population.",
        )
    atoms = np.unique(np.asarray(atoms, dtype=np.int64))
    data = get(
        source,
        element="atom",
        selection=atoms,
        group_index=True,
        atom_name=True,
        output_type="dictionary",
    )
    groups = np.asarray(data["group_index"])
    names = np.asarray(data["atom_name"], dtype=object)
    return atoms, groups, names


def _paired_anchors(query, reference, groups, reference_groups):
    """Preserve aligned group pairs and match unambiguous selected atom names."""
    query_atoms, query_groups, query_names = query
    reference_atoms, reference_group_indices, reference_names = reference
    query_positions, reference_positions = {}, {}
    for position, group in enumerate(query_groups):
        query_positions.setdefault(int(group), []).append(position)
    for position, group in enumerate(reference_group_indices):
        reference_positions.setdefault(int(group), []).append(position)
    fitted, fitted_reference = [], []
    for group, reference_group in zip(groups, reference_groups, strict=True):
        left = query_positions[group]
        right = reference_positions[reference_group]
        left_names = query_names[left].tolist()
        right_names = reference_names[right].tolist()
        if (
            any(
                not isinstance(name, str) or not name
                for name in left_names + right_names
            )
            or len(set(left_names)) != len(left_names)
            or len(set(right_names)) != len(right_names)
            or set(left_names) != set(right_names)
        ):
            raise ArgumentError(
                "reference_selection",
                caller=_CALLER,
                message="Each aligned group pair must select the same unique atom names; use least_rmsd_fit for explicit arbitrary atom correspondences.",
            )
        by_name = dict(zip(right_names, reference_atoms[right], strict=True))
        fitted.extend(query_atoms[left].tolist())
        fitted_reference.extend(int(by_name[name]) for name in left_names)
    return fitted, fitted_reference


@signal(tags=["api", "structure"])
@recorded_call(_CALLER, "rigid_fit")
@with_configure_overrides
@arg_digest()
def least_rmsd_align(
    molecular_system,
    selection='atom_name=="CA"',
    structure_indices="all",
    reference_molecular_system=None,
    reference_selection=None,
    reference_structure_index=0,
    syntax="MolSysMT",
    engine_sequence_alignment="Biopython",
    engine_least_rmsd_fit="MolSysMT",
    in_place=False,
    use_gpu=None,
    gpu_backend=None,
    precision=None,
    skip_digestion=False,
    *,
    selection_move=None,
    max_alignments=DEFAULT_ALIGNMENT_BUDGET,
    max_alignment_cells=DEFAULT_ALIGNMENT_CELL_BUDGET,
    return_report=False,
    return_recorda=False,
):
    """
    Aligning molecular components using sequence-derived atomic correspondences.

    The selected atom populations are projected to their original amino-acid
    groups. Biopython aligns these sequences; only identically aligned groups
    supply fit anchors. Selected atoms are paired by name within each matched
    group. The unit-quaternion solver in :func:`molsysmt.structure.least_rmsd_fit`
    computes a common rigid transformation per structure,
    applied by default to every atom in each query component touched by
    ``selection``. An explicit moving selection can include other components.

    Parameters
    ----------
    molecular_system : molecular system
        Molecular system in any supported form providing readable/writable
        coordinates, group identity, atom names and component membership.
    selection : str, list, tuple, or numpy.ndarray, default='atom_name=="CA"'
        Query anchor atom population: a selection expression, atom indices or
        a Boolean mask over the full query atom axis. Numeric values always
        address atoms, never groups. Order and repetitions do not change this
        population. Complete components containing these atoms move by default.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Nonnegative query structure indices to align. Nonconsecutive and
        repeated indices are supported; unselected structures stay unchanged.
    reference_molecular_system : molecular system or None, default=None
        Readable reference system. None uses the input system. Reference anchor
        coordinates are captured before edits, also for in-place self alignment.
    reference_selection : str, list, tuple, or numpy.ndarray, or None, default=None
        Anchor atom population on the reference's own atom axis. None uses
        ``selection``. Supply an independent selection when atom numbering or
        Boolean-mask lengths differ between the systems.
    reference_structure_index : int, default=0
        Nonnegative reference structure index used for every query structure.
    syntax : str, default='MolSysMT'
        Selection syntax used to resolve both atom populations before sequence
        projection. Resolved indices are delegated in canonical MolSysMT syntax.
    engine_sequence_alignment : str, default='Biopython'
        Sequence alignment provider. Only 'Biopython' is supported; the optional
        Biopython dependency is required for this calculation.
    engine_least_rmsd_fit : str, default='MolSysMT'
        Structural fit provider. Only 'MolSysMT' is supported.
    in_place : bool, default=False
        If True, update query components and return None. Otherwise return an
        independent aligned system in the query's form.
    use_gpu : bool or None, default=None
        GPU control delegated to least_rmsd_fit. None uses application settings.
    gpu_backend : str or None, default=None
        GPU backend delegated to least_rmsd_fit; None uses application settings.
    precision : {'single', 'double'} or None, default=None
        Coordinate-publication precision delegated to least_rmsd_fit; None
        uses application settings. Native CPU arithmetic stays float64;
        supported single-coordinate quantization is a separate final step.
    skip_digestion : bool, default=False
        Whether to skip argument digestion for already validated internal calls.

    selection_move : str, list, tuple, numpy.ndarray or None, default=None
        Move atoms in this query selection. None moves the components containing
        query anchors. Use 'all' to place the complete query.
    max_alignments : int, default=1024
        Maximum number of optimal alignments examined in report mode.
    max_alignment_cells : int, default=1000000
        Maximum sequence alignment grid size in report mode.
    return_report : bool, default=False
        Require agreement on the selected query mapping and return ordered
        anchor pairs and CPU transforms. Set use_gpu=False for this mode.
    return_recorda : bool, default=False
        Return the ordinary result together with the Recorda operation.

    Returns
    -------
    molecular system or None or dict or tuple
        Independent aligned system when ``in_place=False``; None otherwise.
        With a report these values appear under ``molecular_system``.
        The JSON-compatible ``report`` contains status, reason, alignment
        evidence, atom and group index pairs, moving atoms and transforms.
        Rejection leaves inputs untouched and returns None for the system.
        The CPU convention in nm is ``(X - c) @ R.T + c + t`` for row vectors.

    Raises
    ------
    ArgumentError
        If an atom population or structure scope is invalid or empty, fewer
        than three corresponding atoms exist, or a matched group pair does not
        select the same unique atom names. Invalid correspondences reject before
        coordinate publication.
    StructuralInconsistencyError
        If fit anchors cannot define a unique three-dimensional rotation,
        including collinear points, or the query has no stored chemical-state
        component membership defining the atoms that move together.
    NotImplementedMethodError
        If an unsupported sequence alignment or fit engine is requested.

    Notes
    -----
    Atom populations project to unique group indices in topology sequence order.
    Caps, water and other non-amino-acid groups do not supply sequence letters.
    The sequence tool retains its separate group-index selection contract.
    Paired source group indices remain paired when constructing atom anchors;
    atom numbering and local atom order may differ in the two systems.
    Mismatched amino acids do not supply anchors. Selected atoms in unmatched
    groups still contribute their components to the moved population.

    No chain-assignment search, chemistry preparation or periodic reconstruction
    is performed. Make components whole before fitting when appropriate. The
    reference and unselected query components remain unchanged. Native coordinate
    setters invalidate stored interaction coverage for edited structures.
    Length units and precision are handled by least_rmsd_fit and PyUnitWizard.
    The default uses get_sequence_identity. Report mode checks every selected
    query group through assess_sequence_alignment_region before pairing
    identical groups. Conflicting maps or incomplete enumeration return no
    pose. Both sequence tools provide optional Ackredit reporting.

    See Also
    --------
    molsysmt.topology.get_sequence_identity : Mapping identical aligned groups.
    molsysmt.structure.least_rmsd_fit : Fitting explicit ordered atom pairs.

    Examples
    --------
    >>> import molsysmt as msm
    >>> molsys = msm.convert(msm.systems['pentalanine']['traj_pentalanine.h5msm'],
    ...     structure_indices=[0, 8, 3])
    >>> atoms = msm.select(molsys, selection='atom_name=="CA"')
    >>> aligned = msm.structure.least_rmsd_align(
    ...     molsys, selection=atoms, structure_indices=[2, 0],
    ...     reference_structure_index=1, use_gpu=False)
    >>> msm.get(aligned, n_structures=True)
    3

    >>> result = msm.structure.least_rmsd_align(
    ...     molsys, selection_move="all", return_report=True, use_gpu=False)
    >>> result["report"]["status"], len(result["report"]["transforms"])
    ('ok', 3)

    .. admonition:: Tutorial

       See :ref:`Tutorial_Least_rmsd_align` for independent atom populations and
       self-reference examples.

    .. versionadded:: 1.0.0
    """

    if engine_sequence_alignment != "Biopython" or engine_least_rmsd_fit != "MolSysMT":
        raise NotImplementedMethodError(caller=_CALLER)

    from molsysmt._private.structure_indices import ensure_nonempty_structure_indices
    from molsysmt.basic import get
    from molsysmt.basic._index_validation import validate_structure_indices
    from molsysmt.structure import least_rmsd_fit
    from molsysmt.topology import get_sequence_identity

    reference = (
        molecular_system
        if reference_molecular_system is None
        else reference_molecular_system
    )
    if reference_selection is None:
        reference_selection = selection
    structure_indices = validate_structure_indices(
        molecular_system, structure_indices, _CALLER
    )
    ensure_nonempty_structure_indices(structure_indices, caller=_CALLER)
    reference_structure_indices = validate_structure_indices(
        reference, [reference_structure_index], _CALLER
    )
    from . import _fit_report as audit

    query = _anchor_population(
        molecular_system,
        selection,
        structure_indices,
        syntax,
        "selection",
        allow_empty=return_report,
    )
    target = _anchor_population(
        reference,
        reference_selection,
        reference_structure_indices,
        syntax,
        "reference_selection",
        allow_empty=return_report,
    )
    if return_report:
        from molsysmt.topology import assess_sequence_alignment_region

        report = audit.start_report(
            molecular_system, structure_indices, reference_structure_index, []
        )
        report["basis"] = "identical_groups_by_atom_name"
        if query is None or target is None:
            return audit.rejected(report, "insufficient_anchors")
        alignment = assess_sequence_alignment_region(
            molecular_system,
            "all",
            reference,
            selection=np.unique(query[1]).tolist(),
            reference_selection=np.unique(target[1]).tolist(),
            max_alignments=max_alignments,
            max_alignment_cells=max_alignment_cells,
        )
        # The regional API uses tuples. Keep the exported report stable across JSON round trips.
        for evidence in [alignment, *alignment["witnesses"]]:
            for key in ("query_indices", "reference_indices", "pair_status"):
                if evidence.get(key) is not None:
                    evidence[key] = list(evidence[key])
        report["alignment"] = alignment
        if alignment["status"] != "agreed":
            return audit.rejected(report, "alignment_" + alignment["status"])
        pairs = [
            [a, b]
            for a, b, status in zip(
                alignment["query_indices"],
                alignment["reference_indices"],
                alignment["pair_status"],
                strict=True,
            )
            if status == "identical"
        ]
        groups = [a for a, b in pairs]
        reference_groups = [b for a, b in pairs]
        identity = 100.0 * len(groups) / len(alignment["query_indices"])
        report["group_correspondence"] = pairs
        report["identity_percent"] = identity
    else:
        identity, groups, reference_groups = get_sequence_identity(
            molecular_system,
            selection=np.unique(query[1]).tolist(),
            reference_molecular_system=reference,
            reference_selection=np.unique(target[1]).tolist(),
            syntax="MolSysMT",
            engine="Biopython",
        )
    try:
        fitted, reference_fitted = _paired_anchors(
            query, target, groups, reference_groups
        )
    except ArgumentError:
        if not return_report:
            raise
        return audit.rejected(report, "anchor_mismatch")
    if len(fitted) < 3:
        if return_report:
            return audit.rejected(report, "insufficient_anchors")
        raise ArgumentError(
            "selection",
            caller=_CALLER,
            message="Sequence alignment must supply at least three corresponding anchor atoms.",
        )
    if selection_move is None:
        components = get(molecular_system, element="atom", component_index=True)
        if components is None:
            raise StructuralInconsistencyError(
                reason="Sequence-guided component alignment requires stored chemical-state component membership.",
                caller=_CALLER,
            )
        components = np.asarray(components)
        selected_components = np.unique(components[query[0]])
        moving = np.flatnonzero(np.isin(components, selected_components)).tolist()
    else:
        moving = audit.atom_axis(
            molecular_system, selection_move, structure_indices, syntax
        )
        if not moving:
            raise ArgumentError(
                "selection_move",
                caller=_CALLER,
                message="Select at least one atom to move.",
            )
    record_execution(
        "sequence_fit",
        identity_percent=identity,
        engine=engine_sequence_alignment,
        n_anchors=len(fitted),
    )
    record_selection(
        "fit_selection",
        atom_indices=fitted,
        reference_atom_indices=reference_fitted,
        moving_atom_indices=moving,
        structure_indices=structure_indices,
    )
    result = least_rmsd_fit(
        molecular_system=molecular_system,
        selection=moving,
        selection_fit=fitted,
        structure_indices=structure_indices,
        reference_molecular_system=reference,
        reference_selection_fit=reference_fitted,
        reference_structure_index=reference_structure_index,
        to_form=None,
        in_place=in_place,
        engine="MolSysMT",
        syntax="MolSysMT",
        use_gpu=use_gpu,
        gpu_backend=gpu_backend,
        precision=precision,
        skip_digestion=True,
        return_report=return_report,
    )
    if return_report:
        result["report"].update(
            basis=report["basis"],
            alignment=alignment,
            identity_percent=identity,
            group_correspondence=pairs,
        )
        audit.record_fit(result["report"])
    return result
