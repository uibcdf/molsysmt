"""Compare OpenMM's compiled AMBER 12–6 terms with the parsed prmtop."""

import numpy as np

from molsysmt.form.file_prmtop._lj import check_mixing, check_tabulated, read_table

_AMBER_12_6 = "(a/r6)^2-b/r6;r6=r^6;a=acoef(type1,type2);b=bcoef(type1,type2);"
_AMBER_12_6_4 = "(a/r6)^2-b/r6-c/r^4;r6=r^6;a=acoef(type1,type2);b=bcoef(type1,type2);c=ccoef(type1,type2);"
_AMBER_4 = "-c/r^4;c=ccoef(type1,type2)"


def _source(reader, n_atoms):
    """Confine access to OpenMM's internal AMBER loader to this boundary."""
    loader = reader._prmtop
    data = loader._raw_data
    table = read_table(
        data, loader.getNumTypes(), n_atoms, int(loader._getPointerValue("NPHB"))
    )
    formats = tuple(loader._getFormat(f"LENNARD_JONES_{key}COEF")[0] for key in "AB")
    return table, formats, "LENNARD_JONES_CCOEF" in data


def _tabulated(force, standard, types, a, b, include_c):
    from openmm import unit

    from .._lj_tables import read_coefficients

    pairs = {
        tuple(sorted(standard.getExceptionParameters(i)[:2]))
        for i in range(standard.getNumExceptions())
    }
    indices, root_a, raw_b = read_coefficients(
        force, range(len(types)), pairs, include_c=include_c
    )
    if not np.array_equal(indices, types):
        raise ValueError("OpenMM changed AMBER particle type assignments.")
    energy = unit.kilocalorie_per_mole.conversion_factor_to(unit.kilojoule_per_mole)
    length = unit.angstrom.conversion_factor_to(unit.nanometer)
    # OpenMM squares a/r^6. The first table therefore contains sqrt(A).
    return check_tabulated(
        a, b, root_a**2 / (energy * length**12), raw_b / (energy * length**6)
    )


def check_lj(reader, nonbonded, n_atoms):
    """Verify the compiled A and B coefficients, including exact zero pairs."""
    import openmm
    from openmm import unit

    (types, a, b, counts), formats, include_c = _source(reader, n_atoms)
    (standard,) = [f for f in nonbonded if isinstance(f, openmm.NonbondedForce)]
    custom = [f for f in nonbonded if isinstance(f, openmm.CustomNonbondedForce)]
    if standard.getNumParticles() != n_atoms or len(custom) > 1:
        raise ValueError("Unexpected OpenMM AMBER nonbonded forces.")
    particles = np.empty((n_atoms, 2))
    for i in range(n_atoms):
        _, size, depth = standard.getParticleParameters(i)
        particles[i] = (
            size.value_in_unit(unit.angstrom),
            depth.value_in_unit(unit.kilocalorie_per_mole),
        )

    expression = "".join(custom[0].getEnergyFunction().split()) if custom else ""
    if expression == (_AMBER_4 if include_c else ""):
        by_type = np.zeros((len(a), 2))
        by_type[types] = particles
        if not np.array_equal(by_type[types], particles):
            raise ValueError("Inconsistent particle parameters for one AMBER type.")
        comparison = check_mixing(a, b, *by_type.T, *formats)
    elif (
        expression == (_AMBER_12_6_4 if include_c else _AMBER_12_6)
        and not particles[:, 1].any()
    ):
        comparison = _tabulated(custom[0], standard, types, a, b, include_c)
    else:
        raise ValueError(
            "Unexpected OpenMM AMBER Lennard-Jones expression or particle depths."
        )
    return {**counts, **comparison}
