"""Read one assigned OpenFF potential without running a dynamics engine."""

import numpy as np
from depdigest import dep_digest

from molsysmt._private.argdigest import arg_digest
from molsysmt._private.argdigest.argument._correspondence_axes import is_permutation
from molsysmt._private.atom_maps import map_sha256
from molsysmt._private.scientific_attribution import credit_executed_software
from molsysmt._private.smonitor import ArgumentError, StructuralInconsistencyError
from molsysmt._recorda import captures_outputs, record_execution, recorded_call

_CALLER = "molsysmt.third_party.openff.get_particle_parameters"


def _rejection(error):
    if isinstance(error, StructuralInconsistencyError):
        return error.extra.get("openff_transfer", dict(reason="inconsistent_inventory"))
    if isinstance(error, ArgumentError):
        return dict(reason="invalid_input", argument=error.extra["argument"])


def _charge_evidence(model):
    """Count validated base charge assignments separately from site increments."""
    library = sum(
        assignment.associated_handler == "LibraryCharges"
        for assignment in model["Electrostatics"].key_map.values()
    )
    preset = model.topology.n_atoms - library
    if not library:
        source = "preset_molecular_charges"
    elif not preset:
        source = "library_charges_and_site_increments"
    else:
        source = "preset_and_library_charges_with_site_increments"
    return dict(
        charge_source=source,
        n_preset_charge_atoms=preset,
        n_library_charge_atoms=library,
        virtual_site_exclusion_policy=model["VirtualSites"].exclusion_policy
        if library
        else None,
    )


def _working_charges(source, block):
    """Compare only available working values, which may belong to another model."""
    import pandas as pd

    charges = getattr(source.molecular_mechanics, "partial_charge", None)
    compared = different = 0
    if charges is not None:
        values = pd.array(charges, dtype="Float64").to_numpy(
            dtype=float, na_value=np.nan
        )
        known = np.isfinite(values)
        expected = block["charge"][block["atom_to_particle"]]
        compared = int(known.sum())
        different = int(np.count_nonzero(known & (np.abs(values - expected) > 1e-12)))
    return dict(n_compared=compared, n_different=different, tolerance_e=1e-12)


