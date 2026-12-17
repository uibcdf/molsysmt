"""Check the AMBER solute against the dry endpoint and compile only the solvent from XML."""

from hashlib import sha256
from io import StringIO
from math import fsum
from pathlib import Path

from molsysmt._private.smonitor import ArgumentError, StructuralInconsistencyError

from ._amber_parameter_identity import topology_digest
from ._amber_parameter_inheritance import pair_key

XML = "amber14/tip3p.xml"
XML_SHA256 = "3f4b188dbcb6c02863230eaca231e927fb6bf3307ce947d8a50d0f46f6dd83d9"
TOLERANCE_E = 3e-6


def _require(condition, message, caller):
    if not condition:
        raise StructuralInconsistencyError(message, caller=caller)


def _forces(system, caller, *, dry):
    import openmm as mm

    allowed = {
        mm.HarmonicBondForce,
        mm.HarmonicAngleForce,
        mm.PeriodicTorsionForce,
        mm.NonbondedForce,
    }
    if dry:
        allowed.add(mm.GBSAOBCForce)
    forces = {type(f): f for f in system.getForces()}
    if (
        set(forces) != allowed
        or len(forces) != system.getNumForces()
        or any(system.isVirtualSite(i) for i in range(system.getNumParticles()))
    ):
        raise ArgumentError(
            "prepared_model",
            caller=caller,
            message="This profile requires standard AMBER bonded forces and one 12–6 NonbondedForce without virtual sites or custom terms.",
        )
    nb = forces[mm.NonbondedForce]
    _require(
        not (
            nb.getNumParticleParameterOffsets()
            or nb.getNumExceptionParameterOffsets()
            or nb.getNumGlobalParameters()
        ),
        "Unsupported nonbonded parameter offsets.",
        caller,
    )
    return forces


def neutralization(parent, requested, caller):
    import openmm as mm
    from openmm import unit

    try:
        nb = _forces(parent["system"], caller, dry=True)[mm.NonbondedForce]
    except ArgumentError as error:
        report = parent["report"]
        lj = report["lennard_jones"]
        error.extra["amber_rejection"] = dict(
            reason="unsupported_tabulated_lj"
            if lj["representation"] == "tabulated"
            else "unsupported_solute_forces",
            topology_sha256=report["topology_sha256"],
            lennard_jones=lj,
        )
        raise
    charge = fsum(
        nb.getParticleParameters(i)[0].value_in_unit(unit.elementary_charge)
        for i in range(nb.getNumParticles())
    )
    n = round(charge) if requested == "neutralize" else requested
    if n < 0 or abs(charge - n) > TOLERANCE_E:
        raise ArgumentError(
            "n_anions",
            caller=caller,
            message="Only neutral or positive solutes neutralizable with the requested chloride count within 3e-6 e are supported.",
        )
    return n, charge


