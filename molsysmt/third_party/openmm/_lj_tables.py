"""Inspect the two discrete type tables used by OpenMM 12-6 force generators."""

import numpy as np


def read_coefficients(force, axis, exception_pairs, *, include_c=False):
    """Read the two raw tables. The caller owns their energy expression and units."""
    from openmm import Discrete2DFunction

    names = {"acoef", "bcoef", "ccoef"} if include_c else {"acoef", "bcoef"}
    n = len(axis)
    if (
        force.getNumParticles() != n
        or force.getNumPerParticleParameters() != 1
        or force.getPerParticleParameterName(0) != "type"
        or force.getNumGlobalParameters()
        or force.getNumComputedValues()
        or force.getNumInteractionGroups()
        or force.getNumTabulatedFunctions() != len(names)
        or force.getNumExclusions() != len(exception_pairs)
    ):
        raise ValueError(
            "Expected one type per particle and the expected coefficient tables."
        )
    excluded = set()
    for i in range(force.getNumExclusions()):
        a, b = force.getExclusionParticles(i)
        if not (0 <= a < n and 0 <= b < n and a != b):
            raise ValueError("Invalid Lennard-Jones exclusion endpoints.")
        excluded.add(tuple(sorted((axis[a], axis[b]))))
    if excluded != exception_pairs:
        raise ValueError(
            "Lennard-Jones exclusions must match the standard force exceptions."
        )

    tables = {}
    for index in range(len(names)):
        name = force.getTabulatedFunctionName(index)
        function = force.getTabulatedFunction(index)
        if type(function) is not Discrete2DFunction:
            raise ValueError("Expected discrete 12-6 coefficient tables.")
        width, height, raw = function.getFunctionParameters()
        if width != height or not width:
            raise ValueError("Expected square 12-6 coefficient tables.")
        matrix = np.asarray(raw).reshape(width, width)
        if not np.isfinite(matrix).all() or not np.array_equal(matrix, matrix.T):
            raise ValueError("Expected finite, symmetric 12-6 coefficients.")
        tables[name] = matrix
    if tables.keys() != names or len({table.shape for table in tables.values()}) != 1:
        raise ValueError("The coefficient tables must share the same type axis.")

    types = np.empty(n, dtype=np.int64)
    for i in range(n):
        (index,) = force.getParticleParameters(i)
        if not 0 <= index < width or int(index) != index:
            raise ValueError("Invalid particle type in a 12-6 table.")
        types[i] = int(index)
    return types, tables["acoef"], tables["bcoef"]


def apply_lj_table(force, particles, exceptions):
    """Replace the ordinary LJ columns only for a fully recoverable XML force."""
    from molsysmt.molecular_mechanics._pair_parameters import (
        lorentz_berthelot_parameters,
    )

    if (
        "".join(force.getEnergyFunction().split())
        != "acoef(type1,type2)/r^12-bcoef(type1,type2)/r^6;"
        or force.getNonbondedMethod() != force.NoCutoff
        or force.getUseSwitchingFunction()
        or force.getUseLongRangeCorrection()
        or np.any(particles[:, 2] != 0)
    ):
        raise ValueError(
            "Require a single direct NoCutoff 12-6 table and zero standard particle epsilons."
        )
    pairs = {tuple(sorted(row[:2])) for row in exceptions}
    types, a, b = read_coefficients(force, range(len(particles)), pairs)
    sigma, epsilon = lorentz_berthelot_parameters(a, b)
    # Zero-energy types have no recoverable sigma. Retain the standard force's value.
    particles[:, 2] = epsilon[types]
    active = particles[:, 2] > 0
    particles[active, 1] = sigma[types[active]]
    return dict(
        n_types=len(sigma),
        n_inactive_types=int(np.count_nonzero(epsilon == 0)),
        inactive_sigma="nonbonded_force",
    )
