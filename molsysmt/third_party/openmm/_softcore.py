"""Transform ordinary direct-space interactions in a private OpenMM System."""

from math import comb, pi

import numpy as np

from molsysmt._private.smonitor import ArgumentError

BUILDER = "molsysmt.third_party.openmm.build_softcore_system"
SETTER = "molsysmt.third_party.openmm.set_softcore_coupling"
STERIC = "msm_cross_sterics"
CHARGE = "msm_cross_electrostatics"


def _reject(message):
    raise ArgumentError("prepared_model", caller=BUILDER, message=message)


def _ordinary(system):
    import openmm as mm

    from .forces.set_restraint_scale import _global_names

    found = []
    allowed = (
        mm.HarmonicBondForce,
        mm.HarmonicAngleForce,
        mm.PeriodicTorsionForce,
        mm.RBTorsionForce,
        mm.CMAPTorsionForce,
        mm.CMMotionRemover,
        mm.CustomExternalForce,
        mm.CustomTorsionForce,
        mm.CustomAngleForce,
    )
    for i, force in enumerate(system.getForces()):
        if {STERIC, CHARGE}.intersection(_global_names(force)):
            _reject("The model already uses a coupling parameter.")
        if isinstance(force, mm.NonbondedForce):
            found.append((i, force))
        elif not isinstance(force, allowed):
            _reject(
                f"Unsupported companion force {type(force).__name__}. Custom pair overrides are outside the direct-space profile."
            )
    if len(found) != 1:
        _reject("Coupling requires exactly one NonbondedForce.")
    index, nb = found[0]
    if nb.getNonbondedMethod() not in (
        nb.NoCutoff,
        nb.CutoffNonPeriodic,
        nb.CutoffPeriodic,
    ):
        _reject(
            "Reciprocal methods including PME, Ewald and LJPME require separate cross terms."
        )
    if (
        nb.getUseSwitchingFunction()
        or nb.getNumGlobalParameters()
        or nb.getNumParticleParameterOffsets()
        or nb.getNumExceptionParameterOffsets()
        or not nb.getIncludeDirectSpace()
    ):
        _reject(
            "Only unswitched direct interactions without parameter offsets are supported."
        )
    if (
        nb.getNonbondedMethod() == nb.CutoffPeriodic
        and nb.getUseDispersionCorrection()
        and not hasattr(mm, "CustomVolumeForce")
    ):
        _reject("Periodic dispersion requires OpenMM CustomVolumeForce.")
    return index, nb


def _dispersion(sigma, epsilon, labels, cutoff):
    """Split OpenMM's unswitched tail, including its self terms, in linear space.

    The provider averages the mixed coefficients over N(N+1)/2 unordered
    pairs. Expand the arithmetic sigma mix before summing. Only A by B
    contributes to the scaled part, so the diagonal stays entirely fixed.
    """
    n = len(sigma)
    x = sigma / 2
    weight = np.sqrt(epsilon)

    def moments(keep):
        v = x[keep]
        w = weight[keep]
        return [float(w @ (v**k)) for k in range(13)]

    def combine(a, b, k):
        return sum(comb(k, j) * a[j] * b[k - j] for j in range(k + 1))

    all_sites = moments(slice(None))
    a, b = moments(labels == 1), moments(labels == 2)
    total, cross = 0.0, 0.0
    for k, coefficient in ((12, 1 / (9 * cutoff**9)), (6, -1 / (3 * cutoff**3))):
        diagonal = float(epsilon @ (sigma**k))
        total += coefficient * (combine(all_sites, all_sites, k) + diagonal) / 2
        cross += coefficient * combine(a, b, k)
    prefactor = 16 * pi * n / (n + 1)
    return prefactor * (total - cross), prefactor * cross


def _ordinary_expression(cutoff, dielectric):
    from molsysmt.molecular_mechanics._non_bonded_sum import _COULOMB

    # The cutoff shift tracks the softened Coulomb radius, giving zero at rc.
    phi = "1/sqrt(r^2+shift)"
    if cutoff is not None:
        k = (dielectric - 1) / ((2 * dielectric + 1) * cutoff**3)
        phi += f"-1/sqrt({cutoff**2!r}+shift)+({k!r})*(r^2-{cutoff**2!r})"
    return (
        f"4*lj*sqrt(eps1*eps2)*z*(z-1)+{float(_COULOMB)!r}*el*q1*q2*({phi});"
        "z=s6/(r^6+0.5*(1-lj)^2*max(s6,1e-12));"
        "s6=(0.5*(sig1+sig2))^6;"
        "shift=0.01*(1-el)^2;"
        f"lj=1+cross*({STERIC}-1);el=1+cross*({CHARGE}-1);"
        "cross=a1*b2+a2*b1"
    )


