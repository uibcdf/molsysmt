"""Transfer one additive AMBER potential without invoking an energy engine."""

from hashlib import sha256
from io import StringIO
from pathlib import Path

from depdigest import dep_digest

from molsysmt._private.argdigest import arg_digest
from molsysmt._private.mechanical_identity import json_sha256
from molsysmt._private.scientific_attribution import credit_executed_software
from molsysmt._private.smonitor import ArgumentError, StructuralInconsistencyError
from molsysmt._recorda import captures_outputs, record_execution, recorded_call

_CALLER = "molsysmt.third_party.parmed.get_particle_parameters"


def _rejection(error):
    if isinstance(error, StructuralInconsistencyError):
        return error.extra.get("amber_transfer", dict(reason="inconsistent_inventory"))
    if isinstance(error, ArgumentError):
        return dict(reason="invalid_input")
    if isinstance(error, OSError):
        return dict(reason="file_unavailable", source="prmtop")


def _load_prmtop(path, facts):
    """Hash and parse a single local snapshot with the dedicated AMBER reader."""
    from parmed.amber import LoadParm
    from parmed.exceptions import ParmedError

    data = Path(path).read_bytes()
    facts["file_sha256"] = sha256(data).hexdigest()
    try:
        if not data.startswith(b"%VERSION"):
            raise ValueError("Expected a tagged AMBER prmtop.")
        with StringIO(data.decode("ascii"), newline=None) as stream:
            return LoadParm(stream)
    except (
        ParmedError,
        ValueError,
        LookupError,
        AttributeError,
        TypeError,
        ArithmeticError,
    ) as cause:
        error = StructuralInconsistencyError(
            reason="Cannot parse the supplied AMBER prmtop.", caller=_CALLER
        )
        error.extra["amber_transfer"] = dict(reason="invalid_prmtop", **facts)
        raise error from cause


