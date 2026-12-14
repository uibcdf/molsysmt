"""Inspect one mapped OpenMM nonbonded force on the prepared atom axis."""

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
                if k not in ("pairs", "excluded_pairs", "exception_pairs")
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
    from openmm import unit

    values = dict(
        charge_product_e2=float(product.value_in_unit(unit.elementary_charge**2)),
        sigma_nm=float(sigma.value_in_unit(unit.nanometer)),
        epsilon_kj_mol=float(epsilon.value_in_unit(unit.kilojoule_per_mole)),
    )
    if (
        not all(map(isfinite, values.values()))
        or values["sigma_nm"] < 0
        or values["epsilon_kj_mol"] < 0
    ):
        raise StructuralInconsistencyError(
            reason="Invalid OpenMM nonbonded pair parameters.", caller=_CALLER
        )
    return values


def _classify(force, mapping, pairs):
    from openmm import unit

    forward = mapping["source_to_output_atom_indices"]
    inverse = mapping["output_to_source_atom_indices"]
    requested = {tuple(sorted(pair)) for pair in pairs}
    seen = set()
    exceptions = {}
    excluded = []
    modified = []
    for index in range(force.getNumExceptions()):
        a, b, q, s, e = force.getExceptionParameters(index)
        if min(a, b) < 0 or max(a, b) >= len(inverse) or a == b:
            raise StructuralInconsistencyError(
                reason="Invalid OpenMM exception particle indices.", caller=_CALLER
            )
        key = tuple(sorted((int(inverse[a]), int(inverse[b]))))
        if key in seen:
            raise StructuralInconsistencyError(
                reason="Duplicate OpenMM exception pair.", caller=_CALLER
            )
        seen.add(key)
        values = _parameters(q, s, e)
        silent = values["charge_product_e2"] == 0 and values["epsilon_kj_mol"] == 0
        (excluded if silent else modified).append(list(key))
        if key not in requested:
            continue
        exceptions[key] = dict(
            exception_index=index,
            classification="excluded" if silent else "modified",
            **values,
        )
    rows = []
    for i, j in pairs:
        a, b = int(forward[i]), int(forward[j])
        entry = exceptions.get(tuple(sorted((i, j))))
        if entry is None:
            q1, s1, e1 = force.getParticleParameters(a)
            q2, s2, e2 = force.getParticleParameters(b)
            energy = unit.kilojoule_per_mole
            first, second = e1.value_in_unit(energy), e2.value_in_unit(energy)
            if min(first, second) < 0:
                raise StructuralInconsistencyError(
                    reason="Negative OpenMM particle epsilon.", caller=_CALLER
                )
            values = _parameters(
                q1 * q2, (s1 + s2) / 2, sqrt(first) * sqrt(second) * energy
            )
            entry = dict(exception_index=None, classification="normal", **values)
        rows.append(dict(atom_indices=[i, j], particle_indices=[a, b], **entry))
    return dict(
        pairs=rows, excluded_pairs=sorted(excluded), exception_pairs=sorted(modified)
    )


@recorded_call(_CALLER, "molecular_mechanics")
@arg_digest(**DIGEST_OPTIONS)
@dep_digest("openmm")
def get_non_bonded_pair_parameters(
    model, atom_pairs=None, *, skip_digestion=False, return_recorda=False
):
    """Inspecting effective pair parameters and mapped OpenMM exceptions.

    Parameters
    ----------
    model : dict
        Complete result of :func:`molsysmt.third_party.openmm.build_parameterized_system`.
        The immediate atom map joins the prepared atoms to the particles.
    atom_pairs : list, tuple, numpy.ndarray or None, default=None
        Ordered rows of two distinct prepared atom indices. Repetition and
        orientation are preserved. None requests the exception inventories only.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.
    return_recorda : bool, default=False
        Return the result together with its Recorda operation view.

    Returns
    -------
    dict or tuple
        JSON-compatible report or the report and a Recorda view. On evaluation,
        pairs give the effective charge product in squared elementary charges,
        sigma in nm and epsilon in kJ/mol. The two complete sorted inventories
        can be passed directly as excluded_pairs and exception_pairs to
        :func:`molsysmt.structure.get_steric_overlaps`. Check status first.

    Raises
    ------
    ArgumentError
        If the input is not a parameterized model or a pair is invalid.
    StructuralInconsistencyError
        If exception indices or inspected force parameters are invalid.

    Notes
    -----
    One standard NonbondedForce supplies Lorentz-Berthelot parameters for
    ordinary pairs. An explicit exception replaces them. A zero charge product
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

    .. admonition:: User guide

       See :ref:`Tutorial_Get_non_bonded_pair_parameters`.

    .. versionadded:: Unreleased
    """
    import openmm as mm

    from molsysmt import pyunitwizard as puw
    from molsysmt._private.mechanical_model import inspect_system

    system = model.get("system")
    if not isinstance(system, mm.System):
        raise ArgumentError("model", caller=_CALLER)
    n = system.getNumParticles()
    if atom_pairs is None:
        atom_pairs = []
    if any(max(pair) >= n for pair in atom_pairs):
        raise ArgumentError(
            "atom_pairs",
            caller=_CALLER,
            message="Use prepared atom indices within the model.",
        )
    if captures_outputs():
        record_selection(
            "requested_pairs",
            first_atom_indices=[i for i, j in atom_pairs],
            second_atom_indices=[j for i, j in atom_pairs],
        )
    report = dict(
        schema="molsysmt.non_bonded_pair_parameters@1",
        axis="prepared_atom_index",
        n_particles=n,
        n_requested=len(atom_pairs),
        pairs=None,
        excluded_pairs=None,
        exception_pairs=None,
        openmm_version=mm.__version__,
        system_sha256=system_sha256(system),
    )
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
    report.update(_classify(force, mapping, atom_pairs))
    return _finish(report)