def _check_solute(parent, system, hydrogen, caller):
    """Compare actual compiled terms before introducing any solvent interactions."""
    import openmm as mm

    original = _forces(parent, caller, dry=True)
    constrained = _forces(system, caller, dry=False)
    n = parent.getNumParticles()
    _require(
        system.getNumParticles() == n
        and all(
            system.getParticleMass(i) == parent.getParticleMass(i) for i in range(n)
        ),
        "Solute masses changed.",
        caller,
    )
    # The importer gives each force its own group. Preserve that assignment.
    for kind, force in constrained.items():
        force.setForceGroup(original[kind].getForceGroup())
    # OpenMM switches this unused property when compiling without GB. It
    # contributes neither to NoCutoff nor to PME. Keep the parent's value.
    constrained[mm.NonbondedForce].setReactionFieldDielectric(
        original[mm.NonbondedForce].getReactionFieldDielectric()
    )
    # Exact serialization compares every ordered quartet (including impropers),
    # periodicity, phase, exception and individual charge and LJ parameter.
    for kind in (mm.HarmonicAngleForce, mm.PeriodicTorsionForce, mm.NonbondedForce):
        _require(
            mm.XmlSerializer.serialize(original[kind])
            == mm.XmlSerializer.serialize(constrained[kind]),
            f"AMBER {kind.__name__} changed under HBonds.",
            caller,
        )
    reference = original[mm.HarmonicBondForce]
    observed = constrained[mm.HarmonicBondForce]
    lengths = {}
    row = 0
    for i in range(reference.getNumBonds()):
        term = reference.getBondParameters(i)
        a, b, length, _ = term
        if hydrogen[a] or hydrogen[b]:
            lengths[pair_key(a, b)] = length
        else:
            _require(
                row < observed.getNumBonds()
                and term == observed.getBondParameters(row),
                "A retained AMBER bond changed.",
                caller,
            )
            row += 1
    actual = {}
    for i in range(system.getNumConstraints()):
        a, b, length = system.getConstraintParameters(i)
        actual[pair_key(a, b)] = length
    _require(
        row == observed.getNumBonds()
        and len(actual) == system.getNumConstraints()
        and actual == lengths
        and row + len(actual) == reference.getNumBonds(),
        "HBonds constraints do not match the original bonds involving hydrogen.",
        caller,
    )
    nb = constrained[mm.NonbondedForce]
    return nb, dict(
        status="verified",
        n_particles=n,
        n_hydrogen_constraints=len(actual),
        n_retained_bonds=row,
        n_angles=constrained[mm.HarmonicAngleForce].getNumAngles(),
        n_ordered_torsions=constrained[mm.PeriodicTorsionForce].getNumTorsions(),
        n_exceptions=nb.getNumExceptions(),
    )


def _solvent_template(caller):
    """Use the verified OpenMM file for one isolated HOH and one chloride."""
    import openmm as mm
    from openmm import app

    content = (Path(app.__file__).parent / "data" / XML).read_bytes()
    _require(
        sha256(content).hexdigest() == XML_SHA256,
        "Unrecognized amber14/tip3p.xml parameter file.",
        caller,
    )
    top = app.Topology()
    chain = top.addChain()
    water = top.addResidue("HOH", chain)
    oxygen = top.addAtom("O", app.element.oxygen, water)
    for name in ("H1", "H2"):
        top.addBond(oxygen, top.addAtom(name, app.element.hydrogen, water))
    top.addAtom("CL", app.element.chlorine, top.addResidue("CL", chain))
    template = app.ForceField(StringIO(content.decode())).createSystem(
        top, removeCMMotion=False, rigidWater=True, constraints=app.HBonds
    )
    forces = {type(f): f for f in template.getForces()}
    _require(
        set(forces) == {mm.HarmonicBondForce, mm.HarmonicAngleForce, mm.NonbondedForce}
        and template.getNumForces() == 3
        and not forces[mm.HarmonicBondForce].getNumBonds()
        and not forces[mm.HarmonicAngleForce].getNumAngles(),
        "Unsupported solvent force terms.",
        caller,
    )
    nb = forces[mm.NonbondedForce]
    constraints = [
        template.getConstraintParameters(i) for i in range(template.getNumConstraints())
    ]
    exceptions = [nb.getExceptionParameters(i) for i in range(nb.getNumExceptions())]
    for rows in (constraints, exceptions):
        _require(
            len(rows) == 3
            and {pair_key(a, b) for a, b, *_ in rows} == {(0, 1), (0, 2), (1, 2)},
            "Rigid TIP3P needs three internal constraints and exclusions.",
            caller,
        )
    return (
        [(template.getParticleMass(i), nb.getParticleParameters(i)) for i in range(4)],
        constraints,
        exceptions,
    )


