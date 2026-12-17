"""Receive a mapped, already parameterized AMBER model."""

from hashlib import file_digest
from inspect import signature
from pathlib import Path

import numpy as np
from depdigest import dep_digest
from smonitor import signal

from molsysmt._private.argdigest import arg_digest
from molsysmt._private.smonitor import ArgumentError, StructuralInconsistencyError
from molsysmt._recorda import (
    captures_outputs,
    record_execution,
    record_selection,
    recorded_call,
)

_CALLER = "molsysmt.molecular_mechanics.import_amber_model"


def _rejection(error):
    if isinstance(error, StructuralInconsistencyError):
        return error.extra.get("amber_lj_rejection")


def _verify_lj(reader, forces, n_atoms, digest):
    from molsysmt.form.file_prmtop._lj import within_precision

    from ._amber_lj import check_lj

    try:
        report = check_lj(reader, forces, n_atoms)
    except (
        AttributeError,
        IndexError,
        KeyError,
        TypeError,
        ValueError,
        ArithmeticError,
    ) as cause:
        error = StructuralInconsistencyError(
            "Cannot verify OpenMM's AMBER 12–6 coefficients.", caller=_CALLER
        )
        error.extra["amber_lj_rejection"] = dict(
            reason="unverifiable_coefficients", topology_sha256=digest
        )
        raise error from cause
    if not within_precision(report):
        error = StructuralInconsistencyError(
            "OpenMM changed AMBER 12–6 coefficients beyond the allowed precision.",
            caller=_CALLER,
        )
        error.extra["amber_lj_rejection"] = dict(
            reason="changed_coefficients", topology_sha256=digest, lennard_jones=report
        )
        raise error
    return report


