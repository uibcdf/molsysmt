"""Export the selected effective potential without assigning force-field types."""

from depdigest import dep_digest

from molsysmt._private.argdigest import arg_digest
from molsysmt._private.mechanical_identity import json_sha256
from molsysmt._private.scientific_attribution import credit_executed_software
from molsysmt._private.smonitor import (
    ArgumentError,
    NotCompatibleConversionError,
    StructuralInconsistencyError,
)
from molsysmt._recorda import captures_outputs, record_execution, recorded_call

_CALLER = "molsysmt.third_party.parmed.build_structure_from_particle_parameters"


def _rejection(error):
    if isinstance(error, ArgumentError):
        return dict(reason="invalid_input", argument=error.extra["argument"])
    if isinstance(error, (StructuralInconsistencyError, NotCompatibleConversionError)):
        return error.extra.get("parmed_export", dict(reason="inconsistent_inventory"))


def _select(source, table, state, position):
    """Resolve one explicit source without consulting unrelated working parameters."""
    from molsysmt.native import MolSys, _particle_parameters
    from molsysmt.native._mechanical_parameter_sets import resolve

    if not isinstance(source, MolSys):
        raise ArgumentError(
            "molecular_system", caller=_CALLER, message="Supply a native MolSys."
        )
    if (table is None) == (position is None):
        raise ArgumentError(
            "particle_parameters",
            caller=_CALLER,
            message="Supply exactly one of particle_parameters and parameter_set_index.",
        )
    if position is None:
        if source.topology is None or source.chemical_states is None:
            raise ArgumentError(
                "molecular_system",
                caller=_CALLER,
                message="Supply a MolSys with topology and chemical states.",
            )
        states = source.chemical_states
        index = states._resolve_index(
            states.reference_chemical_state_index
            if state in (None, "reference")
            else state
        )
        block = _particle_parameters.normalize(table, source.topology.n_atoms, _CALLER)
        return block, dict(
            source="particle_parameters",
            binding_status="unbound",
            chemical_state_index=index,
        )

    if state is not None:
        raise ArgumentError(
            "chemical_state",
            caller=_CALLER,
            message="A saved set selects its bound chemical state. Omit chemical_state.",
        )
    model, binding = resolve(source, position, caller=_CALLER)
    facts = dict(
        source="saved_parameter_set",
        parameter_set_index=position,
        chemical_state_index=binding["chemical_state_index"],
        binding_status=binding["status"],
        binding_sha256=binding["binding_sha256"],
    )
    if model is None or model._particle_parameters is None:
        reason = binding["reason"] or "missing_particle_parameters"
        error = StructuralInconsistencyError(
            reason=f"Cannot export saved parameters: {reason}.", caller=_CALLER
        )
        error.extra["parmed_export"] = dict(reason=reason, **facts)
        raise error
    return model._particle_parameters, facts