def compile_system(parent, box, n_waters, n_ions, cutoff, caller):
    """Recompile constrained dry terms, check them, then add the explicit environment."""
    from openmm import app, unit

    from molsysmt.basic import convert

    # Placement can separate this second read from verification of the dry parent.
    # Equal compiled parameters alone cannot establish equal prmtop bytes.
    path = parent["source_filename"]
    expected = parent["report"]["topology_sha256"]
    try:
        topology_digest(path, caller=caller, expected=expected)
        reader = convert(path, to_form="openmm.AmberPrmtopFile")
        hydrogen = [a.element == app.element.hydrogen for a in reader.topology.atoms()]
        system = reader.createSystem(
            nonbondedMethod=app.NoCutoff,
            constraints=app.HBonds,
            rigidWater=False,
            flexibleConstraints=False,
            removeCMMotion=False,
        )
        topology_digest(path, caller=caller, expected=expected)
    except OSError as cause:
        error = StructuralInconsistencyError(
            "The original AMBER topology became unavailable during solvation.",
            caller=caller,
        )
        error.extra["amber_rejection"] = dict(
            reason="unavailable_topology", expected_topology_sha256=expected
        )
        raise error from cause
    nb, inheritance = _check_solute(parent["system"], system, hydrogen, caller)
    particles, constraints, exceptions = _solvent_template(caller)
    start = system.getNumParticles()
    for w in range(n_waters):
        base = start + 3 * w
        for mass, params in particles[:3]:
            system.addParticle(mass)
            nb.addParticle(*params)
        for a, b, length in constraints:
            system.addConstraint(base + a, base + b, length)
        for a, b, *params in exceptions:
            nb.addException(base + a, base + b, *params)
    mass, params = particles[3]
    for _ in range(n_ions):
        system.addParticle(mass)
        nb.addParticle(*params)
    system.setDefaultPeriodicBoxVectors(*(box * unit.nanometer))
    nb.setNonbondedMethod(nb.PME)
    nb.setCutoffDistance(cutoff * unit.nanometer)
    nb.setEwaldErrorTolerance(5e-4)
    nb.setUseDispersionCorrection(True)
    nb.setUseSwitchingFunction(False)
    alpha, nx, ny, nz = nb.getPMEParameters()
    charge = fsum(
        nb.getParticleParameters(i)[0].value_in_unit(unit.elementary_charge)
        for i in range(nb.getNumParticles())
    )
    _require(
        abs(charge) <= TOLERANCE_E
        and nb.getNonbondedMethod() == nb.PME
        and system.usesPeriodicBoundaryConditions()
        and system.getNumParticles()
        == nb.getNumParticles()
        == start + 3 * n_waters + n_ions
        and nb.getNumExceptions() == inheritance["n_exceptions"] + 3 * n_waters
        and system.getNumConstraints()
        == inheritance["n_hydrogen_constraints"] + 3 * n_waters,
        "Periodic particle, exception, constraint or net charge mismatch.",
        caller,
    )
    effective = dict(
        nonbonded_method="PME",
        cutoff_nm=nb.getCutoffDistance().value_in_unit(unit.nanometer),
        ewald_error_tolerance=nb.getEwaldErrorTolerance(),
        pme_alpha_per_nm=alpha.value_in_unit(unit.nanometer**-1),
        pme_grid=[nx, ny, nz],
        pme_parameters="automatic_at_context_creation",
        dispersion_correction=nb.getUseDispersionCorrection(),
        switching=nb.getUseSwitchingFunction(),
        exceptions_use_pbc=nb.getExceptionsUsePeriodicBoundaryConditions(),
        remove_center_of_mass_motion=False,
        implicit_solvent=None,
        surface_model=None,
        constraints="HBonds",
        rigid_water=True,
        water_model="TIP3P",
        anion="Cl-",
        ion_parameters="Joung-Cheatham",
        parameter_file=XML,
        parameter_file_sha256=XML_SHA256,
        n_waters=n_waters,
        n_anions=n_ions,
        n_cations=0,
        ionic_strength_molar=0.0,
        n_constraints=system.getNumConstraints(),
        n_particles=system.getNumParticles(),
        net_charge_e=charge,
        neutrality_tolerance_e=TOLERANCE_E,
    )
    return system, inheritance, effective
