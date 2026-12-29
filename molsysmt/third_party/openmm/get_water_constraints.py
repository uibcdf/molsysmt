"""Inspect intrawater distances and explicit harmonic angles on a supplied axis."""

from collections import Counter, defaultdict
from math import isfinite

from depdigest import dep_digest

from molsysmt._private.argdigest import arg_digest
from molsysmt._private.engine_constraints import openmm_constraints
from molsysmt._private.mechanical_identity import json_sha256
from molsysmt._private.smonitor import ArgumentError, StructuralInconsistencyError
from molsysmt._recorda import record_execution, recorded_call

from ._system_identity import system_sha256

_CALLER = "molsysmt.third_party.openmm.get_water_constraints"


def _water_axis(system, topology):
    """Preserve group positions and order the real particles as oxygen, H, H."""
    from molsysmt.element.group.water import is_water

    if topology.getNumAtoms() != system.getNumParticles():
        raise StructuralInconsistencyError(
            reason="The OpenMM topology and System must have the same particle count.",
            caller=_CALLER,
        )
    groups = []
    for residue in topology.residues():
        atoms = list(residue.atoms())
        oxygen = []
        hydrogen = []
        extras = []
        for atom in atoms:
            number = getattr(atom.element, "atomic_number", None)
            if number == 8:
                oxygen.append(atom.index)
            elif number == 1:
                hydrogen.append(atom.index)
            else:
                extras.append(atom)
        declared = is_water(residue.name)
        triplet = len(oxygen) == 1 and len(hydrogen) == 2
        if not declared and not (triplet and all(a.element is None for a in extras)):
            continue
        row = dict(
            group_index=residue.index,
            group_name=residue.name,
            particle_indices=[a.index for a in atoms],
        )
        if not declared:
            row["reason"] = "unrecognized_water_name"
        elif not triplet or any(
            a.element is not None or not system.isVirtualSite(a.index) for a in extras
        ):
            row["reason"] = "unsupported_water_composition"
        elif any(system.isVirtualSite(i) for i in oxygen + hydrogen):
            row["reason"] = "virtual_oxygen_or_hydrogen"
        else:
            row["ohh_particle_indices"] = oxygen + sorted(hydrogen)
        groups.append(row)
    return groups


def _terms(system, triplets):
    """Visit each force once. Treat reversed endpoints as the same pair."""
    import openmm as mm
    from openmm import unit

    pairs = {
        tuple(sorted(pair)) for o, a, b in triplets for pair in ((o, a), (o, b), (a, b))
    }
    distances = {}
    for index in range(system.getNumConstraints()):
        i, j, length = system.getConstraintParameters(index)
        key = tuple(sorted((i, j)))
        if key not in pairs:
            continue
        value = length.value_in_unit(unit.nanometer)
        if key in distances or not isfinite(value) or value <= 0:
            raise StructuralInconsistencyError(
                reason="A water distance constraint is duplicated or invalid.",
                caller=_CALLER,
            )
        distances[key] = value

    angles = defaultdict(list)
    unassessed = set()
    for force_index, force in enumerate(system.getForces()):
        if not isinstance(force, mm.HarmonicAngleForce):
            if isinstance(
                force,
                (mm.CustomAngleForce, mm.CustomCompoundBondForce, mm.CustomCVForce),
            ):
                unassessed.add(type(force).__name__)
            continue
        for index in range(force.getNumAngles()):
            i, j, k, theta, amplitude = force.getAngleParameters(index)
            key = (j, min(i, k), max(i, k))
            if key not in triplets:
                continue
            angle = theta.value_in_unit(unit.radian)
            spring = amplitude.value_in_unit(unit.kilojoule_per_mole / unit.radian**2)
            if not isfinite(angle) or not isfinite(spring) or spring < 0:
                raise StructuralInconsistencyError(
                    reason="A water harmonic angle has invalid parameters.",
                    caller=_CALLER,
                )
            angles[key].append(
                dict(
                    force_index=force_index,
                    term_index=index,
                    angle_rad=angle,
                    k_kj_mol_rad2=spring,
                )
            )
    return distances, angles, sorted(unassessed)


def _inspect_groups(groups, distances, angles, unassessed):
    for row in groups:
        if "reason" in row:
            row.update(distance_class="unknown", angle_class="unknown")
            continue
        o, a, b = row["ohh_particle_indices"]
        oh = [distances.get(tuple(sorted((o, h)))) for h in (a, b)]
        hh = distances.get((a, b))
        if None not in oh:
            pattern = "three_distances" if hh is not None else "two_oh"
        elif oh == [None, None] and hh is None:
            pattern = "none"
        else:
            pattern = "other"
        terms = angles.get((o, a, b), [])
        angle = "unknown" if unassessed else "absent"
        if any(term["k_kj_mol_rad2"] > 0 for term in terms):
            angle = "harmonic"
        elif terms and not unassessed:
            angle = "zero_strength"
        row.update(
            distance_class=pattern,
            oh_nm=oh,
            hh_nm=hh,
            angle_class=angle,
            harmonic_angles=terms,
        )


