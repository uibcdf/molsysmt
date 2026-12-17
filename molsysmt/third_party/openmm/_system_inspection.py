"""Inspect OpenMM models without constructing a Context or reading a State."""


def includes_live_context(form):
    """Identify caller-owned engine states, including components of a composite."""
    forms = [form] if isinstance(form, str) else form
    return bool({"openmm.Context", "openmm.Simulation"}.intersection(forms))


def live_context(source, form):
    """Resolve only a direct input. A composite still requires conversion."""
    if form == "openmm.Context":
        return source
    if form == "openmm.Simulation":
        return source.context
    return None


def supplied_system(source, form):
    """Return the parameterized System of a direct engine input, if present."""
    if form == "openmm.System":
        return source
    context = live_context(source, form)
    return context.getSystem() if context is not None else None


def mobility(system):
    """Count independent particles and constraints involving mobile endpoints."""
    from openmm import CMMotionRemover, unit

    mobile = []
    virtual = 0
    for i in range(system.getNumParticles()):
        site = system.isVirtualSite(i)
        virtual += int(site)
        mobile.append(
            not site and system.getParticleMass(i).value_in_unit(unit.dalton) > 0
        )
    constrained = 0
    for i in range(system.getNumConstraints()):
        a, b, _ = system.getConstraintParameters(i)
        constrained += int(mobile[a] or mobile[b])
    return dict(
        n_particles=len(mobile),
        n_mobile=sum(mobile),
        n_virtual_sites=virtual,
        n_constraints=system.getNumConstraints(),
        n_mobile_constraints=constrained,
        removes_center_of_mass=any(
            isinstance(f, CMMotionRemover) for f in system.getForces()
        ),
    )


def nonbonded_settings_nm(forces):
    """Project inspected settings into portable numbers without editing the recipe."""
    from molsysmt import pyunitwizard as puw

    entries = []
    for force in forces:
        settings = force.copy()
        for name in ("cutoff_distance", "switch_distance"):
            value = settings.pop(name)
            settings[name + "_nm"] = (
                None if value is None else float(puw.get_value(value, to_unit="nm"))
            )
        entries.append(settings)
    return entries


def recorded_settings(effective):
    """Bound the shared model summary for Recorda, with lengths in nm."""
    forces = effective["nonbonded"]
    return dict(
        n_particles=effective["n_particles"],
        n_constraints=effective["n_constraints"],
        periodic=effective["periodic"],
        n_nonbonded_forces=len(forces),
        nonbonded=nonbonded_settings_nm(forces[:8]),
        n_omitted_nonbonded_forces=max(0, len(forces) - 8),
    )


def inspect_system(system):
    import numpy as np
    import openmm

    from molsysmt import pyunitwizard as puw

    methods = {
        openmm.NonbondedForce.NoCutoff: "no_cutoff",
        openmm.NonbondedForce.CutoffNonPeriodic: "cutoff_nonperiodic",
        openmm.NonbondedForce.CutoffPeriodic: "cutoff_periodic",
        openmm.NonbondedForce.Ewald: "ewald",
        openmm.NonbondedForce.PME: "particle_mesh_ewald",
        openmm.NonbondedForce.LJPME: "lennard_jones_particle_mesh_ewald",
    }

    def length(value):
        return puw.standardize(puw.quantity(puw.get_value(value, to_unit="nm"), "nm"))

    nonbonded = []
    force_types = []
    for force in system.getForces():
        force_types.append(type(force).__name__)
        if isinstance(force, openmm.NonbondedForce):
            method = methods[force.getNonbondedMethod()]
            switched = force.getUseSwitchingFunction()
            nonbonded.append(
                dict(
                    method=method,
                    cutoff_distance=None
                    if method == "no_cutoff"
                    else length(force.getCutoffDistance()),
                    switching_enabled=switched,
                    switch_distance=length(force.getSwitchingDistance())
                    if switched
                    else None,
                    dispersion_correction=force.getUseDispersionCorrection(),
                    ewald_error_tolerance=force.getEwaldErrorTolerance(),
                    reaction_field_dielectric=force.getReactionFieldDielectric(),
                )
            )
    periodic = system.usesPeriodicBoundaryConditions()
    box = None
    if periodic:
        from openmm import unit

        box = puw.standardize(
            puw.quantity(
                np.asarray(
                    [
                        row.value_in_unit(unit.nanometer)
                        for row in system.getDefaultPeriodicBoxVectors()
                    ]
                ),
                "nm",
            )
        )
    return dict(
        n_particles=system.getNumParticles(),
        n_constraints=system.getNumConstraints(),
        periodic=periodic,
        default_box=box,
        nonbonded=nonbonded,
        provider_force_types=force_types,
    )
