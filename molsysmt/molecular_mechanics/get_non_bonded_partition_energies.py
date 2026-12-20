"""Decompose native or prepared nonperiodic pair interactions into crossed partitions."""

import numpy as np
from depdigest import dep_digest

from molsysmt._private.argdigest import arg_digest
from molsysmt._private.argdigest.non_bonded_partitions import DIGEST_OPTIONS
from molsysmt._private.mechanical_identity import coordinates_nm_sha256, report_sha256
from molsysmt._private.mechanical_model import (
    disclose_unused_parameters,
    rejected_query,
)
from molsysmt._private.smonitor import (
    ArgumentConflictError,
    ArgumentError,
)
from molsysmt._recorda import captures_outputs, record_execution, recorded_call

from ._non_bonded_sum import partition_axis, partition_exceptions, sum_pair_terms
from ._pair_parameters import classify_exceptions, native_exceptions
from ._particle_partitions import axis_summary, particle_partitions

_CALLER = "molsysmt.molecular_mechanics.get_non_bonded_partition_energies"


def _finish(report, reason=None):
    report.update(
        status="evaluated" if reason is None else "unevaluated", reason=reason
    )
    if captures_outputs():
        facts = {
            k: v
            for k, v in report.items()
            if k
            not in (
                "selection",
                "selection_2",
                "energies",
                "cell_coverage",
                "exception_pairs",
                "excluded_pairs",
                "particle_model",
                "particle_selection",
                "particle_selection_2",
                "excluded_particle_pairs",
                "exception_particle_pairs",
            )
        }
        if "particle_selection" in report:
            facts["particle_rows"] = axis_summary(report["particle_selection"])
            facts["particle_columns"] = axis_summary(report["particle_selection_2"])
        if "cell_coverage" in report:
            facts["cell_coverage_requested"] = True
        record_execution(
            "partition_energies",
            **facts,
            report_sha256=report_sha256(report),
        )
    return report


def _coordinates(model, n):
    from molsysmt.third_party.openmm._particle_axis import coordinates_nm

    try:
        return coordinates_nm(model.get("coordinates"), n)
    except (TypeError, ValueError, AttributeError, KeyError) as exc:
        raise ArgumentError(
            "model",
            caller=_CALLER,
            message="Supply finite particle coordinates with length units and shape (1, n_particles, 3).",
        ) from exc


