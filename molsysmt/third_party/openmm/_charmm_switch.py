"""Apply CHARMM force switching to the regular and special XML Lennard-Jones terms."""

from math import isfinite

import numpy as np

from molsysmt import pyunitwizard as puw
from molsysmt._private.smonitor import ArgumentError, StructuralInconsistencyError

from ._particle_axis import CALLER


def _length(quantity, name):
    if quantity is not None:
        value = np.asanyarray(puw.get_value(quantity, to_unit="nm"))
        if value.ndim == 0 and value.dtype.kind in "fiu" and not np.ma.is_masked(value):
            length = float(value)
            if isfinite(length) and length > 0:
                return length
    raise ArgumentError(
        name,
        caller=CALLER,
        message=f"Supply {name} as a finite positive scalar length.",
    )


def switch_interval(
    profile,
    onset,
    cutoff,
    *,
    forcefield,
    water_model,
    method,
    implicit_solvent,
    parameter_files,
):
    if profile is None:
        if onset is not None:
            raise ArgumentError(
                "switch_distance",
                caller=CALLER,
                message="A switch_distance requires lennard_jones_switch='charmm_force'.",
            )
        return None
    if (
        profile != "charmm_force"
        or forcefield != "CHARMM36"
        or water_model != "TIP3P"
        or method != "PME"
        or implicit_solvent is not None
        or parameter_files
    ):
        raise ArgumentError(
            "lennard_jones_switch",
            caller=CALLER,
            message="CHARMM force switching requires CHARMM36, TIP3P, PME and no extra parameter files or implicit solvent.",
        )
    start = _length(onset, "switch_distance")
    stop = _length(cutoff, "cutoff_distance")
    if start >= stop:
        raise ArgumentError(
            "switch_distance",
            caller=CALLER,
            message="The switch_distance must be shorter than cutoff_distance.",
        )
    return start, stop


def _expression(start, stop, repulsive, attractive):
    # Each inverse power r^(-2n) has a constant inner shift and an outer
    # squared difference. Both value and first derivative match at onset.
    pieces = []
    for n in (6, 3):
        try:
            shift = (start * stop) ** (-n)
            end = stop ** (-n)
            scale = 1.0 / (1.0 - (start / stop) ** n)
            if not all(isfinite(v) and v > 0 for v in (shift, end, scale)):
                raise ValueError
        except (ArithmeticError, ValueError) as error:
            raise ArgumentError(
                "switch_distance",
                caller=CALLER,
                message="The switch interval cannot be represented in nm.",
            ) from error
        pieces.append(
            f"v{n}=select(step(r-{start!r}),{scale!r}*max(0,u{n}-{end!r})^2,u{n}^2-{shift!r})"
        )
    return ";".join(
        [f"({repulsive})*v6-({attractive})*v3", *pieces, "u6=u3^2", "u3=1/r^3"]
    )


def _require(ok, reason):
    if not ok:
        raise StructuralInconsistencyError(
            reason=f"Unsupported CHARMM force layout. {reason}", caller=CALLER
        )


