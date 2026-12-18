"""Declare physical adapter controls separately from execution settings."""

from copy import deepcopy

from molsysmt._private.mechanics_parameters import MECHANICS_FORMS
from molsysmt._private.smonitor import UnsupportedMechanicalControlError

SUPPORTED = (
    "forcefield",
    "water_model",
    "implicit_solvent",
    "constraints",
    "non_bonded_method",
    "switch_distance",
    "dispersion_correction",
    "ewald_error_tolerance",
)
_ASSIGNMENTS = ("partial_charge", "atom_ff_type", "particle_parameters")
UNSUPPORTED = (
    "cutoff_distance",
    "flexible_constraints",
    "rigid_water",
    "hydrogen_mass",
    "salt_concentration",
    "kappa",
    "solute_dielectric",
    "solvent_dielectric",
    *_ASSIGNMENTS,
)
PARAMETERIZED = {"openmm.System", "openmm.Context", "openmm.Simulation"}
CONSTRUCTION_TARGETS = {"openmm.System", "openmm.Context", "openmm.Simulation"}


def rejected_controls(error):
    """Expose only recognized control names on a rejected construction."""
    if isinstance(error, UnsupportedMechanicalControlError):
        names = error.extra.get("arguments")
        if isinstance(names, (list, tuple)):
            allowed = (
                *SUPPORTED,
                *UNSUPPORTED,
                "lennard_jones_parameters",
                "bond_mechanical_parameters",
                "angle_mechanical_parameters",
                "torsion_mechanical_parameters",
                "improper_mechanical_parameters",
                "urey_bradleys",
                "cmaps",
                "exceptions",
                "exclusions",
                "nbfix",
                "nrexcl",
                "combining_rule",
                "MolecularMechanics.formal_charge",
                "MolecularMechanicsDict.formal_charge",
            )
            return dict(
                reason="unsupported_mechanical_controls",
                fields=[name for name in allowed if name in names],
            )
    return None


def rejected_query(error):
    """Preserve model-selection evidence on failed energy and force queries."""
    extra = getattr(error, "extra", None) or {}
    if "particle_selection" in extra:
        return extra["particle_selection"]
    if "transfer_reason" in extra:
        return dict(reason=extra["transfer_reason"])
    if extra.get("argument") in (
        "parameter_set_index",
        "particle_parameters",
        "non_bonded_method",
    ):
        return dict(reason="invalid_input", argument=extra["argument"])
    return rejected_controls(error)


def forms(source):
    from molsysmt.basic import get_form

    result = get_form(source)
    return [result] if isinstance(result, str) else list(result)


def disclose_unused_parameters(source, *, caller):
    """Identify current assignments excluded by an independently chosen model."""
    from molsysmt._private.smonitor import UnusedMechanicalParametersWarning, warn
    from molsysmt.basic import has_attribute

    fields = [name for name in _ASSIGNMENTS if has_attribute(source, name)]
    if fields:
        warn(
            UnusedMechanicalParametersWarning(caller=caller, fields=fields),
            stacklevel=3,
        )
    return fields


def reject_unsupported(
    source, *, caller, overrides=None, supported=SUPPORTED, fresh_parameters=False
):
    from molsysmt.basic import has_attribute
    from molsysmt.native import MolecularMechanics, MolSys

    source_forms = forms(source)
    if PARAMETERIZED.intersection(source_forms):
        return
    overrides = overrides or {}
    unsupported = []
    for name in (*UNSUPPORTED, *SUPPORTED):
        if name in supported:
            continue
        # A fresh recipe replaces the source of particle data. It still
        # cannot apply a charge, type or particle override supplied by the caller.
        if fresh_parameters and name in _ASSIGNMENTS:
            if name in overrides:
                unsupported.append(name)
            continue
        if overrides.get(name) is not None or has_attribute(source, name):
            unsupported.append(name)
    parts = source if isinstance(source, (list, tuple)) else [source]
    for part, form in zip(parts, source_forms, strict=True):
        if form == "parmed.Structure" and not fresh_parameters:
            from molsysmt.form.parmed_Structure._projection import (
                construction_assignments,
            )

            for field in construction_assignments(part):
                if field not in unsupported:
                    unsupported.append(field)
        if form == "molsysmt.MolecularMechanicsDict" and has_attribute(
            part, "formal_charge"
        ):
            unsupported.append("MolecularMechanicsDict.formal_charge")
        mechanics = (
            part.molecular_mechanics
            if isinstance(part, MolSys)
            else part
            if isinstance(part, MolecularMechanics)
            else None
        )
        if mechanics is not None and mechanics.formal_charge is not None:
            unsupported.append("MolecularMechanics.formal_charge")
    if unsupported:
        raise UnsupportedMechanicalControlError(
            method="physical model construction", arguments=unsupported, caller=caller
        )

    return requested(source, overrides=overrides, caller=caller)[0]