@recorded_call(_CALLER, "molecular_mechanics", rejection=_rejection)
@dep_digest("parmed")
@arg_digest(native_chemical_state=True, parameter_set_choice=True)
def build_structure_from_particle_parameters(
    molecular_system,
    particle_parameters=None,
    *,
    chemical_state=None,
    parameter_set_index=None,
    return_report=False,
    return_recorda=False,
    skip_digestion=False,
):
    """Building a ParmEd Structure from one native particle potential.

    Parameters
    ----------
    molecular_system : molsysmt.MolSys
        Source of ordered atoms, groups and chemical states.
    particle_parameters : dict or None, default=None
        Complete unit-bearing table for this atom axis. Supply either this
        table or parameter_set_index. Working parameters are never selected
        implicitly.
    chemical_state : int, 'reference' or None, default=None
        State index for a supplied table. None selects the reference state.
        Omit this argument for a saved set.
    parameter_set_index : int or None, default=None
        Zero-based index of a saved set on molecular_system. Its binding
        must still match the original chemical state and atom inventory.
    return_report : bool, default=False
        Return the structure and a report of the source, state, mapping,
        effective terms and omissions.
    return_recorda : bool, default=False
        Pair the ordinary result with its Recorda operation view.
    skip_digestion : bool, default=False
        Skip argument digestion only for validated inputs.

    Returns
    -------
    parmed.Structure or tuple
        Detached potential in native atom order without coordinates or box.
        ParmEd uses angstroms, kcal/mol, degrees for equilibrium angles
        and phases, and elementary charge. With both options the result
        is ((structure, report), view).

    Raises
    ------
    ArgumentError
        If the source choices conflict, a map is invalid or units disagree.
    StructuralInconsistencyError
        If the state or saved set is unavailable or the potential cannot
        be represented.
    NotCompatibleConversionError
        If ParmEd cannot preserve the required atom or bond attributes.

    Notes
    -----
    This experimental transfer requires one massive particle per atom,
    nonperiodic harmonic bonds and angles, proper or AMBER-style improper
    periodic torsions, Lorentz-Berthelot mixing and explicit exceptions.
    Declare empty constraint and virtual site inventories. Each covalent
    bond requires a numeric order and one harmonic stretch. The caller
    establishes the chemical applicability of a supplied table. A saved
    binding checks identity since storage. Neither route assigns AMBER
    atom types or prepares a prmtop.

    See Also
    --------
    molsysmt.third_party.parmed.get_particle_parameters
    molsysmt.third_party.openmm.build_system_from_particle_parameters

    Examples
    --------
    The only double bonds in this particular capped peptide are the
    six carbonyls. Declare their orders before transferring the table.

    >>> import molsysmt as msm
    >>> import parmed
    >>> parm = parmed.load_file(str(msm.systems["pentalanine"]["pentalanine.prmtop"]))
    >>> parm.strip([a.residue.name == "WAT" for a in parm.atoms])
    >>> parm.box = None
    >>> parm.remake_parm()
    >>> molsys = msm.build.build_peptide("AceAlaAlaAlaAlaAlaNme")
    >>> names = molsys.topology.atoms.atom_name
    >>> bonds = molsys.chemical_states.get_bonds()
    >>> orders = [2 if {names[i], names[j]} == {"C", "O"} else 1
    ...           for i, j in zip(bonds.atom1_index, bonds.atom2_index)]
    >>> orders.count(2)
    6
    >>> msm.set(molsys, element="bond", bond_type=["covalent"] * len(orders),
    ...         bond_order=orders)
    >>> table = msm.third_party.parmed.get_particle_parameters(
    ...     molsys, parm, match_terminal_caps=True)
    >>> result = msm.third_party.parmed.build_structure_from_particle_parameters(
    ...     molsys, table)
    >>> len(result.atoms), len(result.adjusts), result.coordinates is None
    (62, 310, True)

    .. admonition:: User guide

       See :ref:`Tutorial_ParmEd_particle_transfer` for the pentalanine
       bond assignments and saved-set checks.

    .. versionadded:: Unreleased
    """
    import parmed

    from molsysmt.chemical_states._chemical_graph import chemical_graph_digest
    from molsysmt.form.parmed_Structure._mechanical import UnsupportedParameterTerm
    from molsysmt.form.parmed_Structure._parameterized_structure import (
        build_parameterized_structure,
    )
    from molsysmt.native._particle_parameters import evidence

    block, facts = _select(
        molecular_system, particle_parameters, chemical_state, parameter_set_index
    )
    index = facts["chemical_state_index"]
    describe = return_report or captures_outputs()
    if describe:
        facts.update(
            method="build",
            parmed_version=parmed.__version__,
            chemical_graph_sha256=chemical_graph_digest(
                molecular_system, index, include_template_names=True
            ),
            connectivity_completeness=molecular_system.chemical_states._states[
                index
            ].connectivity_completeness,
            atom_to_particle_sha256=json_sha256(block["atom_to_particle"]),
            **evidence(block, molecular_system.topology.n_atoms),
        )
    try:
        target = build_parameterized_structure(molecular_system, block, index)
    except NotCompatibleConversionError as error:
        error.extra["parmed_export"] = dict(
            reason="unsupported_inventory",
            fields=list(error.extra["missing_arguments"]),
            **facts,
        )
        raise
    except UnsupportedParameterTerm as cause:
        error = StructuralInconsistencyError(reason=str(cause), caller=_CALLER)
        error.extra["parmed_export"] = dict(
            reason="unsupported_terms", family=cause.family, **facts
        )
        raise error from cause

    credit_executed_software("parmed", parmed.__version__, _CALLER, method="build")
    if describe:
        facts.update(
            output_order="atom",
            n_mapped_atoms=len(target.atoms),
            n_adjustments=len(target.adjusts),
            atom_ids_sha256=json_sha256([str(atom.number) for atom in target.atoms]),
            n_14_carriers=sum(not d.ignore_end for d in target.dihedrals),
            omitted_fields=[
                "coordinates",
                "box",
                "stereochemistry",
                "atoms_ff",
                "amber_atom_type_definitions",
                "implicit_solvent",
                "execution_settings",
            ],
        )
        record_execution("particle_transfer", **facts)
        if return_report:
            return target, facts
    return target