@recorded_call(_CALLER, "molecular_mechanics", rejection=rejected_query)
@arg_digest(**DIGEST_OPTIONS)
def get_non_bonded_partition_energies(
    model,
    selection,
    selection_2,
    *,
    return_cell_coverage=False,
    return_recorda=False,
    skip_digestion=False,
    particle_parameters=None,
    parameter_set_index=None,
    non_bonded_method=None,
):
    """Calculating nonbonded energies between disjoint atom partitions.

    Parameters
    ----------
    model : MolSys or dict
        Native MolSys with one structure and an explicit potential, or a
        complete build_parameterized_system result with coordinates in
        particle order, including any updates supplied by the caller.
    selection : list, tuple or numpy.ndarray
        Native or prepared atom indices for one row, or a sequence of rows. Each
        partition must be nonempty. Each atom may occur only once.
    selection_2 : list, tuple or numpy.ndarray
        Native or prepared atom indices for one column, or a sequence of columns.
        Atoms must be unique across both axes. Partition order is preserved.
    return_cell_coverage : bool, default=False
        Include integer pair counts per energy cell in ``cell_coverage``.
        Omit the key by default. An unevaluated request returns None for it.
    return_recorda : bool, default=False
        Return the Recorda operation view alongside the scientific report.
        The partition operation records its own coverage, totals and report
        digest. Request a separate pair query for a full inventory.
    skip_digestion : bool, default=False
        Skip argument digestion for already validated arguments.
    particle_parameters : dict or None, default=None
        Detached unit-bearing table for the MolSys atom order and reference
        state. Declare the combining rule, exceptions and virtual sites.
        Use [] for a known absence of sites.
    parameter_set_index : int or None, default=None
        Zero-based position of a saved set on the MolSys. Use its checked
        particle table and bound state instead of a detached table.
    non_bonded_method : str or None, default=None
        Supply 'no cutoff' with either native source. Omit all three options
        for a prepared model, which supplies its own nonbonded settings.

    Returns
    -------
    dict or tuple
        JSON-compatible report with oriented matrices in 'energies' and
        crossed sums in 'totals'. Coulomb, Lennard-Jones and total values
        use kJ/mol. Unevaluated models have a reason and null energies.
        With return_recorda, also return the operation view.

    Raises
    ------
    ArgumentError
        Invalid model, coordinates, partition axis or more than one million cells.
    ArgumentConflictError
        An atom appears on both axes or only some parents of an extra
        site occur in a native partition.
    StructuralInconsistencyError
        An exception has invalid particle indices or parameters, even if it
        lies outside the requested partitions. A native pose or its
        particle geometry is incomplete or the state binding fails.

    Notes
    -----
    Native calculations use the selected atom positions and recompute
    virtual sites without moving parents. Keep all parents of an extra
    site in the same set. Mapped sites follow their own atom. The report
    keeps the native atom sets in selection and selection_2. Counts,
    excluded_particle_pairs and exception_particle_pairs use the expanded
    particle_selection and particle_selection_2 axes. Only pair terms enter
    the sum. Both geometric and Lorentz-Berthelot mixing are supported.
    The native calculation requires no OpenMM installation.

    Prepared models use one standard OpenMM NonbondedForce and prepared
    atom indices for selections, pairs and coverage. This route supports
    NoCutoff and CutoffNonPeriodic including reaction field and switched
    Lennard-Jones energies. Exceptions replace normal interactions
    even beyond the cutoff.

    Each pair on the reported counting axis contributes once to coverage.
    In each cell, ``n_evaluated``, ``n_excluded`` and ``n_outside_cutoff``
    sum to the product of the two partition sizes. Modified exceptions
    contribute to both ``n_modified`` and ``n_evaluated``. A zero energy
    may have a positive evaluated count. Ordinary pairs at the cutoff
    count as outside. Counts have the same orientation as the energies.
    Unsupported prepared force types, offsets and periodic methods are
    unevaluated. Native fractional sites, undefined local directions and
    missing pair parameters also give an unevaluated report.
    An evaluated pair-parameter report alone cannot establish energy support.
    This is a fixed-geometry energy decomposition, without binding interpretation.

    See Also
    --------
    molsysmt.third_party.openmm.build_parameterized_system
    molsysmt.molecular_mechanics.get_non_bonded_pair_parameters
    molsysmt.molecular_mechanics.get_non_bonded_potential_energy

    Examples
    --------
    >>> import molsysmt as msm
    >>> molsys = msm.build.build_peptide("AceAlaNme")
    >>> model = msm.third_party.openmm.build_parameterized_system(molsys, {}, remove_cm_motion=False)
    >>> report = msm.molecular_mechanics.get_non_bonded_partition_energies(model, [[0], [1]], [2])
    >>> report["status"], report["coverage"]["n_pairs"]
    ('evaluated', 2)
    >>> table = msm.third_party.openmm.get_particle_parameters(molsys, model)
    >>> native = msm.molecular_mechanics.get_non_bonded_partition_energies(
    ...     molsys, [[0], [1]], [2], particle_parameters=table, non_bonded_method="no cutoff")
    >>> native["pair_axis"], native["coverage"]["n_pairs"]
    ('particle_index', 2)

    .. admonition:: User guide

       See :ref:`Tutorial_Get_non_bonded_partition_energies`.

    .. versionadded:: Unreleased
    """
    axes = (partition_axis(selection), partition_axis(selection_2))
    a, b = (axis[0] for axis in axes)
    if np.intersect1d(a, b).size:
        raise ArgumentConflictError(
            "selection",
            "selection_2",
            caller=_CALLER,
            reason="Each atom must belong to only one partition across both axes.",
        )
    if len(selection) * len(selection_2) > 1_000_000:
        raise ArgumentError(
            "selection",
            caller=_CALLER,
            message="Request at most one million partition cells.",
        )

    if isinstance(model, dict):
        if any(
            value is not None
            for value in (particle_parameters, parameter_set_index, non_bonded_method)
        ):
            raise ArgumentError(
                "model",
                caller=_CALLER,
                message="A prepared model supplies its own parameters and method.",
            )
        return _prepared_report(
            model, selection, selection_2, axes, return_cell_coverage
        )

    from molsysmt._private.particle_evaluation import resolve_request

    request = resolve_request(
        model, particle_parameters, parameter_set_index, non_bonded_method, _CALLER
    )
    if request is None:
        raise ArgumentError(
            "model",
            caller=_CALLER,
            message="Choose particle_parameters or parameter_set_index and an explicit non_bonded_method.",
        )
    _check_bounds(a, b, len(request.block["atom_to_particle"]))
    return _native_report(model, request, selection, selection_2, return_cell_coverage)


def _check_bounds(a, b, size):
    for argument, axis in (("selection", a), ("selection_2", b)):
        if axis.max() >= size:
            raise ArgumentError(
                argument,
                caller=_CALLER,
                message="Use atom indices within the supplied model.",
            )


def _empty_report(selection, selection_2, pairs, return_cell_coverage):
    report = dict(
        selection=selection,
        selection_2=selection_2,
        shape=[len(selection), len(selection_2)],
        energy_unit="kJ/mol",
        reference_tolerance=dict(atol_kj_mol=1e-5, rtol=1e-9),
        recipe=None,
        energies=None,
        totals=None,
        coverage=dict(
            n_pairs=pairs,
            n_unassessed=pairs,
            n_evaluated=0,
            n_excluded=None,
            n_modified=None,
            n_outside_cutoff=None,
        ),
    )
    if return_cell_coverage:
        report["cell_coverage"] = None
    return report


