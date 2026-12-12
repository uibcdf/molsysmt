from depdigest import dep_digest

from molsysmt._private.argdigest import arg_digest


@arg_digest(form="openmm.Topology")
@dep_digest("openmm")
def to_openmm_System(
    item,
    atom_indices="all",
    forcefield="AMBER14",
    water_model=None,
    implicit_solvent=None,
    non_bonded_method=None,
    constraints="hbonds",
    switch_distance=None,
    dispersion_correction=None,
    ewald_error_tolerance=None,
    skip_digestion=False,
):
    """
    Converting from openmm.Topology to openmm.System.


    Parameters
    ----------
    item : molecular system
        Argument item.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Atom indices (0-based) to include.
    forcefield : str, default='AMBER14'
        Force field parameter identifier or name.
    water_model : str, default=None
        Water model parameter identifier (e.g., 'TIP3P').
    implicit_solvent : str, default=None
        OpenMM implicit-solvent model: 'OBC1' (Amber igb=2) or 'OBC2'
        (igb=5). Uses OpenMM's corresponding implicit XML, mbondi2 radii,
        ACE surface term and default dielectric/screening parameters.
        Takes precedence over water_model. By default, no implicit model.
    non_bonded_method : object, default=None
        OpenMM nonbonded method or its name. Implicit solvent admits
        NoCutoff, CutoffNonPeriodic and CutoffPeriodic; its default is
        NoCutoff even when a box is present. PME/Ewald/LJPME are refused.
    constraints : object, default='hbonds'
        Physical constraint policy: None/'none', 'hbonds', 'all bonds' or
        'h angles'. The adapter translates these names to engine constants.
    switch_distance : object, default=None
        Length where Lennard-Jones switching begins, in nm or another physical
        length unit. Must be a finite scalar from zero up to, but excluding,
        the constructed force's cutoff. NoCutoff and LJPME reject this option.
        None preserves the force field's switching policy.
    dispersion_correction : object, default=None
        Boolean enabling or disabling the periodic Lennard-Jones long-range
        correction. None preserves the engine default. The correction affects
        only periodic cutoff methods.
    ewald_error_tolerance : object, default=None
        Positive finite dimensionless tolerance used by Ewald/PME. None
        preserves the engine default.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    openmm.System
        Resulting object in openmm.System form.

    Raises
    ------
    ArgumentError
        If a supplied nonbonded option has an invalid value or physical shape.
    ArgumentConflictError
        If switching is requested for a method that does not apply it.
    NotImplementedMethodError
        If the requested options have no NonbondedForce in the constructed model.

    Notes
    -----
    OBC I and II are the distinct Onufriev-Bashford-Case parameterizations
    (2004), DOI 10.1002/prot.20033, executed faithfully through OpenMM's
    shipped XML definitions. This is not a MolSysMT GB reimplementation.
    Successful construction contributes the method and executed OpenMM
    version to optional Ackredit tracking. Applications own capture sessions;
    OpenMM XML serialization does not preserve that separate bibliography.

    .. versionadded:: 1.0.0
    """

    from .extract import extract

    item = extract(
        item, atom_indices=atom_indices, copy_if_all=False, skip_digestion=True
    )
    return _parameterize_topology(
        item,
        forcefield=forcefield,
        water_model=water_model,
        implicit_solvent=implicit_solvent,
        non_bonded_method=non_bonded_method,
        constraints=constraints,
        switch_distance=switch_distance,
        dispersion_correction=dispersion_correction,
        ewald_error_tolerance=ewald_error_tolerance,
    )


