"""Inspect native particle tables and mapped OpenMM nonbonded forces."""

import json
from hashlib import sha256
from math import isfinite, sqrt
from numbers import Integral

import numpy as np
from depdigest import dep_digest

from molsysmt._private.argdigest import arg_digest
from molsysmt._private.argdigest.non_bonded_pairs import DIGEST_OPTIONS
from molsysmt._private.smonitor import ArgumentError, StructuralInconsistencyError
from molsysmt._recorda import (
    captures_outputs,
    record_execution,
    record_selection,
    recorded_call,
)

from ._amber_parameter_identity import map_sha256, system_sha256

_CALLER = "molsysmt.molecular_mechanics.get_non_bonded_pair_parameters"


def _finish(report, reason=None):
    report["reason"] = reason
    report["status"] = "evaluated" if reason is None else "unevaluated"
    if captures_outputs():
        record_execution(
            "non_bonded_pairs",
            **{
                k: v
                for k, v in report.items()
                if k
                not in (
                    "pairs",
                    "excluded_pairs",
                    "exception_pairs",
                    "excluded_particle_pairs",
                    "exception_particle_pairs",
                )
            },
            n_excluded=len(report["excluded_pairs"]) if reason is None else None,
            n_modified=len(report["exception_pairs"]) if reason is None else None,
            report_sha256=sha256(
                json.dumps(report, sort_keys=True, allow_nan=False).encode()
            ).hexdigest(),
        )
    return report


def _mapping(model, n):
    from openmm.app import Topology

    from molsysmt.element.atom import compose_atom_maps

    metadata = model.get("report")
    if (
        not isinstance(metadata, dict)
        or metadata.get("schema") != "molsysmt.openmm_parameterization@1"
    ):
        raise ArgumentError(
            "model",
            caller=_CALLER,
            message="Supply the complete result of build_parameterized_system.",
        )
    raw = metadata.get("atom_map")
    if not isinstance(raw, dict) or np.size(metadata.get("omitted_atom_indices")) != 0:
        return None
    if any(
        not isinstance(metadata.get(name), Integral)
        or isinstance(metadata[name], bool)
        or metadata[name] < 0
        for name in ("structure_index", "chemical_state_index")
    ):
        return None
    try:
        mapping = compose_atom_maps([raw])
    except (
        ArgumentError,
        StructuralInconsistencyError,
        TypeError,
        ValueError,
        KeyError,
    ):
        return None
    if (
        mapping["n_source_atoms"] != n
        or mapping["n_output_atoms"] != n
        or np.any(mapping["source_to_output_atom_indices"] < 0)
    ):
        return None
    top = model.get("topology")
    if (
        not isinstance(top, Topology)
        or top.getNumAtoms() != n
        or metadata["chemical_state_index"]
        != getattr(top, "_molsysmt_chemical_state_index", None)
    ):
        return None
    inverse = mapping["output_to_source_atom_indices"]
    for j, atom in enumerate(top.atoms()):
        if atom.index != j:
            return None
        for key, value in (("ids", atom.id), ("names", atom.name)):
            for axis, i in (("output", j), ("source", inverse[j])):
                labels = raw.get(f"{axis}_atom_{key}")
                if labels is None or labels[i] != value:
                    return None
    return mapping


def _parameters(product, sigma, epsilon):
    if not all(map(isfinite, (product, sigma, epsilon))) or sigma < 0 or epsilon < 0:
        raise StructuralInconsistencyError(
            reason="Invalid nonbonded pair parameters.", caller=_CALLER
        )
    return dict(
        charge_product_e2=float(product),
        sigma_nm=float(sigma),
        epsilon_kj_mol=float(epsilon),
    )


def _ordinary(first, second, rule):
    q1, s1, e1 = first
    q2, s2, e2 = second
    if min(e1, e2, s1, s2) < 0:
        raise StructuralInconsistencyError(
            reason="Negative particle sigma or epsilon.", caller=_CALLER
        )
    sigma = (s1 + s2) / 2 if rule == "lorentz-berthelot" else sqrt(s1) * sqrt(s2)
    return _parameters(q1 * q2, sigma, sqrt(e1) * sqrt(e2))


