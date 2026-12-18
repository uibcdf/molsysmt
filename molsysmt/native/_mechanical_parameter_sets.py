"""Bind complete native working sets to state-specific, ordered chemical data."""

import json
from copy import deepcopy
from hashlib import sha256
from types import SimpleNamespace

import numpy as np
import pandas as pd

from molsysmt._private.mechanics_parameters import ATOM_UNITS, SETTING_UNITS, SETTINGS
from molsysmt._private.smonitor import ArgumentError, StructuralInconsistencyError
from molsysmt._recorda import record_execution

_SCHEMA = "molsysmt.mechanical_parameter_set@1"
_SAVE = "molsysmt.native.MolSys.save_mechanical_parameters"
_GET = "molsysmt.native.MolSys.get_mechanical_parameters"


def _hash(value):
    return sha256(
        json.dumps(
            value, sort_keys=True, separators=(",", ":"), allow_nan=False
        ).encode()
    ).hexdigest()


def _binding_digest(binding):
    data = {k: v for k, v in binding.items() if k != "binding_sha256"}
    data["source_atom_indices"] = binding["source_atom_indices"].tolist()
    return _hash(data)


def _source(source, index):
    from molsysmt.chemical_states._chemical_graph import chemical_graph_digest

    state = source.chemical_states._states[index]
    column = state.atom_attributes.get("formal_charge")
    charges = (
        None
        if column is None
        else tuple(None if pd.isna(value) else int(value) for value in column)
    )
    ids = [
        None if pd.isna(value) else str(value)
        for value in source.topology.atoms["atom_id"]
    ]
    return {
        "chemical_state_index": index,
        "chemical_state_id": None if state.state_id is None else str(state.state_id),
        "n_atoms": source.topology.n_atoms,
        "atom_ids_sha256": _hash(ids),
        "chemical_graph_sha256": chemical_graph_digest(
            source, index, include_template_names=True
        ),
        "source_formal_charge": charges,
    }


def _values_digest(parameters, count):
    from molsysmt import pyunitwizard as puw

    from .molecular_mechanics import _normalize_parameter

    values = {}
    for name in SETTINGS:
        value = _normalize_parameter(name, getattr(parameters, name), None, _SAVE)
        if name in SETTING_UNITS and value is not None:
            value = float(puw.get_value(value, to_unit=SETTING_UNITS[name]))
        values[name] = value
    table = parameters.atoms_ff
    if table is not None:
        if (
            not table.index.equals(pd.RangeIndex(count))
            or not table.columns.is_unique
            or not set(table) <= ATOM_UNITS.keys()
        ):
            raise ValueError("Mechanical rows must use the complete ordered atom axis.")
        for name in table:
            column = _normalize_parameter(
                name, table[name].to_numpy(dtype=object), count, _SAVE
            )
            values[name] = column.to_numpy(dtype=object, na_value=None).tolist()
    if parameters._particle_parameters is not None:
        from ._particle_parameters import evidence

        values["particle_parameters"] = evidence(parameters._particle_parameters, count)
    return _hash(values)