def construction_carrier(source_forms, target):
    """Find a direct constructor that can consume the whole physical request."""
    from inspect import signature

    from molsysmt._private.smonitor import NotCompatibleConversionError
    from molsysmt.form import _dict_modules, load_converter

    carriers = [i for i, form in enumerate(source_forms) if form not in MECHANICS_FORMS]
    if len(carriers) == 1:
        form = source_forms[carriers[0]]
        module = _dict_modules[form]
        adapter = module._convert_to.get(target)
        if adapter is not None and form not in PARAMETERIZED:
            parameters = signature(load_converter(module, adapter)).parameters
            if set(SUPPORTED) <= parameters.keys():
                return carriers[0]
    raise NotCompatibleConversionError(
        source_forms,
        target,
        {"molecular_mechanics"},
        caller="molsysmt.convert",
        message=(
            "Supply one molecular source with a compatible model constructor "
            "alongside the mechanics settings. An existing parameterized model "
            "cannot consume a second physical request."
        ),
    )


def requested(
    source, overrides=None, caller="molsysmt.molecular_mechanics.get_model_recipe"
):
    from molsysmt._private.smonitor import ArgumentConflictError
    from molsysmt._recorda import record_selection
    from molsysmt.basic import get, has_attribute
    from molsysmt.configure import default_attribute

    overrides = overrides or {}
    items = source if isinstance(source, (tuple, list)) else (source,)
    result, defaults, providers = {}, {}, {}
    for name in SUPPORTED:
        # Resolve each setting independently in caller order. Keep competing
        # providers visible even when an explicit argument wins.
        stored = [i for i, item in enumerate(items) if has_attribute(item, name)]
        if stored and len(items) > 1:
            providers[name] = stored
        if name in overrides:
            value, origin = overrides[name], "argument"
        elif stored:
            value, origin = get(items[stored[-1]], **{name: True}), "stored"
        else:
            value, origin = default_attribute[name], "molsysmt_default"
        result[name] = dict(value=deepcopy(value), origin=origin)
        if not stored and name not in overrides:
            defaults[name] = value
    water, implicit = result["water_model"], result["implicit_solvent"]
    if water["value"] is not None and implicit["value"] is not None:
        water_explicit = water["origin"] != "molsysmt_default"
        implicit_explicit = implicit["origin"] != "molsysmt_default"
        if water_explicit and implicit_explicit:
            raise ArgumentConflictError(
                "water_model",
                "implicit_solvent",
                reason="The construction adapter requires one explicit solvent-model family.",
                caller=caller,
            )
        inactive = "implicit_solvent" if water_explicit else "water_model"
        entry = result[inactive]
        entry.update(
            inactive_default=entry["value"], value=None, origin="inapplicable_default"
        )
        defaults[inactive] = None
    if len(items) > 1:
        record_selection("control_providers", **providers)
    return result, defaults, providers


def context_request(source):
    """Resolve physical controls and missing conversion options together."""
    from molsysmt.basic import has_attribute
    from molsysmt.configure import default_attribute

    if PARAMETERIZED.intersection(forms(source)):
        controls, missing = {}, {}
    else:
        controls, missing, _ = requested(source)
    for name in ("integrator", "temperature", "friction", "time_step"):
        if not has_attribute(source, name):
            missing[name] = default_attribute[name]
    return controls, missing


def construct_context(
    source, *, platform, selection="all", syntax="MolSysMT", structure_indices="all"
):
    """Construct an evaluation Context using the caller's physical and structure scope."""
    from molsysmt.basic import convert

    _, defaults = context_request(source)
    return convert(
        source,
        to_form="openmm.Context",
        selection=selection,
        syntax=syntax,
        structure_indices=structure_indices,
        platform=platform,
        **defaults,
    )


