"""Build a mapped OpenMM model from explicitly prepared chemistry."""

from depdigest import dep_digest

from molsysmt._private.argdigest import arg_digest
from molsysmt._recorda import (
    captures_outputs,
    record_execution,
    record_selection,
    recorded_call,
)

from ._parameterized_identity import MODEL_SCHEMA, SCHEMA, fingerprint
from ._particle_axis import CALLER, prepare_axis, verify_export


@recorded_call(CALLER, "molecular_mechanics")
@arg_digest()
@dep_digest("openmm")
def build_parameterized_system(
    molecular_system,
    group_templates,
    *,
    forcefield="AMBER14",
    parameter_files=(),
    atom_maps=(),
    water_model=None,
    implicit_solvent=None,
    chemical_state="reference",
    structure_indices=0,
    non_bonded_method="no cutoff",
    constraints="hbonds",
    skip_digestion=False,
    cutoff_distance=None,
    rigid_water=None,
    remove_cm_motion=True,
    reaction_field_dielectric=None,
    lennard_jones_switch=None,
    switch_distance=None,
    return_recorda=False,
):
    """Building an OpenMM model with declared group templates and particle mapping.

    Parameters
    ----------
    molecular_system : molsysmt.MolSys
        Prepared, coordinate-bearing native system. Supply the complete explicit
        atom and bond inventory of the selected chemical state, including H.
    group_templates : dict of int to str
        Source group indices and their required OpenMM template names.
        Pass an empty dictionary to use automatic matching for all groups.
    forcefield : str, default='AMBER14'
        Registered base force-field recipe.
    parameter_files : list or tuple of path-like, default=()
        Additional self-contained OpenMM XML files compatible with the base
        recipe. The report identifies the directly supplied files by SHA-256.
    atom_maps : list or tuple of dict, default=()
        Optional operation maps ending on the prepared atom axis. When provided,
        the report also composes them through to the particle axis.
    water_model : str or None, default=None
        Registered water model for the base recipe.
    implicit_solvent : str or None, default=None
        Registered implicit solvent for the base recipe.
    chemical_state : str or int, default='reference'
        State index, 'reference', or 'structure' to follow the chosen structure.
    structure_indices : int or array-like, default=0
        Select exactly one structure for the model's coordinates and box.
    non_bonded_method : str, default='no cutoff'
        Nonbonded policy supported by the OpenMM conversion.
    constraints : str or None, default='hbonds'
        Constraint policy supported by the OpenMM conversion.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.
    cutoff_distance : quantity or str or None, default=None
        Positive nonbonded cutoff for a cutoff-based method. None uses the
        OpenMM default.
    rigid_water : bool or None, default=None
        True applies and checks all three distances for each declared water.
        The builder supplies OpenMM with HOH names on a temporary topology
        when needed. The source and returned labels stay unchanged.
        False disables the rigid-water override. None delegates to the
        OpenMM and force-field defaults with the original labels.
    remove_cm_motion : bool, default=True
        Include OpenMM's center-of-mass motion remover.
    reaction_field_dielectric : float or None, default=None
        Positive finite dimensionless relative permittivity outside the
        cutoff. An explicit value requires a single standard NonbondedForce,
        CutoffNonPeriodic or CutoffPeriodic, and no implicit solvent.
        None leaves the value set by the force field unchanged.
    lennard_jones_switch : {'charmm_force', None}, default=None
        Apply CHARMM force switching to regular and special 1-4 Lennard-Jones
        pairs. Requires CHARMM36, TIP3P, PME, explicit onset and cutoff, and
        no extra parameter files or implicit solvent. None keeps the original
        force field settings.
    switch_distance : quantity or str or None, default=None
        Positive scalar length below cutoff_distance where the CHARMM force
        starts to taper. Supply only with lennard_jones_switch='charmm_force'.
    return_recorda : bool, default=False
        Return the operation's Recorda view alongside the result.

    Returns
    -------
    dict or tuple
        OpenMM 'system', 'topology', unit-bearing 'coordinates' and a 'report'.
        The report gives an atom map between the prepared native axis and the
        OpenMM particle axis. If preparation maps were supplied, the
        'source_atom_map' also relates observed atoms and generated atoms to
        the resulting particles. Its source count and ordered inverse map
        are bound by 'source_atom_map_sha256' for optional transfer to the
        original atom axis. Coordinates use particle order and shape
        (1, n_particles, 3). The reaction_field_dielectric entry records the
        requested value, applicability and value read from the force. An
        inapplicable setting has no effective value. The Recorda view accompanies
        the dictionary when requested. The identity entry holds construction
        digests for later checks with verify_parameterized_system.
        The optional lennard_jones_switch entry identifies the effective
        lengths in nm, pair treatment and long-range correction policy.

    Raises
    ------
    ArgumentError
        If the dielectric or switch settings are invalid or incompatible.
    StructuralInconsistencyError
        If the prepared inventory, chain membership, selected coordinates
        or mapped covalent graph cannot be represented faithfully.

    Notes
    -----
    CHARMM force switching preserves the inner force and shifts its energy.
    Between onset and cutoff each inverse power tapers continuously to zero
    energy and force. Both dispersion and long-range corrections stay off.
    The tabulated NBFIX parameters, special pair overrides, PME electrostatics
    and spatial periodicity of each term are preserved.

    The selected state's covalent graph supplies OpenMM's template matching.
    The declared force-field recipes supply mechanical parameters. The builder
    warns about stored partial charges, force-field atom types or particle
    tables and lists them in 'unused_stored_parameters'. The source keeps
    those values. The 'stored_parameters_sha256' digest lets the verifier
    detect subsequent edits independently of the model's identity.
    This operation applies neither protonation nor bond inference and never
    modifies the prepared input. The returned System can be converted to an
    OpenMM Context using the returned coordinates.

    Atoms are grouped in declared group order, preserving their relative
    order within each group. The prepared atom map is bijective. Its
    ``source_to_output_atom_indices`` indexes particle coordinates to restore
    the prepared order. Its inverse indexes prepared data in particle order.
    An empty ``omitted_atom_indices`` refers to the prepared axis only.

    See Also
    --------
    molsysmt.third_party.openmm.verify_parameterized_system
    molsysmt.basic.permute_atoms
    molsysmt.element.atom.compose_atom_maps
    molsysmt.molecular_mechanics.potential_energy_minimization

    Examples
    --------
    >>> import molsysmt as msm
    >>> peptide = msm.build.build_peptide("AceAlaNme")
    >>> model = msm.third_party.openmm.build_parameterized_system(peptide, {})
    >>> model["report"]["particle_order"]
    'identity'

    .. admonition:: User guide

       See :ref:`Cookbook_Permuting_Export_Order` for mapped OpenMM coordinates.

    .. versionadded:: 1.0.0
    """
    from hashlib import sha256
    from io import BytesIO

    import numpy as np
    from openmm import version

    from molsysmt import __version__, get_form
    from molsysmt import pyunitwizard as puw
    from molsysmt._private.atom_maps import map_sha256
    from molsysmt._private.mechanical_identity import stored_parameters_sha256
    from molsysmt._private.mechanical_model import disclose_unused_parameters
    from molsysmt._private.scientific_attribution import credit_executed_software
    from molsysmt._private.smonitor import ArgumentError, StructuralInconsistencyError
    from molsysmt.element.atom import compose_atom_maps
    from molsysmt.form.molsysmt_MolSys.to_openmm_Topology import to_openmm_Topology
    from molsysmt.form.openmm_Topology.to_openmm_System import _parameterize_topology
    from molsysmt.molecular_mechanics import get_engine_forcefield

    from ._charmm_switch import apply_force_switch, switch_interval

    caller = CALLER
    interval = switch_interval(
        lennard_jones_switch,
        switch_distance,
        cutoff_distance,
        forcefield=forcefield,
        water_model=water_model,
        method=non_bonded_method,
        implicit_solvent=implicit_solvent,
        parameter_files=parameter_files,
    )
    if get_form(molecular_system) != "molsysmt.MolSys":
        raise ArgumentError("molecular_system", value=molecular_system, caller=caller)
    indices = np.asarray(structure_indices)
    if (
        indices.ndim > 1
        or indices.size != 1
        or indices.dtype.kind not in "iu"
        or indices.item() < 0
    ):
        raise ArgumentError("structure_indices", value=structure_indices, caller=caller)
    structure_index = int(indices.item())
    exported, particle_map, export_index = prepare_axis(
        molecular_system, structure_index
    )
    coordinates = exported.structures.get_coordinates(structure_indices=[export_index])
    topology = to_openmm_Topology(
        exported,
        structure_indices=[export_index],
        chemical_state=chemical_state,
        skip_digestion=True,
    )
    state_index = topology._molsysmt_chemical_state_index
    n_bonds = verify_export(
        molecular_system, topology, particle_map, structure_index, coordinates
    )
    particle_order = "identity" if exported is molecular_system else "group_index"
    forward = particle_map["source_to_output_atom_indices"]
    omitted = np.flatnonzero(forward < 0)
    input_topology = topology
    if rigid_water is True:
        from ._particle_axis import rigid_water_input, verify_rigid_water

        input_topology, renamed, triangles = rigid_water_input(exported, topology)
    groups = {group.index: group for group in input_topology.residues()}
    if group_templates.keys() - groups.keys():
        raise ArgumentError("group_templates", value=group_templates, caller=caller)
    templates = {groups[index]: name for index, name in group_templates.items()}
    source_atom_map = (
        compose_atom_maps([*atom_maps, particle_map]) if atom_maps else None
    )
    documents = [path.read_bytes() for path in parameter_files]
    try:
        system = _parameterize_topology(
            input_topology,
            forcefield=forcefield,
            water_model=water_model,
            implicit_solvent=implicit_solvent,
            non_bonded_method=non_bonded_method,
            constraints=constraints,
            extra_resources=tuple(BytesIO(data) for data in documents),
            residue_templates=templates,
            cutoff_distance=cutoff_distance,
            rigid_water=rigid_water,
            remove_cm_motion=remove_cm_motion,
        )
    except ValueError as error:
        error.add_note(
            f"MolSysMT chemical state selected for the mixed model: {state_index}."
        )
        raise
    if system.getNumParticles() != len(forward):
        raise StructuralInconsistencyError(
            reason="OpenMM particles do not match the prepared atom axis.",
            caller=caller,
        )
    reaction_field = _reaction_field(
        system, reaction_field_dielectric, implicit_solvent, non_bonded_method
    )
    switch_evidence = {}
    if interval is not None:
        switch_evidence["lennard_jones_switch"] = apply_force_switch(system, interval)
    recipe_files = tuple(
        get_engine_forcefield(
            forcefield,
            water_model=water_model,
            implicit_solvent=implicit_solvent,
        )
    )
    credit_executed_software(
        "openmm",
        version.version,
        caller,
        method="ForceField.createSystem",
        forcefield=forcefield,
        recipe_files=recipe_files,
    )
    result = dict(
        system=system,
        topology=topology,
        coordinates=puw.standardize(coordinates),
        report=dict(
            schema=MODEL_SCHEMA,
            atom_map=particle_map,
            source_atom_map=source_atom_map,
            particle_order=particle_order,
            omitted_atom_indices=omitted,
            n_mapped_bonds=n_bonds,
            reaction_field_dielectric=reaction_field,
            chemical_state_index=state_index,
            structure_index=structure_index,
            group_templates=dict(group_templates),
            forcefield=forcefield,
            water_model=water_model,
            implicit_solvent=implicit_solvent,
            non_bonded_method=non_bonded_method,
            constraints=constraints,
            cutoff_distance=cutoff_distance,
            rigid_water=rigid_water,
            remove_cm_motion=remove_cm_motion,
            recipe_files=recipe_files,
            parameter_files=tuple(
                {"filename": path.name, "sha256": sha256(data).hexdigest()}
                for path, data in zip(parameter_files, documents)
            ),
            software={"molsysmt": __version__, "openmm": version.version},
            **switch_evidence,
        ),
    )

    if source_atom_map is not None:
        result["report"]["source_atom_map_sha256"] = map_sha256(source_atom_map)
    if rigid_water is True:
        result["report"]["rigid_water_scope"] = verify_rigid_water(
            system, renamed, triangles
        )
    identity = dict(schema=SCHEMA, **fingerprint(molecular_system, result))
    result["report"]["identity"] = identity
    stored = stored_parameters_sha256(molecular_system)
    result["report"]["stored_parameters_sha256"] = stored
    unused = disclose_unused_parameters(molecular_system, caller=caller)
    result["report"]["unused_stored_parameters"] = unused
    if captures_outputs():
        if rigid_water is True:
            record_selection("rigid_water_groups", normalized_group_indices=renamed)
            record_execution(
                "rigid_water", requested=True, **result["report"]["rigid_water_scope"]
            )
        record_selection(
            "particle_axes",
            source_to_output_atom_indices=forward,
            output_to_source_atom_indices=particle_map["output_to_source_atom_indices"],
            omitted_atom_indices=omitted,
        )
        record_execution(
            "openmm_parameterization",
            method="ForceField.createSystem",
            identity=identity,
            source_atom_map_sha256=result["report"].get("source_atom_map_sha256"),
            stored_parameters_sha256=stored,
            unused_stored_parameters=unused,
            forcefield=forcefield,
            recipe_files=list(recipe_files),
            parameter_file_sha256=[sha256(data).hexdigest() for data in documents],
            structure_index=structure_index,
            chemical_state_index=state_index,
            particle_order=particle_order,
            n_particles=len(forward),
            n_mapped_bonds=n_bonds,
            reaction_field_dielectric=reaction_field,
            n_omitted_atoms=len(omitted),
            **switch_evidence,
        )
    return result


