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
    StructuralInconsistencyError,
)
from molsysmt._recorda import captures_outputs, record_execution, recorded_call

from ._pair_parameters import classify_exceptions, mix, native_exceptions
from ._particle_partitions import axis_summary, particle_partitions

_CALLER = "molsysmt.molecular_mechanics.get_non_bonded_partition_energies"
# OpenMM 8.6 Reference, SimTKOpenMMRealType.h (kJ nm per mol e^2).
_COULOMB = 1 / (
    4 * np.pi * (1e-6 * 8.8541878128e-12 / (1.602176634e-19**2 * 6.02214076e23))
)
_TILE = 256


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


def _axis(rows):
    indices = np.concatenate(rows)
    bins = np.repeat(np.arange(len(rows)), [len(row) for row in rows])
    return indices, bins


def _crossed_exceptions(exceptions, inverse, a, b):
    """Validate all exceptions and retain only those crossing the two axes."""
    left, right = ({int(atom): i for i, atom in enumerate(axis)} for axis in (a, b))
    tiles = {}
    excluded, modified, replacements = [], [], []
    for first, second, silent, values in classify_exceptions(exceptions, _CALLER):
        if inverse is None:
            x, y = int(first), int(second)
        else:
            x, y = int(inverse[first]), int(inverse[second])
        if x in right:
            x, y = y, x
        if x not in left or y not in right:
            continue
        i, j = left[x], right[y]
        # Both kinds replace the ordinary pair before computing its distance.
        tiles.setdefault((i // _TILE, j // _TILE), []).append((i % _TILE, j % _TILE))
        if silent:
            excluded.append([x, y])
        else:
            modified.append([x, y])
            replacements.append((i, j, *values))
    return sorted(excluded), sorted(modified), tiles, replacements


def _terms(distance, charge, sigma, epsilon, recipe=None):
    if not np.isfinite(distance).all() or np.any(distance <= 0):
        raise FloatingPointError
    inverse = 1 / distance
    sixth = (sigma * inverse) ** 6
    lj = 4 * epsilon * sixth * (sixth - 1)
    factor = inverse
    if recipe is not None and recipe["cutoff_distance_nm"] is not None:
        cutoff = recipe["cutoff_distance_nm"]
        dielectric = recipe["reaction_field_dielectric"]
        scale = 1 / (2 * dielectric + 1)
        factor = (
            inverse
            + distance**2 * (dielectric - 1) * scale / cutoff**3
            - 3 * dielectric * scale / cutoff
        )
        switch = recipe["switching_distance_nm"]
        if switch is not None:
            t = np.maximum((distance - switch) / (cutoff - switch), 0)
            lj *= 1 + t**3 * (-10 + t * (15 - 6 * t))
    return _COULOMB * charge * factor, lj


def _accumulate(report, xyz, parameters, axes, tiles, replacements, excluded):
    (a, rows), (b, cols) = axes
    matrices = np.zeros((2, len(report["selection"]), len(report["selection_2"])))
    cutoff = report["recipe"]["cutoff_distance_nm"]
    rule = report["recipe"].get("combining_rule", "lorentz-berthelot")
    n_normal = 0
    evaluated_cells = None
    if "cell_coverage" in report:
        evaluated_cells = np.zeros(report["shape"], dtype=np.int64)
        excluded_cells = np.zeros_like(evaluated_cells)
        modified_cells = np.zeros_like(evaluated_cells)
        # The tiles hold both kinds of exceptions. Subtract the modified
        # ones below so only true exclusions remain.
        for (u, v), pairs in tiles.items():
            for i, j in pairs:
                excluded_cells[rows[u * _TILE + i], cols[v * _TILE + j]] += 1

    def add(i, j, terms):
        bins = (rows[i], cols[j])
        for matrix, term in zip(matrices, terms, strict=True):
            np.add.at(matrix, bins, term)
        if evaluated_cells is not None:
            np.add.at(evaluated_cells, bins, 1)

    for u in range(0, len(a), _TILE):
        x = xyz[a[u : u + _TILE]]
        for v in range(0, len(b), _TILE):
            delta = x[:, None, :] - xyz[b[v : v + _TILE]]
            d2 = np.einsum("ijk,ijk->ij", delta, delta)
            use = np.ones(d2.shape, dtype=bool) if cutoff is None else d2 < cutoff**2
            for i, j in tiles.get((u // _TILE, v // _TILE), ()):
                use[i, j] = False
            i, j = np.nonzero(use)
            if not len(i):
                continue
            r = np.sqrt(d2[i, j])
            i += u
            j += v
            ordinary = mix(parameters[a[i]].T, parameters[b[j]].T, rule)
            add(i, j, _terms(r, *ordinary, report["recipe"]))
            n_normal += len(i)

    if replacements:
        i, j, q, s, e = zip(*replacements, strict=True)
        i, j = np.array(i), np.array(j)
        r = np.linalg.norm(xyz[a[i]] - xyz[b[j]], axis=1)
        # OpenMM exceptions bypass the cutoff, reaction field and LJ switch.
        add(i, j, _terms(r, np.array(q), np.array(s), np.array(e)))
        if evaluated_cells is not None:
            np.add.at(modified_cells, (rows[i], cols[j]), 1)
            excluded_cells -= modified_cells
    keys = ("coulomb_kj_mol", "lennard_jones_kj_mol", "total_kj_mol")
    arrays = (*matrices, matrices[0] + matrices[1])
    if not all(np.isfinite(x).all() for x in arrays):
        raise FloatingPointError
    totals = {k: float(x.sum()) for k, x in zip(keys, arrays, strict=True)}
    report.update(
        totals=totals,
        energies={k: x.tolist() for k, x in zip(keys, arrays, strict=True)},
    )
    evaluated = n_normal + len(replacements)
    report["coverage"].update(
        n_excluded=excluded,
        n_modified=len(replacements),
        n_unassessed=0,
        n_evaluated=evaluated,
        n_outside_cutoff=len(a) * len(b) - evaluated - excluded,
    )
    if evaluated_cells is not None:
        outside = np.multiply.outer(np.bincount(rows), np.bincount(cols))
        outside -= evaluated_cells
        outside -= excluded_cells
        report["cell_coverage"] = dict(
            n_evaluated=evaluated_cells.tolist(),
            n_excluded=excluded_cells.tolist(),
            n_outside_cutoff=outside.tolist(),
            n_modified=modified_cells.tolist(),
        )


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
    axes = (_axis(selection), _axis(selection_2))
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
            _accumulate(report, xyz, params, axes, tiles, replacements, n_excluded)
    except (FloatingPointError, OverflowError):
        return _finish(report, "singular_or_nonfinite_interaction")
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
    excluded, modified, tiles, replacements = _crossed_exceptions(
        exception_parameters(force, _CALLER),
        mapping["output_to_source_atom_indices"],
        a,
        b,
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
        atom_positions_nm,
        check_state,
        has_particle_positions,
        model_evidence,
    )

    from ._particle_positions import particle_positions_nm

    block, facts = request
    atoms = atom_positions_nm(model, request, _CALLER)
    check_state(model, request, [0], _CALLER)
    if "virtual_sites" not in block or not has_particle_positions(block):
        error = StructuralInconsistencyError(
            reason="Declare virtual_sites and supply a position rule for every particle without an atom.",
            caller=_CALLER,
        )
        error.extra["particle_selection"] = dict(
            reason="incomplete_particle_geometry", **facts
        )
        raise error

    rows, columns = particle_partitions(
        block, facts, selection, selection_2, caller=_CALLER
    )
    axes = _axis(rows), _axis(columns)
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
    excluded, modified, tiles, replacements = _crossed_exceptions(
        native_exceptions(block["exceptions"]), None, a, b
    )
    report.update(excluded_particle_pairs=excluded, exception_particle_pairs=modified)
    params = np.column_stack((block["charge"], block["sigma"], block["epsilon"]))
    return _evaluate(report, xyz, params, axes, tiles, replacements, len(excluded))