def validate_snapshot(binding, parameters, count):
    """Validate stored evidence independently of any currently attached chemistry."""
    from .molecular_mechanics import MolecularMechanics

    if type(binding) is not dict or set(binding) != {
        "schema",
        "chemical_state_index",
        "chemical_state_id",
        "n_atoms",
        "atom_ids_sha256",
        "chemical_graph_sha256",
        "source_formal_charge",
        "parameters_sha256",
        "binding_sha256",
        "source_atom_indices",
    }:
        raise ValueError("Invalid mechanical parameter binding fields.")
    if (
        binding["schema"] != _SCHEMA
        or type(binding["n_atoms"]) is not int
        or binding["n_atoms"] != count
        or count <= 0
        or type(binding["chemical_state_index"]) is not int
        or binding["chemical_state_index"] < 0
        or (
            binding["chemical_state_id"] is not None
            and type(binding["chemical_state_id"]) is not str
        )
    ):
        raise ValueError("Invalid mechanical parameter scope.")
    mapping = binding["source_atom_indices"]
    if (
        type(mapping) is not np.ndarray
        or mapping.dtype != np.int64
        or mapping.shape != (count,)
        or np.any(mapping < 0)
        or np.any(mapping >= count)
        or not np.all(np.bincount(mapping, minlength=count) == 1)
    ):
        raise ValueError("Saved parameters require a complete atom bijection.")
    charges = binding["source_formal_charge"]
    if charges is not None and (
        type(charges) is not tuple
        or len(charges) != count
        or any(q is not None and type(q) is not int for q in charges)
    ):
        raise ValueError("Invalid source formal charges.")
    for field in (
        "atom_ids_sha256",
        "chemical_graph_sha256",
        "parameters_sha256",
        "binding_sha256",
    ):
        digest = binding[field]
        if (
            type(digest) is not str
            or len(digest) != 64
            or set(digest) - set("0123456789abcdef")
        ):
            raise ValueError(f"Invalid parameter set digest {field!r}.")
    if (
        type(parameters) is not MolecularMechanics
        or parameters._parameter_sets is not None
        or binding["parameters_sha256"] != _values_digest(parameters, count)
        or binding["binding_sha256"] != _binding_digest(binding)
    ):
        raise ValueError("Invalid mechanical parameter snapshot or binding digest.")


def _view(source, parameters):
    return SimpleNamespace(
        topology=source.topology,
        chemical_states=source.chemical_states,
        molecular_mechanics=parameters,
        structures=None,
        get_n_atoms=source.get_n_atoms,
    )


def _check_reports(source, parameters, index):
    """Check assignments on their own state without requiring a particular pose."""
    from molsysmt._private.autodock_assignment import validate_assignment as check_types
    from molsysmt._private.partial_charges import validate_assignment as check_charges

    view = _view(source, parameters)
    check_charges(view)
    if parameters.atom_type_assignment is not None:
        report = parameters.atom_type_assignment
        check_types(
            view, report.get("typing_scheme") if isinstance(report, dict) else None
        )
    for report in (
        parameters.partial_charge_assignment,
        parameters.atom_type_assignment,
    ):
        if report is not None and report["chemical_state_index"] != index:
            raise StructuralInconsistencyError(
                reason="Saved assignments must belong to the requested chemical state.",
                caller=_SAVE,
            )


def _record(action, report):
    # Keep the full formal-charge vector and atom map in the caller's report.
    record_execution(
        "mechanical_parameter_set",
        action=action,
        **{
            key: value
            for key, value in report.items()
            if key
            not in {"source_formal_charge", "source_atom_indices", "chemical_state_id"}
        },
    )


def save(source, chemical_state):
    from ._copy import _clone
    from .molecular_mechanics import MolecularMechanics

    states, domain = source.chemical_states, source.molecular_mechanics
    count = source._get_n_atoms()
    if (
        source.topology is None
        or states is None
        or not count
        or states.n_atoms != count
        or type(domain) is not MolecularMechanics
        or set(vars(domain)) != set(vars(MolecularMechanics()))
    ):
        raise StructuralInconsistencyError(
            reason="Supply a common nonempty Topology, ChemicalStates and native mechanics domain.",
            caller=_SAVE,
        )
    index = states._resolve_index(
        None if chemical_state == "reference" else chemical_state
    )
    if domain._particle_parameters is None and not any(
        value is not None
        for name, value in domain.to_dict().items()
        if name != "formal_charge"
    ):
        raise StructuralInconsistencyError(
            reason="Supply mechanical settings or assignments before saving.",
            caller=_SAVE,
        )
    # Cloning the entire archive for every append would recursively duplicate history.
    parameters = _clone(domain, {}, exclude=("_parameter_sets",))
    parameters._parameter_sets = None
    binding = dict(
        schema=_SCHEMA,
        source_atom_indices=np.arange(count, dtype=np.int64),
        **_source(source, index),
    )
    formal = parameters.formal_charge
    if formal is not None and any(
        not pd.isna(q)
        and (
            binding["source_formal_charge"] is None
            or i >= count
            or q != binding["source_formal_charge"][i]
        )
        for i, q in enumerate(formal)
    ):
        raise StructuralInconsistencyError(
            reason="Legacy mechanics formal charges disagree with the selected chemical state.",
            caller=_SAVE,
        )
    try:
        binding["parameters_sha256"] = _values_digest(parameters, count)
    except ValueError as error:
        raise StructuralInconsistencyError(reason=str(error), caller=_SAVE) from error
    _check_reports(source, parameters, index)
    binding["binding_sha256"] = _binding_digest(binding)
    position = domain.n_parameter_sets
    domain._parameter_sets = (*(domain._parameter_sets or ()), (binding, parameters))
    _record("save", dict(binding, parameter_set_index=position, status="saved"))
    return position