def apply_force_switch(system, interval):
    """Check the supported OpenMM XML layout before editing the new System."""
    import openmm as mm
    from openmm import unit

    start, stop = interval
    forces = system.getForces()
    standard = [f for f in forces if isinstance(f, mm.NonbondedForce)]
    regular = [f for f in forces if isinstance(f, mm.CustomNonbondedForce)]
    special = [f for f in forces if isinstance(f, mm.CustomBondForce)]
    _require(
        len(standard) == len(regular) == 1 and len(special) <= 1,
        "Expected one PME force, one tabulated Lennard-Jones force and at most one special pair force.",
    )
    charges, lj = standard[0], regular[0]
    _require(
        charges.getNonbondedMethod() == mm.NonbondedForce.PME
        and lj.getNonbondedMethod() == mm.CustomNonbondedForce.CutoffPeriodic
        and all(
            f.getCutoffDistance().value_in_unit(unit.nanometer) == stop
            and not f.getUseSwitchingFunction()
            for f in (charges, lj)
        )
        and not charges.getUseDispersionCorrection()
        and not lj.getUseLongRangeCorrection(),
        "Check PME, periodic cutoff, potential switching and long-range corrections.",
    )
    _require(
        lj.getName() == "LennardJones"
        and "".join(lj.getEnergyFunction().split()).rstrip(";")
        == "acoef(type1,type2)/r^12-bcoef(type1,type2)/r^6"
        and lj.getNumParticles()
        == charges.getNumParticles()
        == system.getNumParticles()
        and lj.getNumPerParticleParameters() == 1
        and lj.getPerParticleParameterName(0) == "type"
        and lj.getNumInteractionGroups() == 0
        and [
            lj.getTabulatedFunctionName(i) for i in range(lj.getNumTabulatedFunctions())
        ]
        == ["acoef", "bcoef"]
        and all(
            isinstance(lj.getTabulatedFunction(i), mm.Discrete2DFunction)
            for i in range(2)
        ),
        "Expected the CHARMM type-pair coefficient tables.",
    )
    _require(
        charges.getNumParticleParameterOffsets()
        == charges.getNumExceptionParameterOffsets()
        == 0
        and all(
            charges.getParticleParameters(i)[2].value_in_unit(unit.kilojoule_per_mole)
            == 0
            for i in range(charges.getNumParticles())
        ),
        "The standard force must contain only electrostatic interactions.",
    )
    excluded = {
        tuple(sorted(lj.getExclusionParticles(i))) for i in range(lj.getNumExclusions())
    }
    _require(
        len(excluded) == lj.getNumExclusions() == charges.getNumExceptions(),
        "Exclusion counts differ.",
    )
    for i in range(charges.getNumExceptions()):
        a, b, _, _, epsilon = charges.getExceptionParameters(i)
        _require(
            (min(a, b), max(a, b)) in excluded
            and epsilon.value_in_unit(unit.kilojoule_per_mole) == 0,
            "An electrostatic exception conflicts with the Lennard-Jones exclusions.",
        )
    if special:
        bond = special[0]
        _require(
            bond.getName() == "LennardJones14"
            and "".join(bond.getEnergyFunction().split())
            == "4*epsilon*((sigma/r)^12-(sigma/r)^6)"
            and [
                bond.getPerBondParameterName(i)
                for i in range(bond.getNumPerBondParameters())
            ]
            == ["sigma", "epsilon"],
            "Expected the CHARMM Lennard-Jones 1-4 term.",
        )
        for i in range(bond.getNumBonds()):
            a, b, _ = bond.getBondParameters(i)
            key = (min(a, b), max(a, b))
            _require(
                key in excluded,
                "A special pair is duplicated or missing from the regular exclusions.",
            )
            excluded.remove(key)

    # Reuse the original coefficient tables (including NBFIX) and sigma/epsilon
    # overrides. Embed distances to prevent a Context from overriding the recipe.
    lj.setEnergyFunction(
        _expression(start, stop, "acoef(type1,type2)", "bcoef(type1,type2)")
    )
    if special:
        bond.setEnergyFunction(
            _expression(start, stop, "4*epsilon*sigma^12", "4*epsilon*sigma^6")
        )
    return dict(
        method="charmm_force",
        switch_distance_nm=start,
        cutoff_distance_nm=stop,
        potential="shifted_inner_squared_inverse_power_outer",
        dispersion_correction=charges.getUseDispersionCorrection(),
        long_range_correction=lj.getUseLongRangeCorrection(),
        regular_force=lj.getName(),
        n_exclusions=lj.getNumExclusions(),
        coefficient_tables=["acoef", "bcoef"],
        special_force=bond.getName() if special else None,
        n_special_pairs=bond.getNumBonds() if special else 0,
        special_pairs_periodic=bond.usesPeriodicBoundaryConditions()
        if special
        else None,
    )