def _parameterize_topology(
    item,
    *,
    forcefield,
    water_model,
    implicit_solvent,
    non_bonded_method,
    constraints,
    switch_distance=None,
    dispersion_correction=None,
    ewald_error_tolerance=None,
    extra_resources=(),
    residue_templates=None,
    cutoff_distance=None,
    rigid_water=None,
    remove_cm_motion=True,
    hydrogen_mass=None,
    flexible_constraints=False,
):
    import openmm
    from openmm import app

    from molsysmt._private.smonitor import (
        ArgumentChoiceError,
        ArgumentConflictError,
        ArgumentError,
        NotImplementedMethodError,
    )
    from molsysmt.molecular_mechanics import get_engine_forcefield

    caller = "molsysmt.form.openmm_Topology.to_openmm_System"

    resources = get_engine_forcefield(
        forcefield,
        water_model=water_model,
        implicit_solvent=implicit_solvent,
        engine="OpenMM",
        skip_digestion=True,
    )

    if implicit_solvent is not None:
        methods = {
            "nocutoff": app.NoCutoff,
            "cutoffnonperiodic": app.CutoffNonPeriodic,
            "cutoffperiodic": app.CutoffPeriodic,
        }
        if non_bonded_method is None:
            non_bonded_method = app.NoCutoff
        elif isinstance(non_bonded_method, str):
            key = (
                non_bonded_method.lower()
                .replace(" ", "")
                .replace("_", "")
                .replace("-", "")
            )
            non_bonded_method = methods.get(key, non_bonded_method)
        if non_bonded_method not in methods.values():
            raise ArgumentChoiceError(
                "non_bonded_method",
                non_bonded_method,
                ["NoCutoff", "CutoffNonPeriodic", "CutoffPeriodic"],
                caller="molsysmt.form.openmm_Topology.to_openmm_System",
            )
    elif non_bonded_method is None:
        from molsysmt.form.openmm_Topology.has_attribute import has_attribute

        if has_attribute(item, "box"):
            non_bonded_method = "PME"
        else:
            non_bonded_method = "no cutoff"
        non_bonded_method = app.CutoffNonPeriodic

    if non_bonded_method == "no cutoff":
        non_bonded_method = app.NoCutoff
    elif non_bonded_method == "PME":
        non_bonded_method = app.PME
    elif isinstance(non_bonded_method, str):
        non_bonded_method = {
            "NoCutoff": app.NoCutoff,
            "CutoffNonPeriodic": app.CutoffNonPeriodic,
            "CutoffPeriodic": app.CutoffPeriodic,
        }.get(non_bonded_method, non_bonded_method)

    from molsysmt._private.engine_constraints import openmm_constraints

    constraints = openmm_constraints(
        constraints, caller="molsysmt.form.openmm_Topology.to_openmm_System"
    )

    engine_forcefield = app.ForceField(*resources, *extra_resources)
    if residue_templates:
        # Check forced assignments before createSystem, which otherwise emits
        # a generic exception for an explicitly mismatched template.
        try:
            unmatched = [
                residue.index
                for residue in engine_forcefield.getUnmatchedResidues(
                    item, residue_templates
                )
                if residue in residue_templates
            ]
        except KeyError as error:
            raise ValueError(f"Unknown OpenMM template: {error.args[0]}.") from error
        if unmatched:
            raise ValueError(
                f"Explicit OpenMM templates do not match group indices {unmatched}."
            )
    options = {"residueTemplates": residue_templates} if residue_templates else {}
    if hydrogen_mass is not None:
        options["hydrogenMass"] = hydrogen_mass
    if flexible_constraints:
        options["flexibleConstraints"] = True
    if cutoff_distance is not None:
        import numpy as np

        from molsysmt import pyunitwizard as puw

        cutoff = np.asarray(puw.get_value(cutoff_distance, to_unit="nm"))
        if cutoff.ndim or not np.isfinite(cutoff) or cutoff <= 0:
            raise ArgumentError("cutoff_distance", caller=caller)
        if non_bonded_method == app.NoCutoff:
            raise ArgumentConflictError(
                "cutoff_distance",
                "non_bonded_method",
                caller=caller,
                reason="A nonbonded cutoff requires a cutoff-based method.",
            )
        options["nonbondedCutoff"] = float(cutoff) * openmm.unit.nanometer
    try:
        system = engine_forcefield.createSystem(
            item,
            nonbondedMethod=non_bonded_method,
            constraints=constraints,
            rigidWater=rigid_water,
            removeCMMotion=remove_cm_motion,
            **options,
        )
    except ValueError as error:
        state_index = getattr(item, "_molsysmt_chemical_state_index", None)
        if state_index is not None:
            error.add_note(
                f"MolSysMT chemical state used for parameterization: {state_index}."
            )
        raise

    if any(
        value is not None
        for value in (switch_distance, dispersion_correction, ewald_error_tolerance)
    ):
        import numpy as np

        from molsysmt import pyunitwizard as puw

        caller = "molsysmt.form.openmm_Topology.to_openmm_System"
        forces = [
            force
            for force in system.getForces()
            if isinstance(force, openmm.NonbondedForce)
        ]
        if not forces:
            raise NotImplementedMethodError(
                method="to_openmm_System",
                arguments="nonbonded options",
                caller=caller,
                message="The constructed model has no NonbondedForce to receive these options.",
            )
        if switch_distance is not None:
            distance = np.asarray(puw.get_value(switch_distance, to_unit="nm"))
            if distance.ndim != 0 or not np.isfinite(distance) or distance < 0:
                raise ArgumentError(
                    "switch_distance", value=switch_distance, caller=caller
                )
            for force in forces:
                if force.getNonbondedMethod() in (force.NoCutoff, force.LJPME):
                    raise ArgumentConflictError(
                        "switch_distance",
                        "non_bonded_method",
                        reason="This nonbonded method does not apply Lennard-Jones switching.",
                        caller=caller,
                    )
                cutoff = force.getCutoffDistance().value_in_unit(openmm.unit.nanometer)
                if distance >= cutoff:
                    raise ArgumentError(
                        "switch_distance", value=switch_distance, caller=caller
                    )
                force.setUseSwitchingFunction(True)
                force.setSwitchingDistance(float(distance))
        if dispersion_correction is not None:
            if not isinstance(dispersion_correction, (bool, np.bool_)):
                raise ArgumentError(
                    "dispersion_correction", value=dispersion_correction, caller=caller
                )
            for force in forces:
                force.setUseDispersionCorrection(bool(dispersion_correction))
        if ewald_error_tolerance is not None:
            tolerance = np.asarray(ewald_error_tolerance)
            if (
                tolerance.ndim != 0
                or tolerance.dtype.kind not in "fiu"
                or not np.isfinite(tolerance)
                or tolerance <= 0
            ):
                raise ArgumentError(
                    "ewald_error_tolerance", value=ewald_error_tolerance, caller=caller
                )
            for force in forces:
                force.setEwaldErrorTolerance(float(tolerance))

    from molsysmt._private.scientific_attribution import credit_implicit_solvent
    from molsysmt._recorda import captures_outputs, record_conversion_result

    if captures_outputs():
        from molsysmt import pyunitwizard as puw
        from molsysmt._private.mechanical_model import inspect_system

        effective = inspect_system(system)
        # Keep the compiled settings portable across unit providers and
        # never include per-particle tables or caller-supplied XML contents.
        for settings in effective["nonbonded"]:
            for name in ("cutoff_distance", "switch_distance"):
                value = settings.pop(name)
                settings[name + "_nm"] = (
                    None if value is None else float(puw.get_value(value, to_unit="nm"))
                )
        record_conversion_result(
            "openmm_parameterization",
            openmm_version=openmm.__version__,
            forcefield=forcefield,
            water_model=water_model if implicit_solvent is None else None,
            implicit_solvent=implicit_solvent,
            resources=resources,
            n_extra_resources=len(extra_resources),
            n_particles=effective["n_particles"],
            n_constraints=effective["n_constraints"],
            periodic=effective["periodic"],
            nonbonded=effective["nonbonded"],
        )

    credit_implicit_solvent(
        implicit_solvent,
        "openmm",
        openmm.__version__,
        "molsysmt.form.openmm_Topology.to_openmm_System",
        forcefield=forcefield,
        resources=resources,
    )
    return system