def _compare(source, binding, parameters):
    count = binding["n_atoms"]
    try:
        validate_snapshot(binding, parameters, count)
    except (ValueError, ArgumentError):
        return "invalid", "changed_snapshot"
    index = binding["chemical_state_index"]
    if source.topology is None or source.chemical_states is None:
        return "unavailable", "missing_source_domain"
    if index >= source.chemical_states.n_chemical_states:
        return "unavailable", "missing_chemical_state"
    if source.topology.n_atoms != count or source.chemical_states.n_atoms != count:
        return "stale", "changed_atom_axis"
    current = _source(source, index)
    for name, reason in (
        ("atom_ids_sha256", "changed_atom_axis"),
        ("chemical_state_id", "changed_chemical_state_id"),
        ("source_formal_charge", "changed_formal_charge"),
        ("chemical_graph_sha256", "changed_chemical_graph"),
    ):
        if binding[name] != current[name]:
            if (
                name == "chemical_graph_sha256"
                and source.topology.atoms["atom_type"].isna().any()
            ):
                # Earlier snapshots serialized missing elements as "<NA>" or NaN.
                from molsysmt.chemical_states._chemical_graph import (
                    chemical_graph_digest,
                )

                if any(
                    binding[name]
                    == chemical_graph_digest(
                        source,
                        index,
                        include_template_names=True,
                        _missing_element=missing,
                    )
                    for missing in ("<NA>", np.nan)
                ):
                    continue
            return "stale", reason
    try:
        _check_reports(source, parameters, index)
    except StructuralInconsistencyError:
        return "invalid", "invalid_assignment"
    return "matched", None


def resolve(source, position, *, caller):
    """Borrow a checked set for internal reads. Never expose the stored object."""
    sets = getattr(source.molecular_mechanics, "_parameter_sets", None) or ()
    if position is None and len(sets) == 1:
        position = 0
    if (position is None and sets) or (position is not None and position >= len(sets)):
        raise ArgumentError(
            "parameter_set_index",
            value=position,
            caller=caller,
            message="Choose one saved set with its zero-based parameter_set_index.",
        )
    result = None
    if position is None:
        report = dict(
            schema=_SCHEMA,
            status="unavailable",
            reason="missing_parameter_set",
            parameter_set_index=None,
        )
    else:
        binding, parameters = sets[position]
        status, reason = _compare(source, binding, parameters)
        report = dict(
            deepcopy(binding),
            parameter_set_index=position,
            status=status,
            reason=reason,
        )
        if status == "matched":
            result = parameters
    return result, report


def select_particles(source, table, state, position, *, caller):
    """Resolve one explicit source without consulting unrelated working parameters."""
    from molsysmt.native import MolSys, _particle_parameters

    if not isinstance(source, MolSys):
        raise ArgumentError(
            "molecular_system", caller=caller, message="Supply a native MolSys."
        )
    if (table is None) == (position is None):
        raise ArgumentError(
            "particle_parameters",
            caller=caller,
            message="Supply exactly one of particle_parameters and parameter_set_index.",
        )
    if position is None:
        if source.topology is None or source.chemical_states is None:
            raise ArgumentError(
                "molecular_system",
                caller=caller,
                message="Supply a MolSys with topology and chemical states.",
            )
        states = source.chemical_states
        index = states._resolve_index(
            states.reference_chemical_state_index
            if state in (None, "reference")
            else state
        )
        block = _particle_parameters.normalize(table, source.topology.n_atoms, caller)
        return block, dict(
            source="particle_parameters",
            binding_status="unbound",
            chemical_state_index=index,
        )

    if state is not None:
        raise ArgumentError(
            "chemical_state",
            caller=caller,
            message="A saved set selects its bound chemical state. Omit chemical_state.",
        )
    model, binding = resolve(source, position, caller=caller)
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
            reason=f"Cannot use saved parameters: {reason}.", caller=caller
        )
        error.extra["particle_selection"] = dict(reason=reason, **facts)
        raise error
    return model._particle_parameters, facts