def _classify(
    forward, inverse, pairs, by_particle, exceptions, particle, rule, *, native
):
    """Project complete inventories and evaluate just the requested pairs."""

    def particles(i, j):
        return (int(i), int(j)) if by_particle else (int(forward[i]), int(forward[j]))

    requested = {tuple(sorted(particles(*pair))) for pair in pairs}
    replacements = {}
    excluded, modified = [], []
    excluded_particles, modified_particles = [], []
    unmapped = 0
    for index, (a, b, values) in enumerate(exceptions):
        key = tuple(sorted((a, b)))
        silent = values["charge_product_e2"] == 0 and values["epsilon_kj_mol"] == 0
        if native:
            (excluded_particles if silent else modified_particles).append(list(key))
        i, j = int(inverse[a]), int(inverse[b])
        if min(i, j) < 0:
            unmapped += 1
        else:
            (excluded if silent else modified).append(sorted((i, j)))
        if key in requested:
            replacements[key] = dict(
                exception_index=index,
                classification="excluded" if silent else "modified",
                **values,
            )
    rows = []
    for pair in pairs:
        a, b = particles(*pair)
        entry = replacements.get(tuple(sorted((a, b))))
        if entry is None:
            entry = dict(
                exception_index=None,
                classification="normal",
                **_ordinary(particle(a), particle(b), rule),
            )
        rows.append(
            dict(
                atom_indices=[int(inverse[a]), int(inverse[b])],
                particle_indices=[a, b],
                **entry,
            )
        )
    result = dict(
        pairs=rows, excluded_pairs=sorted(excluded), exception_pairs=sorted(modified)
    )
    if native:
        result.update(
            excluded_particle_pairs=sorted(excluded_particles),
            exception_particle_pairs=sorted(modified_particles),
            n_unmapped_exceptions=unmapped,
        )
    return result


def _openmm_exceptions(force, n):
    from openmm import unit

    seen = set()
    for index in range(force.getNumExceptions()):
        a, b, q, s, e = force.getExceptionParameters(index)
        if min(a, b) < 0 or max(a, b) >= n or a == b:
            raise StructuralInconsistencyError(
                reason="Invalid OpenMM exception particle indices.", caller=_CALLER
            )
        key = tuple(sorted((a, b)))
        if key in seen:
            raise StructuralInconsistencyError(
                reason="Duplicate OpenMM exception pair.", caller=_CALLER
            )
        seen.add(key)
        yield (
            a,
            b,
            _parameters(
                q.value_in_unit(unit.elementary_charge**2),
                s.value_in_unit(unit.nanometer),
                e.value_in_unit(unit.kilojoule_per_mole),
            ),
        )


def _native_exceptions(table):
    for (a, b), q, s, e in zip(
        table["particle_pairs"],
        table["charge_product"],
        table["sigma"],
        table["epsilon"],
        strict=True,
    ):
        yield int(a), int(b), _parameters(q, s, e)


def _check_bounds(pairs, by_particle, size):
    if size is not None and any(max(pair) >= size for pair in pairs):
        raise ArgumentError(
            "particle_pairs" if by_particle else "atom_pairs",
            caller=_CALLER,
            message="Use indices within the requested model axis.",
        )


def _native_report(model, pairs, by_particle):
    from molsysmt.native import MolecularMechanicsDict, MolSys
    from molsysmt.native._particle_parameters import _inverse, evidence
    from molsysmt.native.molecular_mechanics_dict import _header

    if isinstance(model, MolecularMechanicsDict):
        count = _header(model)
        block = model.data.get("particle_parameters")
        if block is None and "particle_parameters" in model.data:
            raise ValueError("Invalid null particle table in MolecularMechanicsDict.")
    elif isinstance(model, MolSys):
        count = model.topology.n_atoms
        block = model.molecular_mechanics._particle_parameters
    else:
        count = model._atom_count()
        block = model._particle_parameters

    report = dict(
        schema="molsysmt.native_non_bonded_pair_parameters@1",
        axis="atom_index",
        requested_axis="particle_index" if by_particle else "atom_index",
        n_source_atoms=count,
        n_requested=len(pairs),
        pairs=None,
        excluded_pairs=None,
        exception_pairs=None,
        excluded_particle_pairs=None,
        exception_particle_pairs=None,
        n_unmapped_exceptions=None,
    )
    if not by_particle:
        _check_bounds(pairs, False, count)
    if block is None:
        return _finish(report, "missing_particle_parameters")
    report.update(evidence(block, count))
    if by_particle:
        _check_bounds(pairs, True, report["n_particles"])
    if "combining_rule" not in block:
        return _finish(report, "missing_pair_parameters")

    def particle(index):
        return tuple(
            float(block[field][index]) for field in ("charge", "sigma", "epsilon")
        )

    report.update(
        _classify(
            block["atom_to_particle"],
            _inverse(block),
            pairs,
            by_particle,
            _native_exceptions(block["exceptions"]),
            particle,
            block["combining_rule"],
            native=True,
        )
    )
    return _finish(report)