@recorded_call(_CALLER, "molecular_mechanics", rejection=_rejection)
@signal(tags=["api", "molecular_mechanics"])
@arg_digest()
@dep_digest("openmm")
def import_amber_model(
    molecular_system,
    filename,
    atom_map,
    *,
    structure_indices="all",
    skip_digestion=False,
    return_recorda=False,
):
    """Importing a mapped dry AMBER parameter file with the OBC2/ACE profile.

    Parameters
    ----------
    molecular_system : molecular system
        Carrier of the coordinates, atom inventory and assigned chemical state.
    filename : str or pathlib.Path
        Dry AMBER .prmtop file with parameters for every output particle.
    atom_map : dict
        Declared ``molsysmt.atom_map@1`` from carrier atoms to AMBER particles.
        Every particle needs one source atom. Unused source atoms may map to -1.
    structure_indices : str, int or array_like, default='all'
        Carrier structures in requested order, including repetitions. They must
        resolve to one known chemical state.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's argument digestion.
    return_recorda : bool, default=False
        Whether to return the Recorda operation view alongside the result.

    Returns
    -------
    dict or tuple
        The OpenMM ``system``, a detached bidirectional ``atom_map``, the
        absolute ``source_filename`` and a ``report`` with source identity,
        scope, force groups, effective settings and a ``lennard_jones`` comparison
        of the ordinary AMBER 12–6 coefficients. GB particle parameters use
        elementary charge, nm and dimensionless screening factors. The
        ACE coefficient is in
        kJ/(mol nm²) and inverse screening length is in nm⁻¹.
        With return_recorda, also return the operation view.

    Raises
    ------
    ArgumentError
        If the input is outside the supported file or map contract.
    StructuralInconsistencyError
        If mapped identity, bonds, state assignment or compiled settings disagree,
        or preservation of the ordinary 12–6 pairs cannot be verified.

    Notes
    -----
    The profile uses NoCutoff, dielectric constants 1.0 and 78.5, zero
    inverse screening length, unconstrained bonds and no center-of-mass
    remover. It assigns one force group per OpenMM force and reports
    the effective parameters.
    The comparison allows AMBER writing precision for mixed pairs and
    numerical roundoff for explicit tables. It records maximum relative
    errors and the most limiting one-based AMBER type pair for A and B.
    It does not qualify scaled 1–4 or additional inverse-fourth-power terms.
    Establishing inheritance between independently supplied files requires
    a separate comparison.

    Examples
    --------
    >>> import molsysmt as msm
    >>> coordinates = msm.systems['alanine dipeptide']['alanine_dipeptide.h5msm']
    >>> try:
    ...     import_amber_model(coordinates, coordinates, {})
    ... except msm.ArgumentError:
    ...     print('An AMBER topology file is required.')
    An AMBER topology file is required.

    .. admonition:: User guide

       See :ref:`Tutorial_Import_Amber_Model` for a mapped import example.

    .. versionadded:: 0.24.0
       Available in molecular_mechanics. The OpenMM AMBER path is unreleased.
    """
    import openmm
    from openmm import app, unit

    from molsysmt._private.atom_maps import map_sha256
    from molsysmt.basic import convert, get, get_form
    from molsysmt.chemical_states import get_bondgraph
    from molsysmt.element.atom import compose_atom_maps
    from molsysmt.third_party.openmm._system_identity import system_sha256

    from ._amber_parameter_identity import carrier_sha256

    if get_form(filename) != "file:prmtop":
        raise ArgumentError(
            "filename", message="Provide an AMBER .prmtop file.", caller=_CALLER
        )
    if atom_map.get("schema") != "molsysmt.atom_map@1":
        raise ArgumentError(
            "atom_map", message="Provide a molsysmt.atom_map@1 record.", caller=_CALLER
        )
    mapping = compose_atom_maps([atom_map])
    output_to_source = mapping["output_to_source_atom_indices"]
    n_atoms, structures, states = get(
        molecular_system,
        structure_indices=structure_indices,
        n_atoms=True,
        structure_index=True,
        structure_chemical_state_index=True,
    )
    if (
        mapping["n_source_atoms"] != n_atoms
        or not len(output_to_source)
        or np.any(output_to_source < 0)
    ):
        raise ArgumentError(
            "atom_map",
            message="The map must cover every model particle on the carrier atom axis.",
            caller=_CALLER,
        )
    if (
        structures is None
        or not len(structures)
        or states is None
        or any(not isinstance(state, (int, np.integer)) for state in states)
        or len(set(states)) != 1
    ):
        raise StructuralInconsistencyError(
            "The selected structures must resolve to one chemical state.",
            caller=_CALLER,
        )

    path = Path(filename).resolve()
    with path.open("rb") as handle:
        topology_sha256 = file_digest(handle, "sha256").hexdigest()
    reader = convert(path, to_form="openmm.AmberPrmtopFile")
    topology = reader.topology
    if topology.getPeriodicBoxVectors() is not None or any(
        residue.name == "HOH" for residue in topology.residues()
    ):
        raise ArgumentError(
            "filename",
            message="The OBC2/ACE profile requires a dry nonperiodic topology.",
            caller=_CALLER,
        )
    atom_ids, names, elements = get(
        molecular_system, element="atom", atom_id=True, atom_name=True, atom_type=True
    )
    observed = [
        (atom.name, atom.element.symbol if atom.element is not None else None)
        for atom in topology.atoms()
    ]
    expected = [(str(names[index]), str(elements[index])) for index in output_to_source]
    if observed != expected:
        raise StructuralInconsistencyError(
            "AMBER particle names or elements disagree with the declared map.",
            caller=_CALLER,
        )
    graph = get_bondgraph(
        molecular_system, chemical_state="structure", structure_indices=structures
    )
    carrier_bonds = {frozenset(pair) for pair in graph.subgraph(output_to_source).edges}
    amber_bonds = {
        frozenset((output_to_source[a.index], output_to_source[b.index]))
        for a, b in topology.bonds()
    }
    if carrier_bonds != amber_bonds:
        raise StructuralInconsistencyError(
            "Mapped AMBER bonds disagree with the assigned carrier graph.",
            caller=_CALLER,
        )

    sasa = (
        {"sasaMethod": "ACE"}
        if "sasaMethod" in signature(reader.createSystem).parameters
        else {}
    )
    model = reader.createSystem(
        nonbondedMethod=app.NoCutoff,
        constraints=None,
        rigidWater=False,
        implicitSolvent=app.OBC2,
        implicitSolventKappa=0.0 / unit.nanometer,
        soluteDielectric=1.0,
        solventDielectric=78.5,
        removeCMMotion=False,
        **sasa,
    )
    with path.open("rb") as handle:
        if file_digest(handle, "sha256").hexdigest() != topology_sha256:
            raise StructuralInconsistencyError(
                "The AMBER input changed during import.", caller=_CALLER
            )
    forces = model.getForces()
    implicit = [force for force in forces if isinstance(force, openmm.GBSAOBCForce)]
    nonbonded = [
        force
        for force in forces
        if isinstance(force, (openmm.NonbondedForce, openmm.CustomNonbondedForce))
    ]
    if (
        len(implicit) != 1
        or model.usesPeriodicBoundaryConditions()
        or model.getNumConstraints()
        or model.getNumParticles() != len(output_to_source)
        or len(forces) > 32
        or any(isinstance(force, openmm.CMMotionRemover) for force in forces)
        or not nonbonded
        or any(force.getNonbondedMethod() != force.NoCutoff for force in nonbonded)
    ):
        raise StructuralInconsistencyError(
            "OpenMM did not compile the expected OBC2/ACE model.", caller=_CALLER
        )
    lj = _verify_lj(reader, nonbonded, len(output_to_source), topology_sha256)
    gb = implicit[0]
    coefficient = gb.getSurfaceAreaEnergy().value_in_unit(
        unit.kilojoule_per_mole / unit.nanometers**2
    )
    if (
        gb.getNonbondedMethod() != gb.NoCutoff
        or gb.getNumParticles() != len(output_to_source)
        or (gb.getSoluteDielectric(), gb.getSolventDielectric()) != (1.0, 78.5)
        or not np.isclose(coefficient, 2.25936, rtol=0, atol=1e-10)
    ):
        raise StructuralInconsistencyError(
            "Effective OBC2 dielectric or ACE settings differ from the profile.",
            caller=_CALLER,
        )
    charges, radii, screening = [], [], []
    for particle in range(gb.getNumParticles()):
        charge, radius, screen = gb.getParticleParameters(particle)
        charges.append(charge.value_in_unit(unit.elementary_charge))
        radii.append(radius.value_in_unit(unit.nanometer))
        screening.append(screen)
    if not np.isfinite([charges, radii, screening]).all() or np.any(
        np.asarray(radii) <= 0
    ):
        raise StructuralInconsistencyError(
            "AMBER GB particle parameters must be finite with positive radii.",
            caller=_CALLER,
        )

    groups = []
    for index, force in enumerate(forces):
        force.setForceGroup(index)
        groups.append(
            {"index": index, "type": type(force).__name__, "name": force.getName()}
        )
    gb_group = gb.getForceGroup()
    report = {
        "schema": "molsysmt.amber_obc2_ace_model@1",
        "topology_sha256": topology_sha256,
        "lennard_jones": lj,
        "system_sha256": system_sha256(model),
        "atom_map_sha256": map_sha256(mapping),
        "carrier_sha256": carrier_sha256(atom_ids, names, elements, graph),
        "structure_indices": list(map(int, structures)),
        "chemical_state_index": int(states[0]),
        "software": {"openmm": openmm.__version__},
        "effective": {
            "implicit_solvent": "OBC2",
            "surface_model": "ACE",
            "nonbonded_method": "NoCutoff",
            "n_particles": model.getNumParticles(),
            "n_constraints": model.getNumConstraints(),
            "rigid_water": False,
            "remove_center_of_mass_motion": False,
            "solute_dielectric": gb.getSoluteDielectric(),
            "solvent_dielectric": gb.getSolventDielectric(),
            "inverse_screening_length_per_nm": 0.0,
            "surface_area_energy_kj_per_mol_nm2": coefficient,
            "gb_charge_e": charges,
            "gb_radius_nm": radii,
            "gb_screen": screening,
        },
        "forces": groups,
        "gbsa_group": gb_group,
        "mm_groups": [group["index"] for group in groups if group["index"] != gb_group],
    }
    from molsysmt._private.scientific_attribution import credit_implicit_solvent

    credit_implicit_solvent(
        "OBC2",
        "openmm",
        openmm.__version__,
        _CALLER,
        forcefield="AMBER prmtop",
        resources=[f"sha256:{topology_sha256}"],
        configuration="mapped_obc2_ace_import",
    )
    if captures_outputs():
        record_selection(
            "amber_scope", structure_indices=structures, atom_indices=output_to_source
        )
        record_execution(
            "amber_import",
            **{
                k: v
                for k, v in report.items()
                if k not in ("structure_indices", "effective", "forces")
            },
            effective={
                k: v for k, v in report["effective"].items() if not k.startswith("gb_")
            },
        )
    return {
        "system": model,
        "atom_map": mapping,
        "source_filename": str(path),
        "report": report,
    }