@recorded_call(_CALLER, "molecular_mechanics", rejection=_rejection)
@dep_digest("parmed")
@arg_digest(native_chemical_state=True)
def get_particle_parameters(
    molecular_system,
    amber_parameters,
    *,
    chemical_state="reference",
    match_terminal_caps=False,
    return_report=False,
    return_recorda=False,
    skip_digestion=False,
):
    """Reading AMBER particle parameters for one native chemical state.

    Parameters
    ----------
    molecular_system : molsysmt.MolSys
        Native atom inventory and chemical states. Coordinates are optional.
    amber_parameters : str, pathlib.Path or parmed.amber.AmberParm
        Local uncompressed ASCII prmtop, or a live ParmEd object whose
        effective coefficients may have been edited since reading the file.
    chemical_state : int or str, default='reference'
        State index or 'reference'. Its bonds must match the mapped endpoints.
    match_terminal_caps : bool, default=False
        Allow catalogued methyl names on complete ACE and NME groups.
        Exact names within each ordered group are required otherwise.
    return_report : bool, default=False
        Return the table and a report of the source, state, coverage,
        Lennard-Jones reconstruction errors, omitted fields and individual
        label translations.
    return_recorda : bool, default=False
        Pair the ordinary result with its Recorda operation view.
    skip_digestion : bool, default=False
        Skip argument digestion only for validated inputs.

    Returns
    -------
    dict or tuple
        Detached particle_parameters in ParmEd order with both atom maps.
        Masses use Da, charges elementary charge, lengths nm, angles radians
        and energies kJ/mol. With both options the result is
        ((table, report), view).

    Raises
    ------
    ArgumentError
        If the input forms, options or numerical parameters are invalid.
    StructuralInconsistencyError
        If assignments are incomplete, correspondence fails or the
        potential contains unsupported terms.
    OSError
        If the local file cannot be read.

    Notes
    -----
    This experimental adapter reads additive, nonperiodic 12–6 potentials
    with one massive particle per atom. It transfers explicit exceptions,
    harmonic bonds and angles and periodic torsions. It assigns no constraints
    or implicit solvent. The lennard_jones report compares the stored
    AMBER coefficients against mixing of the decoded types. It counts
    live atom differences separately. For each coefficient the limiting
    pair uses one-based AMBER type IDs. Differences within the input
    rounding allowance cannot rule out a small pair override.

    A matching graph cannot establish missing formal
    charges, bond orders or stereochemistry. Neither input is edited.
    Use molsysmt.set and MolSys.save_mechanical_parameters explicitly to
    keep the table on the same inventory and state.

    See Also
    --------
    molsysmt.third_party.parmed.build_structure_from_particle_parameters
    molsysmt.third_party.openmm.build_system_from_particle_parameters
    molsysmt.molecular_mechanics.check_particle_charge

    Examples
    --------
    >>> import molsysmt as msm
    >>> import parmed
    >>> parm = parmed.load_file(str(msm.systems["pentalanine"]["pentalanine.prmtop"]))
    >>> parm.strip([a.residue.name == "WAT" for a in parm.atoms])
    >>> parm.box = None
    >>> parm.remake_parm()
    >>> molsys = msm.build.build_peptide("AceAlaAlaAlaAlaAlaNme")
    >>> table, report = msm.third_party.parmed.get_particle_parameters(
    ...     molsys, parm, match_terminal_caps=True, return_report=True)
    >>> len(table["mass"]), report["n_label_translations"]
    (62, 7)
    >>> check = report["lennard_jones"]
    >>> check["n_type_pairs"], check["n_zero_pairs"], check["n_populated_types"]
    (45, 9, 7)
    >>> molsys.molecular_mechanics.n_particles is None
    True

    .. admonition:: User guide

       See :ref:`Tutorial_ParmEd_particle_transfer` for the supported profile.

    .. versionadded:: Unreleased
    """
    import parmed

    from molsysmt.chemical_states._chemical_graph import chemical_graph_digest
    from molsysmt.form.parmed_Structure._amber_parameters import (
        read_amber_particle_block,
    )
    from molsysmt.form.parmed_Structure._mechanical import UnsupportedParameterTerm
    from molsysmt.native import MolSys, _particle_parameters

    if (
        not isinstance(molecular_system, MolSys)
        or molecular_system.chemical_states is None
    ):
        raise ArgumentError(
            "molecular_system",
            caller=_CALLER,
            message="Supply a MolSys with chemical states.",
        )
    states = molecular_system.chemical_states
    index = states._resolve_index(
        states.reference_chemical_state_index
        if chemical_state == "reference"
        else chemical_state
    )
    is_file = isinstance(amber_parameters, (str, Path))
    facts = dict(
        source="prmtop" if is_file else "live_amberparm",
        parmed_version=parmed.__version__,
        chemical_state_index=index,
        match_terminal_caps=match_terminal_caps,
    )
    parm = _load_prmtop(amber_parameters, facts) if is_file else amber_parameters
    try:
        block, translations, verification = read_amber_particle_block(
            parm, molecular_system, index, match_terminal_caps=match_terminal_caps
        )
    except StructuralInconsistencyError as error:
        error.extra["amber_transfer"] = dict(reason="correspondence", **facts)
        raise
    except (ValueError, LookupError, TypeError, ArithmeticError) as cause:
        error = StructuralInconsistencyError(reason=str(cause), caller=_CALLER)
        if isinstance(cause, UnsupportedParameterTerm):
            facts.update(reason="unsupported_terms", family=cause.family, **cause.facts)
        else:
            facts.update(reason="invalid_assignment")
        error.extra["amber_transfer"] = facts
        raise error from cause

    table = _particle_parameters.public_values(block)
    credit_executed_software(
        "parmed", parmed.__version__, _CALLER, method=facts["source"]
    )
    if return_report or captures_outputs():
        facts.update(
            method="read",
            chemical_graph_sha256=chemical_graph_digest(
                molecular_system, index, include_template_names=True
            ),
            n_mapped_atoms=len(parm.atoms),
            **verification,
            n_label_translations=len(translations),
            label_translations_sha256=json_sha256(translations),
            omitted_fields=[
                "coordinates",
                "atom_ff_type",
                "formal_charge",
                "implicit_solvent",
                "execution_settings",
            ],
            **_particle_parameters.evidence(block, len(parm.atoms)),
        )
        record_execution("particle_transfer", **facts)
        if return_report:
            return table, dict(label_translations=translations, **facts)
    return table