@recorded_call(_CALLER, "molecular_mechanics")
@arg_digest(**DIGEST_OPTIONS)
def get_non_bonded_pair_parameters(
    model,
    atom_pairs=None,
    *,
    particle_pairs=None,
    skip_digestion=False,
    return_recorda=False,
):
    """Inspecting effective nonbonded parameters for atom or particle pairs.

    Parameters
    ----------
    model : MolSys, MolecularMechanics, MolecularMechanicsDict or dict
        Native working particle table or complete result of
        :func:`molsysmt.third_party.openmm.build_parameterized_system`.
        To inspect a saved set, pass the result of
        ``source.get_mechanical_parameters(index)``.
    atom_pairs : list, tuple, numpy.ndarray or None, default=None
        Ordered rows of two distinct atom indices. For OpenMM these refer to
        the prepared atoms. Repetition and orientation are preserved.
    particle_pairs : list, tuple, numpy.ndarray or None, default=None
        Ordered rows on the particle axis, including extra particles. Supply
        at most one pair argument. Omit both to obtain inventories alone.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.
    return_recorda : bool, default=False
        Return the result together with its Recorda operation view.

    Returns
    -------
    dict or tuple
        JSON-compatible report or the report and a Recorda view. On evaluation,
        pairs give the effective charge product in squared elementary charges,
        sigma in nm and epsilon in kJ/mol. Pass the sorted atom inventories
        ``excluded_pairs`` and ``exception_pairs`` to
        :func:`molsysmt.structure.get_steric_overlaps` after checking status.
        Native reports also give ``excluded_particle_pairs`` and
        ``exception_particle_pairs``. A particle without an atom has atom
        index -1 in a requested row and never enters the atom inventories.

    Raises
    ------
    ArgumentError
        If the input form or the requested pairs are invalid.
    ValueError
        If the native particle table violates its storage contract.
    StructuralInconsistencyError
        If exception indices or inspected force parameters are invalid.

    Notes
    -----
    Native tables require an explicit combining rule and a complete exception
    table. Missing data leave the result unevaluated. Ordinary pairs multiply
    charges and use geometric mean epsilon. Lorentz-Berthelot uses arithmetic
    mean sigma and the geometric rule uses geometric mean sigma.
    OpenMM inspection requires one standard NonbondedForce with Lorentz-Berthelot
    mixing. An explicit exception replaces all three terms. A zero charge product
    and zero epsilon together identify an excluded exception. A normal pair
    can have both terms zero. Modified exceptions remain visible to the
    geometric screen. Offsets, additional unsupported forces or an incomplete
    map leave the result unevaluated. The model supplies parameters only.
    The method and cutoff distance describe the force. This operation does
    not apply a distance cutoff, a switch or reciprocal-space corrections.

    See Also
    --------
    molsysmt.structure.get_steric_overlaps : Screen geometric overlaps.
    molsysmt.molecular_mechanics.get_non_bonded_potential_energy : Evaluate selected sets.

    Examples
    --------
    >>> import molsysmt as msm
    >>> peptide = msm.build.build_peptide("AceAlaNme")
    >>> model = msm.third_party.openmm.build_parameterized_system(peptide, {1: "ALA"})
    >>> report = msm.molecular_mechanics.get_non_bonded_pair_parameters(model, [[0, 1]])
    >>> report["status"], report["pairs"][0]["atom_indices"]
    ('evaluated', [0, 1])
    >>> from molsysmt.native import MolecularMechanics
    >>> q = msm.pyunitwizard.quantity
    >>> table = dict(atom_to_particle=[1], mass=q([1., 2.], "Da"),
    ...              charge=q([-0.5, 0.5], "elementary_charge"),
    ...              sigma=q([0.2, 0.4], "nm"), epsilon=q([1., 4.], "kJ/mol"),
    ...              combining_rule="geometric", exceptions={})
    >>> native = MolecularMechanics(particle_parameters=table)
    >>> row = msm.molecular_mechanics.get_non_bonded_pair_parameters(
    ...     native, particle_pairs=[[1, 0]])["pairs"][0]
    >>> row["atom_indices"], row["epsilon_kj_mol"]
    ([0, -1], 2.0)

    .. admonition:: User guide

       See :ref:`Tutorial_Get_non_bonded_pair_parameters`.

    .. versionadded:: Unreleased
    """
    if atom_pairs is not None and particle_pairs is not None:
        raise ArgumentError(
            "particle_pairs",
            caller=_CALLER,
            message="Choose either atom_pairs or particle_pairs.",
        )
    by_particle = particle_pairs is not None
    pairs = particle_pairs if by_particle else atom_pairs
    if pairs is None:
        pairs = []
    if captures_outputs():
        axis = "particle" if by_particle else "atom"
        record_selection(
            "requested_pairs",
            **{
                f"first_{axis}_indices": [i for i, j in pairs],
                f"second_{axis}_indices": [j for i, j in pairs],
            },
        )
    if isinstance(model, dict):
        return _openmm_report(model, pairs, by_particle)
    return _native_report(model, pairs, by_particle)


