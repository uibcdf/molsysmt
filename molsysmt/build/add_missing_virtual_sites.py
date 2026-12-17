from depdigest import dep_digest
from smonitor import signal

from molsysmt._private.argdigest import arg_digest


@signal(tags=["build", "solvation"])
@arg_digest()
@dep_digest("openmm")
def add_missing_virtual_sites(
    molecular_system,
    water_model,
    forcefield="AMBER14",
    structure_indices="all",
    attribute_policy="intersection",
    return_report=False,
    skip_digestion=False,
):
    """Adding the dependent virtual sites of a supported water model.

    Parameters
    ----------
    molecular_system : molecular system
        Any supported form supplying a stable atom and group inventory, one
        chemical state and Cartesian coordinates. Groups declared as water
        must contain one O, two H and the two O–H bonds.
    water_model : str
        Water template to apply. Use 'TIP4P-EW' with AMBER14 or 'TIP5P' with
        CHARMM36.
    forcefield : str, default='AMBER14'
        Registered force field supplying the selected water template.
    structure_indices : int, list, tuple or numpy.ndarray, default='all'
        Zero-based source structure selection. Select exactly one structure.
    attribute_policy : {'intersection', 'strict'}, default='intersection'
        Drop observations and atom parameters that cannot cover the enlarged
        system with a diagnostic, or reject the addition if any would be lost.
    return_report : bool, default=False
        Include the operation's source indices, atom maps, generated site
        indices and method provenance in a detached report.
    skip_digestion : bool, default=False
        Skip argument digestion only for inputs already satisfying this contract.

    Returns
    -------
    MolSys or dict
        Independent single-structure MolSys. With return_report=True, return
        a dictionary with 'molecular_system' and 'report'. Retained atom
        positions and IDs are preserved. Follow the forward and inverse atom
        maps if atom indices change. The inverse map uses -1 for new sites.

    Raises
    ------
    ArgumentError
        If the structure selection does not resolve to one structure.
    ArgumentChoiceError
        If the force-field and water-model combination is outside this profile.
    StructuralInconsistencyError
        If the input lacks the required domains, contains incompatible,
        degenerate or periodically split waters, or violates the attribute policy.
    ImportError
        If the optional OpenMM dependency is unavailable.

    Notes
    -----
    Coordinates are placed by OpenMM's Modeller.addExtraParticles using the
    requested template and the supplied O/H coordinates. Existing sites must
    match by name and agree with the computed positions to within 1e-6 nm.
    New sites have no element or covalent bonds. The original declaration
    of connectivity completeness is retained. The solute is omitted from
    template matching. This operation does not assign mechanical parameters
    or equilibrate the system. Parameterize with the same explicit force field
    and water model to recreate the dependent site rules.

    Adding sites invalidates the calculated coverage of named interactions in
    the returned structure. H5MSM 1.0 preserves the inventory, coordinates and
    operation report. The report describes a past operation in its original
    index domains and does not act as a live virtual-site rule.

    See Also
    --------
    molsysmt.build.make_water_box
        Supply complete three-point waters as input.
    molsysmt.molecular_mechanics.get_engine_forcefield
        Look up the force-field resources used by the selected backend.

    Examples
    --------
    >>> import numpy as np
    >>> import molsysmt as msm
    >>> box = msm.pyunitwizard.quantity(np.eye(3), "nm")
    >>> water = msm.build.make_water_box(box)
    >>> result = msm.build.add_missing_virtual_sites(water, "TIP4P-EW", return_report=True)
    >>> result["report"]["generated_output_atom_indices"].size == water.get_n_atoms() // 3
    True

    .. admonition:: User guide

       See :ref:`Tutorial_Add_missing_virtual_sites` for atom maps and
       parameterization after H5MSM reload.

    .. versionadded:: 1.0.0
    """
    import numpy as np
    from openmm import version

    from molsysmt import __version__, _ackredit
    from molsysmt import pyunitwizard as puw
    from molsysmt._private.preparation_history import append_report
    from molsysmt._private.reconstruction import expansion
    from molsysmt._private.scientific_attribution import (
        executed_software_reference,
        result_attribution,
    )
    from molsysmt._private.scientific_citations import ARTICLES
    from molsysmt._private.smonitor import (
        ArgumentChoiceError,
        ArgumentError,
        StructuralInconsistencyError,
    )
    from molsysmt._private.variables import is_all
    from molsysmt.basic import convert, get
    from molsysmt.molecular_mechanics import get_engine_forcefield

    from ._native_placers import append_atoms_to_molsys
    from ._openmm_water_sites import CALLER, TEMPLATES, missing_sites

    model = (forcefield, water_model)
    if model not in TEMPLATES:
        raise ArgumentChoiceError(
            "water_model",
            value=water_model,
            choices=[name for field, name in TEMPLATES if field == forcefield],
            caller=CALLER,
            message="Use AMBER14/TIP4P-EW or CHARMM36/TIP5P for water-site preparation.",
        )
    if is_all(structure_indices):
        n_structures = get(molecular_system, n_structures=True)
        indices = np.array([0], dtype=np.int64) if n_structures == 1 else None
    else:
        indices = structure_indices
    if indices is None or np.shape(indices) != (1,):
        raise ArgumentError(
            "structure_indices",
            value=structure_indices,
            caller=CALLER,
            message="Select exactly one structure for water-site preparation.",
        )
    source = convert(
        molecular_system, to_form="molsysmt.MolSys", structure_indices=indices
    )
    if (
        source.topology is None
        or source.chemical_states is None
        or source.chemical_states.n_chemical_states != 1
        or source.structures is None
        or source.structures.coordinates is None
    ):
        raise StructuralInconsistencyError(
            reason="Virtual-site preparation requires topology, one chemical state and coordinates.",
            caller=CALLER,
        )
    xyz = np.asarray(puw.get_value(source.structures.coordinates, to_unit="nm"))
    if xyz.shape != (1, source.get_n_atoms(), 3) or not np.isfinite(xyz).all():
        raise StructuralInconsistencyError(
            reason="The selected structure requires finite coordinates for every atom.",
            caller=CALLER,
        )

    groups = source.topology.groups
    water_groups = groups.index[groups["group_type"] == "water"].to_numpy(
        dtype=np.int64
    )
    template, site_names, citation = TEMPLATES[model]
    resources = get_engine_forcefield(forcefield, water_model=water_model)
    atoms = []
    if water_groups.size:
        mechanics = source.molecular_mechanics
        if mechanics is not None and (
            mechanics.water_model not in (None, water_model)
            or mechanics.forcefield not in (None, forcefield)
            or mechanics.implicit_solvent is not None
        ):
            raise StructuralInconsistencyError(
                reason="Stored mechanics specifies a different force field or solvent model.",
                caller=CALLER,
            )
        atoms = missing_sites(
            source, xyz[0], water_groups, template, site_names, resources
        )
    if atoms:
        output, atom_map = append_atoms_to_molsys(
            source, atoms, [], attribute_policy=attribute_policy, return_report=True
        )
        # Adding unbonded sites leaves the evidence for chemical bonds unchanged.
        output.chemical_states._resolve_chemical_state().connectivity_completeness = (
            source.chemical_states._resolve_chemical_state().connectivity_completeness
        )
    else:
        output = source
        atom_map = expansion(source, output, range(source.get_n_atoms()), [])
    generated = np.flatnonzero(atom_map["output_to_source_atom_indices"] < 0)
    report = dict(
        schema="molsysmt.water_virtual_site_preparation@1",
        status="added" if generated.size else "unchanged",
        method="OpenMM Modeller.addExtraParticles" if water_groups.size else None,
        parameters=dict(
            forcefield=forcefield,
            water_model=water_model,
            resources=resources,
            template=template,
            attribute_policy=attribute_policy,
        ),
        source_structure_indices=indices.copy(),
        evaluated_source_group_indices=water_groups,
        atom_map=atom_map,
        generated_output_atom_indices=generated,
        generated_source_group_indices=output.topology.atoms["group_index"]
        .iloc[generated]
        .to_numpy(dtype=np.int64),
        coordinate_unit="nm",
        software=dict(molsysmt=__version__),
    )
    if water_groups.size:
        article = ARTICLES[citation]
        items = [
            dict(
                id="doi:" + article["doi"],
                type="article",
                **article,
                roles=["scientific_criterion"],
            ),
            executed_software_reference("openmm", version.version),
        ]
        context = dict(
            method=report["method"],
            forcefield=forcefield,
            water_model=water_model,
            resources=resources,
        )
        report["software"]["openmm"] = version.version
        report["scientific_attribution"] = result_attribution(items, CALLER, context)
        with _ackredit.scope(CALLER) as provider:
            _ackredit.credit(provider, items, CALLER, contextual=True, context=context)
    append_report(output.chemical_states._resolve_chemical_state(), report, 0)
    return dict(molecular_system=output, report=report) if return_report else output