def _evaluate(report, xyz, params, axes, tiles, replacements, n_excluded):
    try:
        with np.errstate(invalid="raise", divide="raise", over="raise"):
            arrays, evaluated, cells = sum_pair_terms(
                xyz,
                params,
                axes,
                tiles,
                replacements,
                report["recipe"],
                report["shape"],
                count_cells="cell_coverage" in report,
            )
            keys = ("coulomb_kj_mol", "lennard_jones_kj_mol", "total_kj_mol")
            totals = {
                key: float(array.sum()) for key, array in zip(keys, arrays, strict=True)
            }
            energies = {
                key: array.tolist() for key, array in zip(keys, arrays, strict=True)
            }
    except (FloatingPointError, OverflowError):
        return _finish(report, "singular_or_nonfinite_interaction")
    report.update(totals=totals, energies=energies)
    report["coverage"].update(
        n_excluded=n_excluded,
        n_modified=len(replacements),
        n_unassessed=0,
        n_evaluated=evaluated,
        n_outside_cutoff=report["coverage"]["n_pairs"] - evaluated - n_excluded,
    )
    if cells is not None:
        report["cell_coverage"] = cells
    return _finish(report)


@dep_digest("openmm")
def _prepared_report(model, selection, selection_2, axes, return_cell_coverage):
    from molsysmt.third_party.openmm._non_bonded import (
        exception_parameters,
        inspect_force,
        particle_table,
        partition_recipe,
    )

    a, b = (axis[0] for axis in axes)
    facts, mapping, force = inspect_force(model, _CALLER)
    n = facts["n_particles"]
    _check_bounds(a, b, n)
    xyz = _coordinates(model, n)
    report = {
        k: facts.get(k)
        for k in (
            "openmm_version",
            "system_sha256",
            "atom_map_sha256",
            "chemical_state_index",
            "structure_index",
            "force_index",
            "force_group",
            "n_particles",
            "n_exceptions",
        )
    }
    report.update(
        _empty_report(selection, selection_2, len(a) * len(b), return_cell_coverage)
    )
    report.update(
        schema="molsysmt.non_bonded_partition_energies@1",
        axis="prepared_atom_index",
        coordinates_nm_sha256=coordinates_nm_sha256(xyz),
        excluded_pairs=None,
        exception_pairs=None,
    )
    if force is None:
        return _finish(report, facts["reason"])
    excluded, modified, tiles, replacements = partition_exceptions(
        classify_exceptions(exception_parameters(force, _CALLER), _CALLER),
        a,
        b,
        inverse=mapping["output_to_source_atom_indices"],
    )
    recipe, reason = partition_recipe(model, force, facts, _CALLER)
    if reason is not None:
        return _finish(report, reason)
    report.update(recipe=recipe, excluded_pairs=excluded, exception_pairs=modified)
    forward = mapping["source_to_output_atom_indices"]
    params = particle_table(force, _CALLER)
    return _evaluate(
        report, xyz[forward], params[forward], axes, tiles, replacements, len(excluded)
    )


def _native_report(model, request, selection, selection_2, return_cell_coverage):
    from molsysmt._private.particle_evaluation import (
        model_evidence,
        pair_atom_positions_nm,
    )

    from ._particle_positions import particle_positions_nm

    block, facts = request
    atoms = pair_atom_positions_nm(model, request, _CALLER)

    rows, columns = particle_partitions(
        block, facts, selection, selection_2, caller=_CALLER
    )
    axes = partition_axis(rows), partition_axis(columns)
    a, b = (axis[0] for axis in axes)
    unused = disclose_unused_parameters(model, caller=_CALLER)
    evidence = model_evidence(model, request, unused)
    if captures_outputs():
        record_execution("particle_model", **evidence)
    report = _empty_report(
        selection, selection_2, len(a) * len(b), return_cell_coverage
    )
    report.update(
        schema="molsysmt.native_non_bonded_partition_energies@1",
        axis="atom_index",
        pair_axis="particle_index",
        particle_selection=rows,
        particle_selection_2=columns,
        n_atom_pairs=sum(map(len, selection)) * sum(map(len, selection_2)),
        structure_index=0,
        atom_coordinates_nm_sha256=coordinates_nm_sha256(atoms),
        coordinates_nm_sha256=None,
        excluded_particle_pairs=None,
        exception_particle_pairs=None,
        particle_model=evidence,
        virtual_site_policy="recompute",
    )
    if "combining_rule" not in block:
        return _finish(report, "missing_pair_parameters")
    report["recipe"] = dict(
        non_bonded_method="no_cutoff",
        cutoff_distance_nm=None,
        combining_rule=block["combining_rule"],
    )
    xyz, reason = particle_positions_nm(block, atoms)
    if reason is not None:
        return _finish(report, reason)
    report["coordinates_nm_sha256"] = coordinates_nm_sha256(xyz)
    excluded, modified, tiles, replacements = partition_exceptions(
        classify_exceptions(native_exceptions(block["exceptions"]), _CALLER), a, b
    )
    report.update(excluded_particle_pairs=excluded, exception_particle_pairs=modified)
    params = np.column_stack((block["charge"], block["sigma"], block["epsilon"]))
    return _evaluate(report, xyz, params, axes, tiles, replacements, len(excluded))