@dep_digest("openmm")
def _openmm_report(model, pairs, by_particle):
    import openmm as mm

    from molsysmt import pyunitwizard as puw
    from molsysmt._private.mechanical_model import inspect_system

    system = model.get("system")
    if not isinstance(system, mm.System):
        raise ArgumentError("model", caller=_CALLER)
    n = system.getNumParticles()
    _check_bounds(pairs, by_particle, n)
    report = dict(
        schema="molsysmt.non_bonded_pair_parameters@1",
        axis="prepared_atom_index",
        n_particles=n,
        n_requested=len(pairs),
        pairs=None,
        excluded_pairs=None,
        exception_pairs=None,
        openmm_version=mm.__version__,
        system_sha256=system_sha256(system),
    )
    if by_particle:
        report["requested_axis"] = "particle_index"
    mapping = _mapping(model, n)
    if mapping is None:
        return _finish(report, "incomplete_atom_map")
    report.update(
        n_source_atoms=mapping["n_source_atoms"],
        atom_map_sha256=map_sha256(mapping),
        structure_index=int(model["report"]["structure_index"]),
        chemical_state_index=int(model["report"]["chemical_state_index"]),
    )
    forces = list(system.getForces())
    indices = [i for i, f in enumerate(forces) if isinstance(f, mm.NonbondedForce)]
    report["non_bonded_force_indices"] = indices
    if len(indices) > 1:
        return _finish(report, "multiple_non_bonded_forces")
    allowed = (
        mm.NonbondedForce,
        mm.HarmonicBondForce,
        mm.HarmonicAngleForce,
        mm.PeriodicTorsionForce,
        mm.RBTorsionForce,
        mm.CMMotionRemover,
    )
    unsupported = sorted(
        {type(f).__name__ for f in forces if not isinstance(f, allowed)}
    )
    if unsupported:
        report["unsupported_force_types"] = unsupported
        return _finish(report, "unsupported_force")
    if not indices:
        return _finish(report, "missing_non_bonded_force")
    force = forces[indices[0]]
    settings = inspect_system(system)["nonbonded"][0]
    cutoff = settings["cutoff_distance"]
    report.update(
        force_index=indices[0],
        force_name=force.getName(),
        force_group=force.getForceGroup(),
        non_bonded_method=settings["method"],
        cutoff_distance_nm=None
        if cutoff is None
        else float(puw.get_value(cutoff, to_unit="nm")),
        n_exceptions=force.getNumExceptions(),
    )
    if force.getNumParticles() != n:
        return _finish(report, "incomplete_particle_axis")
    if (
        force.getNumParticleParameterOffsets()
        or force.getNumExceptionParameterOffsets()
    ):
        return _finish(report, "parameter_offsets")

    def particle(index):
        q, s, e = force.getParticleParameters(index)
        return (
            q.value_in_unit(mm.unit.elementary_charge),
            s.value_in_unit(mm.unit.nanometer),
            e.value_in_unit(mm.unit.kilojoule_per_mole),
        )

    report.update(
        _classify(
            mapping["source_to_output_atom_indices"],
            mapping["output_to_source_atom_indices"],
            pairs,
            by_particle,
            _openmm_exceptions(force, n),
            particle,
            "lorentz-berthelot",
            native=False,
        )
    )
    return _finish(report)