def _reaction_field(system, requested, implicit_solvent, method):
    """Set only the reaction field on a newly constructed, compatible force."""
    import openmm

    from molsysmt._private.smonitor import ArgumentError, StructuralInconsistencyError

    nb = openmm.NonbondedForce
    methods = {
        "CutoffNonPeriodic": nb.CutoffNonPeriodic,
        "CutoffPeriodic": nb.CutoffPeriodic,
    }
    forces = system.getForces()
    standard = [force for force in forces if isinstance(force, nb)]
    has_gb = implicit_solvent is not None or any(
        isinstance(force, (openmm.GBSAOBCForce, openmm.CustomGBForce))
        for force in forces
    )
    applicable = (
        not has_gb
        and len(standard) == 1
        and method in methods
        and standard[0].getNonbondedMethod() == methods[method]
    )
    effective = None
    if requested is not None and not applicable:
        raise ArgumentError(
            "reaction_field_dielectric",
            value=requested,
            caller=CALLER,
            message="An explicit reaction-field dielectric requires a single standard NonbondedForce matching CutoffNonPeriodic or CutoffPeriodic without implicit solvent.",
        )
    if applicable:
        force = standard[0]
        if requested is not None:
            force.setReactionFieldDielectric(requested)
        effective = force.getReactionFieldDielectric()
        if requested is not None and effective != requested:
            raise StructuralInconsistencyError(
                reason="OpenMM did not apply the requested reaction-field dielectric.",
                caller=CALLER,
            )
    return dict(requested=requested, effective=effective, applicable=applicable)