def _summary(groups, name):
    counts = Counter(row[name] for row in groups)
    if len(counts) > 1:
        return "mixed", dict(counts)
    return next(iter(counts), "unknown"), dict(counts)


def _examples(groups):
    """Keep one bounded observation per pair of effective classes in Recorda."""
    seen = set()
    examples = []
    for row in groups:
        key = (row["distance_class"], row["angle_class"])
        if key in seen:
            continue
        seen.add(key)
        terms = row.get("harmonic_angles", [])
        examples.append(
            dict(
                group_index=row["group_index"],
                distance_class=key[0],
                angle_class=key[1],
                reason=row.get("reason"),
                oh_nm=row.get("oh_nm"),
                hh_nm=row.get("hh_nm"),
                n_harmonic_angles=len(terms),
                harmonic_angle=next((t for t in terms if t["k_kj_mol_rad2"] > 0), None),
            )
        )
    return examples


@recorded_call(_CALLER, "molecular_mechanics")
@arg_digest()
@dep_digest("openmm")
def get_water_constraints(
    molecular_system,
    topology,
    *,
    constraints=None,
    rigid_water=None,
    return_recorda=False,
    skip_digestion=False,
):
    """Inspecting water distance constraints and harmonic angles in an OpenMM System.

    Parameters
    ----------
    molecular_system : openmm.System
        Already parameterized System. No Context or coordinates are required.
    topology : openmm.app.Topology
        Caller-supplied topology in exactly the same particle order, including
        virtual sites. A matching particle count alone cannot prove this pairing.
    constraints : str or None, default=None
        Reported construction request ('hbonds', 'all bonds', 'h angles' or
        'none'). None means the request is unknown.
    rigid_water : bool or None, default=None
        Reported rigidWater request. None means unknown. Neither request
        changes the measured classifications.
    return_recorda : bool, default=False
        Return the report and its Recorda operation view.
    skip_digestion : bool, default=False
        Skip argument digestion only for already validated inputs.

    Returns
    -------
    dict or tuple
        Report containing the declared request, effective counts and a row per
        water candidate in topology order, optionally paired with a Recorda
        view. Particle and group indices are zero-based. Distances are in nm,
        angles in radians and force constants in kJ/(mol rad²).

    Raises
    ------
    ArgumentError
        If the inputs or declared controls have unsupported types.
    ArgumentChoiceError
        If the reported constraint policy is unknown.
    StructuralInconsistencyError
        If axis lengths differ or the inspected parameters are invalid.

    Notes
    -----
    Only direct distance constraints and HarmonicAngleForce terms are
    measured. Other interactions can still affect the angle. A custom angle,
    compound bond or collective variable prevents a claim of angular absence.
    No water model, simulation time step or unreported request is inferred.

    See Also
    --------
    molsysmt.molecular_mechanics.get_model_recipe
        Inspect global model settings and total constraints.

    Examples
    --------
    >>> import molsysmt as msm
    >>> from openmm import System, app
    >>> result = msm.third_party.openmm.get_water_constraints(System(), app.Topology())
    >>> result["status"], result["effective"]["n_groups"]
    ('unevaluated', 0)

    .. admonition:: User guide

       See :ref:`Tutorial_Get_water_constraints` for a comparison of water models.

    .. versionadded:: Unreleased
    """
    import openmm as mm
    from openmm import app

    if not isinstance(molecular_system, mm.System):
        raise ArgumentError("molecular_system", caller=_CALLER)
    if not isinstance(topology, app.Topology):
        raise ArgumentError("topology", caller=_CALLER)
    if constraints is not None:
        openmm_constraints(constraints, caller=_CALLER)
    groups = _water_axis(molecular_system, topology)
    triplets = {
        tuple(row["ohh_particle_indices"])
        for row in groups
        if "ohh_particle_indices" in row
    }
    distances, angles, unassessed = _terms(molecular_system, triplets)
    _inspect_groups(groups, distances, angles, unassessed)
    pattern, distance_counts = _summary(groups, "distance_class")
    angle, angle_counts = _summary(groups, "angle_class")
    status = "evaluated"
    if not triplets:
        status = "unevaluated"
    elif len(groups) != len(triplets) or unassessed:
        status = "partial"
    report = dict(
        schema="molsysmt.openmm_water_constraints@1",
        status=status,
        openmm_version=mm.__version__,
        system_sha256=system_sha256(molecular_system),
        groups_sha256=json_sha256(groups),
        pairing="caller_supplied_particle_order",
        requested=dict(rigid_water=rigid_water, constraints=constraints),
        effective=dict(
            n_particles=molecular_system.getNumParticles(),
            n_constraints=molecular_system.getNumConstraints(),
            n_groups=len(groups),
            n_assessed_groups=len(triplets),
            n_water_constraints=len(distances),
            distance_class=pattern,
            distance_counts=distance_counts,
            angle_class=angle,
            angle_counts=angle_counts,
            unassessed_force_types=unassessed,
        ),
    )
    record_execution("water_constraints", **report, examples=_examples(groups))
    return dict(report, groups=groups)