def model_context(source, structure_indices, caller):
    """Read one physical construction context without a full modular trajectory."""
    import numpy as np

    from molsysmt._private.argdigest.argument._correspondence_axes import flat_axis
    from molsysmt._private.h5msm import modular_h5msm_dimensions
    from molsysmt._private.smonitor import ArgumentConflictError, ArgumentError
    from molsysmt._private.variables import is_all
    from molsysmt.basic import get, has_attribute

    parts = list(source) if isinstance(source, (list, tuple)) else [source]
    files = [
        (i, part, dims)
        for i, part in enumerate(parts)
        if (dims := modular_h5msm_dimensions(part)) is not None
    ]
    if len(files) > 1:
        raise ArgumentConflictError("molecular_system", "structures", caller=caller)
    count = files[0][2][1] if files else get(source, n_structures=True)
    if structure_indices is None:
        frames = [0] if count else []
    elif is_all(structure_indices):
        frames = list(range(count or 0))
    else:
        frames = flat_axis(structure_indices, "structure_indices", caller).tolist()
        if not frames or not count or any(v < 0 or v >= count for v in frames):
            raise ArgumentError(
                "structure_indices", value=structure_indices, caller=caller
            )
    if len(frames) > 1:
        raise ArgumentError("structure_indices", value=structure_indices, caller=caller)
    if files:
        i, filename, _ = files[0]
        if any(
            has_attribute(part, "coordinates") for j, part in enumerate(parts) if j != i
        ):
            raise ArgumentConflictError("molecular_system", "structures", caller=caller)
        from molsysmt.form._h5msm05_modular import _read_calculation_chemistry

        native, state = _read_calculation_chemistry(
            filename,
            chemical_state="structure" if frames else "reference",
            structure_indices=frames,
            include_structures=True,
            include_mechanics=True,
        )
        if frames and state != native.chemical_states.reference_chemical_state_index:
            raise ArgumentConflictError(
                "structures",
                "chemical_states",
                reason="Model construction requires the declared reference chemical state.",
                caller=caller,
            )
        parts[i] = native
        return (
            (parts if isinstance(source, (list, tuple)) else native),
            ([0] if frames else "all"),
            frames,
        )
    if frames and has_attribute(source, "n_chemical_states"):
        reference = get(source, reference_chemical_state_index=True)
        states = get(
            source, structure_indices=frames, structure_chemical_state_index=True
        )
        if any(not isinstance(v, (int, np.integer)) or v != reference for v in states):
            raise ArgumentConflictError(
                "structures",
                "chemical_states",
                reason="Model construction requires structures associated with the reference chemical state.",
                caller=caller,
            )
    return source, (frames if frames else "all"), frames


def make_recipe(molecular_system, structure_indices, engine):
    from molsysmt._private.smonitor import ArgumentError, NotImplementedMethodError
    from molsysmt.basic import convert

    caller = "molsysmt.molecular_mechanics.get_model_recipe"
    if engine != "OpenMM":
        raise NotImplementedMethodError(method=engine, caller=caller)
    import numpy as np
    import openmm

    from molsysmt._recorda import captures_outputs, record_execution
    from molsysmt.third_party.openmm._system_identity import system_sha256
    from molsysmt.third_party.openmm._system_inspection import (
        inspect_system,
        recorded_settings,
        supplied_system,
    )

    source_forms = forms(molecular_system)
    parameterized = PARAMETERIZED.intersection(source_forms)
    if parameterized:
        if structure_indices is not None:
            raise ArgumentError(
                "structure_indices", value=structure_indices, caller=caller
            )
        if len(source_forms) != 1:
            raise NotImplementedMethodError(
                method="composite parameterized model inspection", caller=caller
            )
        system = supplied_system(molecular_system, source_forms[0])
        controls, resources, consumed, providers = {}, [], [], {}
        source_frames = []
        provenance = "provided_parameterized_model"
    else:
        reject_unsupported(molecular_system, caller=caller)
        source, scope, source_frames = model_context(
            molecular_system, structure_indices, caller
        )
        controls, defaults, providers = requested(source)
        system = convert(
            source, to_form="openmm.System", structure_indices=scope, **defaults
        )
        from molsysmt.molecular_mechanics import get_engine_forcefield

        resources = get_engine_forcefield(
            controls["forcefield"]["value"],
            water_model=controls["water_model"]["value"],
            implicit_solvent=controls["implicit_solvent"]["value"],
            engine=engine,
        )
        consumed, provenance = list(SUPPORTED), "constructed_from_declared_controls"
    from molsysmt import __version__
    from molsysmt._private.scientific_attribution import executed_software_reference

    items = [executed_software_reference("openmm", openmm.__version__)]
    if provenance == "constructed_from_declared_controls" and controls[
        "implicit_solvent"
    ]["value"] in {"OBC1", "OBC2"}:
        from molsysmt._private.scientific_citations import ARTICLES

        article = deepcopy(ARTICLES["onufriev_2004"])
        items.append(
            dict(
                id="doi:" + article["doi"],
                type="article",
                **article,
                url="https://doi.org/" + article["doi"],
                roles=["scientific_criterion"],
            )
        )
    result = dict(
        schema="molsysmt.model_recipe@1",
        method="parameterized_model_inspection",
        requested=controls,
        control_providers=providers,
        consumed_controls=consumed,
        unsupported_controls=list(UNSUPPORTED),
        unsupported_legacy_annotations=["MolecularMechanics.formal_charge"],
        effective=inspect_system(system),
        provenance=provenance,
        source_structure_indices=np.asarray(source_frames, dtype=np.int64),
        resources=resources,
        software={"molsysmt": __version__, "openmm": openmm.__version__},
        attribution=dict(
            schema="molsysmt.scientific_attribution@1", target=caller, items=items
        ),
    )
    if captures_outputs():
        record_execution(
            "model_recipe",
            provenance=provenance,
            source_structure_indices=result["source_structure_indices"].tolist(),
            control_origins={key: entry["origin"] for key, entry in controls.items()},
            resources=resources,
            openmm_version=openmm.__version__,
            system_sha256=system_sha256(system),
            **recorded_settings(result["effective"]),
        )
    return result