@recorded_call(_CALLER, "molecular_mechanics", rejection=_rejection)
@dep_digest("openff.interchange")
@arg_digest(native_chemical_state=True)
def get_particle_parameters(
    molecular_system,
    interchange,
    *,
    atom_to_particle,
    chemical_state="reference",
    return_report=False,
    return_recorda=False,
    skip_digestion=False,
):
    """Reading OpenFF Interchange particle parameters for one native chemical state.

    Parameters
    ----------
    molecular_system : molsysmt.MolSys
        Native inventory with complete connectivity and explicit hydrogen atoms.
        Coordinates are optional.
    interchange : openff.interchange.Interchange
        Nonperiodic SMIRNOFF potential with preset molecular charges,
        rigid water sites with library charges, or both.
    atom_to_particle : array-like of int
        Global zero-based Interchange atom index for each native atom in order.
        Supply a complete permutation, including when the order is identical.
        Include only atoms. Virtual sites follow the atoms in particle order.
    chemical_state : int or str, default='reference'
        State index or 'reference' for the chemical comparison.
    return_report : bool, default=False
        Return the table and evidence of the map, chemistry, working charge
        differences, constrained harmonic terms, interaction coverage and
        omitted fields.
    return_recorda : bool, default=False
        Pair the ordinary result with its Recorda operation view.
    skip_digestion : bool, default=False
        Skip argument digestion only for validated inputs.

    Returns
    -------
    dict or tuple
        Detached particle_parameters in Interchange order with both atom maps.
        The particle_to_atom entries for virtual sites are -1.
        Masses use Da, charges elementary charge, lengths nm, angles radians
        and energies kJ/mol. Both options give ((table, report), view).

    Raises
    ------
    ArgumentError
        If the inputs, map or options are invalid.
    StructuralInconsistencyError
        If the mapped chemistry disagrees or the potential is unsupported.

    Notes
    -----
    The caller identifies equivalent atoms and repeated molecules. The
    comparison checks stored chemistry, including declared stereochemistry.
    It cannot establish the identity of interchangeable atoms. Working
    partial charges may differ from the assigned potential. Neither input
    is updated. This experimental reader requires a nonperiodic,
    fixed-charge 12–6 model.

    Solutes require preset charges and complete valence collections.
    With virtual sites, each water requires library charges, three
    distances and one or two DivalentLonePair sites. The reader checks
    the effective charge of every particle and records the numbers of
    preset and library charges. Use atom_to_particle to place atoms and
    recompute sites before measuring energy or forces. Keep the assigned
    harmonic water terms when comparing a combined force field.

    Assigned SMIRNOFF distance constraints and all harmonic terms are
    retained independently. A constrained distance can differ from the
    equilibrium bond length. For a comparison with Interchange's OpenMM
    export, set add_constrained_forces=True. The default export can omit
    bonds and angles with fixed geometry and change the reported energy.
    Separate constraint annotations on the Toolkit topology are unsupported.

    See Also
    --------
    molsysmt.molecular_mechanics.check_particle_charge
    molsysmt.third_party.openmm.build_system_from_particle_parameters

    Examples
    --------
    These examples use the OpenFF Toolkit with RDKit, OpenFF Units,
    Interchange 0.5.5 or later and the indicated OFFXML force fields.
    A Toolkit Base installation alone can read molecules but cannot create
    the parameterized models used here.

    >>> import molsysmt as msm
    >>> import numpy as np
    >>> from openff.toolkit import ForceField, Molecule
    >>> from openff.units import unit
    >>> molecule = Molecule.from_smiles("CO")
    >>> molecule.partial_charges = np.zeros(molecule.n_atoms) * unit.elementary_charge
    >>> ff = ForceField("openff_unconstrained-2.3.0.offxml")
    >>> model = ff.create_interchange(molecule.to_topology(), charge_from_molecules=[molecule])
    >>> molsys = msm.convert(molecule)
    >>> table = msm.third_party.openff.get_particle_parameters(
    ...     molsys, model, atom_to_particle=np.arange(molecule.n_atoms))
    >>> table["particle_to_atom"].tolist()
    [0, 1, 2, 3, 4, 5]
    >>> molsys.molecular_mechanics.n_particles is None
    True

    A TIP4P-Ew water has three atoms and a fourth charge site.

    >>> water = Molecule.from_smiles("O")
    >>> model = ForceField("tip4p_ew-1.0.0.offxml").create_interchange(water.to_topology())
    >>> table = msm.third_party.openff.get_particle_parameters(
    ...     msm.convert(water), model, atom_to_particle=[0, 1, 2])
    >>> table["particle_to_atom"].tolist()
    [0, 1, 2, -1]

    .. admonition:: User guide

       See :ref:`Tutorial_OpenFF_particle_transfer` for the supported profile.

    .. versionadded:: Unreleased
    """
    import openff.interchange
    import openff.toolkit

    from molsysmt.chemical_states._chemical_graph import chemical_graph_digest
    from molsysmt.native import MolSys, _particle_geometry, _particle_parameters

    from ._correspondence import verify_correspondence
    from ._interchange import ChargeDisagreement, read_particle_block

    if (
        not isinstance(molecular_system, MolSys)
        or molecular_system.topology is None
        or molecular_system.chemical_states is None
    ):
        raise ArgumentError(
            "molecular_system",
            caller=_CALLER,
            message="Supply a MolSys with chemical states.",
        )
    if not is_permutation(atom_to_particle, molecular_system.topology.n_atoms):
        raise ArgumentError(
            "atom_to_particle",
            caller=_CALLER,
            message="Supply one distinct zero-based Interchange particle index for each native atom.",
        )
    states = molecular_system.chemical_states
    index = states._resolve_index(
        states.reference_chemical_state_index
        if chemical_state == "reference"
        else chemical_state
    )
    facts = dict(
        source="openff_interchange",
        interchange_version=openff.interchange.__version__,
        toolkit_version=openff.toolkit.__version__,
        chemical_state_index=index,
        map_source="caller",
    )
    stage = "invalid_assignment"
    try:
        block = read_particle_block(interchange)
        stage = "invalid_constraints"
        constrained = _particle_geometry.constrained_harmonics(block)
        stage = "correspondence"
        projected = verify_correspondence(
            molecular_system, index, interchange.topology, atom_to_particle
        )
        block["atom_to_particle"] = atom_to_particle.copy()
    except StructuralInconsistencyError as error:
        error.extra["openff_transfer"] = dict(reason=stage, **facts)
        raise
    except (
        ArgumentError,
        ValueError,
        LookupError,
        TypeError,
        ArithmeticError,
    ) as cause:
        if isinstance(cause, ChargeDisagreement):
            stage = "charge_disagreement"
            facts["interchange_particle_index"] = cause.index
            if cause.kind == "atom":
                facts["interchange_atom_index"] = cause.index
        error = StructuralInconsistencyError(reason=str(cause), caller=_CALLER)
        error.extra["openff_transfer"] = dict(reason=stage, **facts)
        raise error from cause

    table = _particle_parameters.public_values(block)
    credit_executed_software(
        "openff.interchange", openff.interchange.__version__, _CALLER, method="read"
    )
    if return_report or captures_outputs():
        count = len(block["atom_to_particle"])
        chemistry = projected.chemical_states._states[0]
        facts.update(
            method="read",
            constraint_policy="retain_all_assigned_terms",
            **_charge_evidence(interchange),
            **constrained,
            n_formal_charges_checked=count,
            n_bonds_checked=len(chemistry.bonds),
            n_atom_stereo_checked=int(
                chemistry.atom_attributes["stereochemistry"].count()
            ),
            n_bond_stereo_checked=int(chemistry.bonds["stereochemistry"].count())
            if "stereochemistry" in chemistry.bonds
            else 0,
            n_mapped_atoms=count,
            n_molecules=interchange.topology.n_molecules,
            atom_map_sha256=map_sha256(
                dict(
                    n_source_atoms=count,
                    output_to_source_atom_indices=table["particle_to_atom"][:count],
                )
            ),
            chemical_graph_sha256=chemical_graph_digest(molecular_system, index),
            interchange_graph_sha256=chemical_graph_digest(projected, 0),
            working_partial_charges=_working_charges(molecular_system, block),
            coulomb_scale_14=float(interchange["Electrostatics"].scale_14),
            lj_scale_14=float(interchange["vdW"].scale_14),
            omitted_fields=[
                "coordinates",
                "velocities",
                "parameter_ids",
                "model_recipe",
                "execution_settings",
            ],
            **_particle_parameters.evidence(block, count),
        )
        record_execution("particle_transfer", **facts)
        if return_report:
            return table, facts
    return table
