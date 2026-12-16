"""Decompose one mapped nonperiodic OpenMM force into crossed partitions."""

import json
from hashlib import sha256

import numpy as np
from depdigest import dep_digest

from molsysmt._private.argdigest import arg_digest
from molsysmt._private.argdigest.non_bonded_partitions import DIGEST_OPTIONS
from molsysmt._private.mechanical_identity import coordinates_nm_sha256
from molsysmt._private.smonitor import ArgumentConflictError, ArgumentError
from molsysmt._recorda import captures_outputs, record_execution, recorded_call

from .get_non_bonded_pair_parameters import get_non_bonded_pair_parameters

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
            )
        }
        if "cell_coverage" in report:
            facts["cell_coverage_requested"] = True
        record_execution(
            "partition_energies",
            **facts,
            report_sha256=sha256(
                json.dumps(report, sort_keys=True, allow_nan=False).encode()
            ).hexdigest(),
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
    atoms = np.concatenate(rows)
    bins = np.repeat(np.arange(len(rows)), [len(row) for row in rows])
    return atoms, bins


def _crossed(pairs, left, right):
    result = []
    for i, j in pairs:
        if i in left and j in right:
            result.append([i, j])
        elif j in left and i in right:
            result.append([j, i])
    return sorted(result)


def _recipe(force, method, forcefield):
    from openmm import unit

    cutoff = dielectric = switch = None
    if method == "cutoff_nonperiodic":
        cutoff = force.getCutoffDistance().value_in_unit(unit.nanometer)
        dielectric = force.getReactionFieldDielectric()
        if (
            not np.isfinite([cutoff, dielectric]).all()
            or cutoff <= 0
            or dielectric <= 0
        ):
            raise ArgumentError(
                "model", caller=_CALLER, message="Invalid reaction field or cutoff."
            )
        if force.getUseSwitchingFunction():
            switch = force.getSwitchingDistance().value_in_unit(unit.nanometer)
            if not 0 <= switch < cutoff:
                raise ArgumentError(
                    "model", caller=_CALLER, message="Invalid switching distance."
                )
    return dict(
        forcefield=forcefield,
        non_bonded_method=method,
        cutoff_distance_nm=cutoff,
        reaction_field_dielectric=dielectric,
        switching_distance_nm=switch,
    )


def _parameters(force, n):
    from openmm import unit

    values = np.empty((n, 3))
    for i in range(n):
        q, s, e = force.getParticleParameters(i)
        values[i] = (
            q.value_in_unit(unit.elementary_charge),
            s.value_in_unit(unit.nanometer),
            e.value_in_unit(unit.kilojoule_per_mole),
        )
    if not np.isfinite(values).all() or np.any(values[:, 1:] < 0):
        raise ArgumentError(
            "model", caller=_CALLER, message="Invalid particle parameters."
        )
    return values


def _exceptions(force, inverse, left, right, excluded, modified):
    from openmm import unit

    # Remove all exception pairs from ordinary tiles before evaluating distances.
    tiles = {}
    for a, b in excluded + modified:
        i, j = left[a], right[b]
        tiles.setdefault((i // _TILE, j // _TILE), []).append((i % _TILE, j % _TILE))
    replacements = []
    if modified:
        wanted = {tuple(sorted((a, b))): (left[a], right[b]) for a, b in modified}
        for index in range(force.getNumExceptions()):
            a, b, q, s, e = force.getExceptionParameters(index)
            key = tuple(sorted((inverse[a], inverse[b])))
            if key in wanted:
                replacements.append(
                    (
                        *wanted.pop(key),
                        q.value_in_unit(unit.elementary_charge**2),
                        s.value_in_unit(unit.nanometer),
                        e.value_in_unit(unit.kilojoule_per_mole),
                    )
                )
        if wanted:
            raise ArgumentError(
                "model", caller=_CALLER, message="Incomplete exception mapping."
            )
    return tiles, replacements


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


def _accumulate(report, xyz, parameters, axes, tiles, replacements):
    (a, rows), (b, cols) = axes
    matrices = np.zeros((2, len(report["selection"]), len(report["selection_2"])))
    cutoff = report["recipe"]["cutoff_distance_nm"]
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
            qa, sa, ea = parameters[a[i]].T
            qb, sb, eb = parameters[b[j]].T
            add(
                i,
                j,
                _terms(
                    r,
                    qa * qb,
                    0.5 * (sa + sb),
                    np.sqrt(ea) * np.sqrt(eb),
                    report["recipe"],
                ),
            )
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
    excluded = len(report["excluded_pairs"])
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


@recorded_call(_CALLER, "molecular_mechanics")
@arg_digest(**DIGEST_OPTIONS)
@dep_digest("openmm")
def get_non_bonded_partition_energies(
    model,
    selection,
    selection_2,
    *,
    return_cell_coverage=False,
    return_recorda=False,
    skip_digestion=False,
):
    """Calculating crossed nonbonded energies between disjoint prepared atom partitions.

    Parameters
    ----------
    model : dict
        Complete build_parameterized_system result. Coordinates are read in
        particle order, including any updates supplied by the caller.
    selection : list, tuple or numpy.ndarray
        Prepared atom indices for one row, or a sequence of rows. Each
        partition must be nonempty. Each atom may occur only once.
    selection_2 : list, tuple or numpy.ndarray
        Prepared atom indices for one column, or a sequence of columns.
        Atoms must be unique across both axes. Partition order is preserved.
    return_cell_coverage : bool, default=False
        Include integer pair counts per energy cell in ``cell_coverage``.
        Omit the key by default. An unevaluated request returns None for it.
    return_recorda : bool, default=False
        Return the Recorda operation view alongside the scientific report.
    skip_digestion : bool, default=False
        Skip argument digestion for already validated arguments.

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
        An atom appears on both axes.

    Notes
    -----
    Uses the supplied standard OpenMM NonbondedForce on one structure.
    Supports NoCutoff and CutoffNonPeriodic including reaction field and
    switched Lennard-Jones energies. Exceptions replace normal interactions
    even beyond the cutoff. All atom pairs contribute once to coverage.
    In each cell, ``n_evaluated``, ``n_excluded`` and ``n_outside_cutoff``
    sum to the product of the two partition sizes. Modified exceptions
    contribute to both ``n_modified`` and ``n_evaluated``. A zero energy
    may have a positive evaluated count. Ordinary pairs at the cutoff
    count as outside. Counts have the same orientation as the energies.
    Unsupported force types, offsets and periodic methods are unevaluated.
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
    >>> model = msm.third_party.openmm.build_parameterized_system(molsys, {})
    >>> report = msm.molecular_mechanics.get_non_bonded_partition_energies(model, [[0], [1]], [2])
    >>> report["status"], report["coverage"]["n_pairs"]
    ('evaluated', 2)

    .. admonition:: User guide

       See :ref:`Tutorial_Get_non_bonded_partition_energies`.

    .. versionadded:: Unreleased
    """
    import openmm as mm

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
    inventory = get_non_bonded_pair_parameters(model)
    n = inventory["n_particles"]
    if max(a.max(), b.max()) >= n:
        raise ArgumentError(
            "selection",
            caller=_CALLER,
            message="Use prepared indices within the supplied model.",
        )
    xyz = _coordinates(model, n)
    pairs = len(a) * len(b)
    report = {
        k: inventory.get(k)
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
        schema="molsysmt.non_bonded_partition_energies@1",
        axis="prepared_atom_index",
        selection=selection,
        selection_2=selection_2,
        coordinates_nm_sha256=coordinates_nm_sha256(xyz),
        shape=[len(selection), len(selection_2)],
        energy_unit="kJ/mol",
        reference_tolerance=dict(atol_kj_mol=1e-5, rtol=1e-9),
        recipe=None,
        energies=None,
        totals=None,
        excluded_pairs=None,
        exception_pairs=None,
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
    if inventory["status"] != "evaluated":
        return _finish(report, inventory["reason"])
    system = model["system"]
    force = system.getForce(inventory["force_index"])
    method = inventory["non_bonded_method"]
    if force.getNonbondedMethod() not in (
        mm.NonbondedForce.NoCutoff,
        mm.NonbondedForce.CutoffNonPeriodic,
    ):
        return _finish(report, "unsupported_non_bonded_method")
    if not force.getIncludeDirectSpace():
        return _finish(report, "direct_space_disabled")
    if any(system.isVirtualSite(i) for i in range(n)):
        return _finish(report, "virtual_sites")
    report["recipe"] = _recipe(force, method, model["report"].get("forcefield"))
    left, right = ({int(atom): i for i, atom in enumerate(axis)} for axis in (a, b))
    excluded = _crossed(inventory["excluded_pairs"], left, right)
    modified = _crossed(inventory["exception_pairs"], left, right)
    report.update(excluded_pairs=excluded, exception_pairs=modified)
    mapping = model["report"]["atom_map"]
    forward = np.asarray(mapping["source_to_output_atom_indices"], dtype=int)
    inverse = np.asarray(mapping["output_to_source_atom_indices"], dtype=int)
    tiles, replacements = _exceptions(force, inverse, left, right, excluded, modified)
    params = _parameters(force, n)
    try:
        with np.errstate(invalid="raise", divide="raise", over="raise"):
            _accumulate(
                report, xyz[forward], params[forward], axes, tiles, replacements
            )
    except (FloatingPointError, OverflowError):
        return _finish(report, "singular_or_nonfinite_interaction")
    return _finish(report)