def _particle_values(charge, sigma, epsilon, charge_unit):
    from openmm import unit

    values = (
        charge.value_in_unit(charge_unit),
        sigma.value_in_unit(unit.nanometer),
        epsilon.value_in_unit(unit.kilojoules_per_mole),
    )
    if not np.isfinite(values).all() or min(values[1:]) < 0:
        _reject(
            "Expected finite charges and nonnegative finite Lennard-Jones parameters."
        )
    return values


def transformed_system(system, labels):
    """Keep unrelated forces intact and retain all exception pairs at full strength."""
    import openmm as mm
    from openmm import unit

    from molsysmt.molecular_mechanics._non_bonded_sum import _COULOMB

    index, nb = _ordinary(system)
    method = nb.getNonbondedMethod()
    periodic = method == nb.CutoffPeriodic
    cutoff = (
        None
        if method == nb.NoCutoff
        else nb.getCutoffDistance().value_in_unit(unit.nanometer)
    )
    dielectric = None if cutoff is None else float(nb.getReactionFieldDielectric())
    if cutoff is not None and (
        not np.isfinite([cutoff, dielectric]).all() or cutoff <= 0 or dielectric <= 0
    ):
        _reject("The reaction field requires a positive cutoff and dielectric.")
    group = nb.getForceGroup()
    ordinary = mm.CustomNonbondedForce(_ordinary_expression(cutoff, dielectric))
    ordinary.setName("MolSysMT soft-core direct interactions")
    ordinary.setNonbondedMethod(
        {
            nb.NoCutoff: ordinary.NoCutoff,
            nb.CutoffPeriodic: ordinary.CutoffPeriodic,
            nb.CutoffNonPeriodic: ordinary.CutoffNonPeriodic,
        }[method]
    )
    if cutoff is not None:
        ordinary.setCutoffDistance(nb.getCutoffDistance())
    ordinary.addGlobalParameter(STERIC, 1.0)
    ordinary.addGlobalParameter(CHARGE, 1.0)
    for field in ("q", "sig", "eps", "a", "b"):
        ordinary.addPerParticleParameter(field)
    parameters = np.empty((len(labels), 3))
    for i, role in enumerate(labels):
        parameters[i] = _particle_values(
            *nb.getParticleParameters(i), unit.elementary_charge
        )
        ordinary.addParticle([*parameters[i], float(role == 1), float(role == 2)])
    fixed = mm.CustomBondForce(f"{float(_COULOMB)!r}*qq/r+4*eps*u*(u-1);u=(sig/r)^6")
    fixed.setName("MolSysMT unchanged nonbonded exceptions")
    fixed.setUsesPeriodicBoundaryConditions(
        periodic and nb.getExceptionsUsePeriodicBoundaryConditions()
    )
    for field in ("qq", "sig", "eps"):
        fixed.addPerBondParameter(field)
    cross_exceptions = 0
    for i in range(nb.getNumExceptions()):
        a, b, *raw = nb.getExceptionParameters(i)
        values = _particle_values(*raw, unit.elementary_charge**2)
        ordinary.addExclusion(a, b)
        if labels[a] * labels[b] == 2:
            cross_exceptions += 1
        if values[0] != 0 or values[2] != 0:
            fixed.addBond(a, b, values)
    forces = [ordinary, fixed]
    tail = periodic and nb.getUseDispersionCorrection()
    if tail:
        constant, variable = _dispersion(
            parameters[:, 1], parameters[:, 2], labels, cutoff
        )
        volume = mm.CustomVolumeForce(f"(({constant!r})+{STERIC}*({variable!r}))/v")
        volume.setName("MolSysMT partitioned dispersion correction")
        volume.addGlobalParameter(STERIC, 1.0)
        forces.append(volume)
    # Clone only after validating the whole profile. Never remove a force from the source.
    copy = mm.XmlSerializer.clone(system)
    copy.removeForce(index)
    indices = []
    for force in forces:
        force.setForceGroup(group)
        indices.append(copy.addForce(force))
    return copy, dict(
        non_bonded_method={
            nb.NoCutoff: "NoCutoff",
            nb.CutoffPeriodic: "CutoffPeriodic",
            nb.CutoffNonPeriodic: "CutoffNonPeriodic",
        }[method],
        force_group=group,
        force_indices=indices,
        cutoff_nm=cutoff,
        reaction_field_dielectric=dielectric,
        dispersion="split_by_volume" if tail else "off",
        exceptions="unchanged",
        n_exceptions=nb.getNumExceptions(),
        n_excluded=nb.getNumExceptions() - fixed.getNumBonds(),
        n_modified=fixed.getNumBonds(),
        n_cross_exceptions=cross_exceptions,
        exception_pbc=fixed.usesPeriodicBoundaryConditions(),
        alpha=0.5,
        sigma6_floor_nm6=1e-12,
        electrostatic_shift_nm2=0.01,
    )
