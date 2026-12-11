"""Build a mapped OpenMM model from explicitly prepared chemistry."""

from depdigest import dep_digest

from molsysmt._private.argdigest import arg_digest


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
        Apply rigid-water constraints explicitly. None uses the OpenMM and
        force-field defaults.
    remove_cm_motion : bool, default=True
        Include OpenMM's center-of-mass motion remover.

    Returns
    -------
    dict
        OpenMM 'system', 'topology', unit-bearing 'coordinates' and a 'report'.
        The report gives an atom map between the prepared native axis and the
        OpenMM particle axis. If preparation maps were supplied, the
        'source_atom_map' also relates observed atoms and generated atoms to
        the resulting particles.

    Notes
    -----
    The selected state's covalent graph supplies OpenMM's template matching.
    The declared force-field recipes supply mechanical parameters.
    This operation applies neither protonation nor bond inference and never
    modifies the prepared input. The returned System can be converted to an
    OpenMM Context using the returned coordinates.

    .. versionadded:: 1.0.0
    """
    from hashlib import sha256
    from io import BytesIO

    import numpy as np
    from openmm import version

    from molsysmt import __version__, get, get_form
    from molsysmt._private.scientific_attribution import credit_executed_software
    from molsysmt._private.smonitor import ArgumentError, StructuralInconsistencyError
    from molsysmt.element.atom import compose_atom_maps
    from molsysmt.form.molsysmt_MolSys.to_openmm_Topology import to_openmm_Topology
    from molsysmt.form.openmm_Topology.to_openmm_System import _parameterize_topology
    from molsysmt.molecular_mechanics import get_engine_forcefield

    caller = "molsysmt.third_party.openmm.build_parameterized_system"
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
    coordinates = get(
        molecular_system, structure_indices=structure_indices, coordinates=True
    )
    topology = to_openmm_Topology(
        molecular_system,
        structure_indices=structure_indices,
        chemical_state=chemical_state,
        skip_digestion=True,
    )
    state_index = topology._molsysmt_chemical_state_index
    if state_index is None or coordinates is None:
        raise StructuralInconsistencyError(
            reason="A prepared chemical state and structure are required.",
            caller=caller,
        )
    groups = {group.index: group for group in topology.residues()}
    if group_templates.keys() - groups.keys():
        raise ArgumentError("group_templates", value=group_templates, caller=caller)
    templates = {groups[index]: name for index, name in group_templates.items()}
    atoms = sorted(topology.atoms(), key=lambda atom: atom.index)
    inventory = molecular_system.topology.atoms
    if len(atoms) != len(inventory) or any(
        (atom.name, atom.id, atom.residue.index, atom.residue.chain.index)
        != (row.atom_name, row.atom_id, row.group_index, row.chain_index)
        for atom, row in zip(atoms, inventory.itertuples(index=False))
    ):
        raise StructuralInconsistencyError(
            reason="Cannot verify the native-to-OpenMM particle axis.",
            caller=caller,
        )
    indices = np.arange(len(inventory), dtype=np.int64)
    ids = inventory["atom_id"].to_numpy(copy=True)
    names = inventory["atom_name"].to_numpy(copy=True)
    particle_map = dict(
        schema="molsysmt.atom_map@1",
        n_source_atoms=len(inventory),
        n_output_atoms=len(inventory),
        source_to_output_atom_indices=indices,
        output_to_source_atom_indices=indices.copy(),
        source_atom_ids=ids,
        output_atom_ids=ids.copy(),
        source_atom_names=names,
        output_atom_names=names.copy(),
    )
    source_atom_map = (
        compose_atom_maps([*atom_maps, particle_map]) if atom_maps else None
    )
    documents = [path.read_bytes() for path in parameter_files]
    try:
        system = _parameterize_topology(
            topology,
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
    if system.getNumParticles() != len(inventory):
        raise StructuralInconsistencyError(
            reason="OpenMM particles do not match the prepared atom axis.",
            caller=caller,
        )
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
    return dict(
        system=system,
        topology=topology,
        coordinates=coordinates,
        report=dict(
            schema="molsysmt.openmm_parameterization@1",
            atom_map=particle_map,
            source_atom_map=source_atom_map,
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
        ),
    )