def retrieve(source, position, return_report):
    parameters, report = resolve(source, position, caller=_GET)
    result = None if parameters is None else parameters.copy()
    _record("get", report)
    if return_report:
        return result, report
    if result is None:
        raise StructuralInconsistencyError(
            reason=f"Cannot recover saved parameters: {report['reason']}.", caller=_GET
        )
    return result


def permute_sets(source, output, order):
    """Transport verified values by a full bijection and compose their original maps."""
    from molsysmt._private.autodock_assignment import (
        project_assignment as project_types,
    )
    from molsysmt._private.partial_charges import project_assignment as project_charges

    from ._particle_parameters import permute

    saved = []
    for binding, parameters in source.molecular_mechanics._parameter_sets:
        status, reason = _compare(source, binding, parameters)
        if status != "matched":
            raise StructuralInconsistencyError(
                reason=f"Cannot rebind a saved parameter set during permutation: {reason}.",
                caller="molsysmt.permute_atoms",
            )
        transported = parameters.copy()
        permute(transported, order)
        if parameters.atoms_ff is not None:
            transported.atoms_ff = parameters.atoms_ff.iloc[order].reset_index(
                drop=True
            )
        before, after = _view(source, parameters), _view(output, transported)
        project_charges(before, after, order)
        project_types(before, after, order)
        current = dict(
            schema=_SCHEMA,
            source_atom_indices=binding["source_atom_indices"][order],
            parameters_sha256=_values_digest(transported, len(order)),
            **_source(output, binding["chemical_state_index"]),
        )
        current["binding_sha256"] = _binding_digest(current)
        saved.append((current, transported))
    output.molecular_mechanics._parameter_sets = tuple(saved)


def _record_inventory_drop(domain, fields, *, reason="changed_atom_inventory", **scope):
    record_execution(
        "mechanical_inventory_drop",
        fields=fields,
        n_particles=domain.n_particles,
        n_parameter_sets=domain.n_parameter_sets,
        reason=reason,
        **scope,
    )


def drop_sets(domain, caller):
    """Do not transfer a complete-system binding to a different atom inventory."""
    from molsysmt._private.smonitor import StructuralAttributeDropWarning, warn

    dropped = inventory_fields(domain)
    if dropped:
        warn(
            StructuralAttributeDropWarning(attributes=dropped, caller=caller),
            stacklevel=3,
        )
        _record_inventory_drop(domain, dropped)
        domain._parameter_sets = None
        domain._particle_parameters = None


def inventory_fields(domain):
    """Identify whole-inventory data that require an explicit joint model."""
    fields = []
    if getattr(domain, "n_parameter_sets", 0):
        fields.append("parameter_sets")
    if getattr(domain, "n_particles", None) is not None:
        fields.append("particle_parameters")
    return fields


_ATOM_STORAGE = ("atoms_ff", "partial_charge_assignment", "atom_type_assignment")


def atom_bound_fields(domain):
    """Name all stored data tied to the original atom inventory."""
    fields = [name for name in _ATOM_STORAGE if getattr(domain, name, None) is not None]
    return fields + inventory_fields(domain)


def copy_for_expansion(domain):
    """Keep independent settings without copying then discarding large atom data."""
    from ._copy import _clone

    if domain is None:
        return None
    excluded = (*_ATOM_STORAGE, "_parameter_sets", "_particle_parameters")
    output = _clone(domain, {}, exclude=excluded)
    for name in excluded:
        setattr(output, name, None)
    dropped = inventory_fields(domain)
    if dropped:
        _record_inventory_drop(domain, dropped)
    return output
