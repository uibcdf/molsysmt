"""Transfer independent requests once, after construction of the final inventory."""

from copy import deepcopy
from types import SimpleNamespace

from molsysmt._private.mechanics_parameters import ATOM_UNITS, SETTINGS
from molsysmt._private.smonitor import StructuralAttributeDropWarning, warn
from molsysmt._recorda import captures_outputs, record_execution, record_selection
from molsysmt.native import MolecularMechanics, MolecularMechanicsDict, MolSys
from molsysmt.native._mechanical_parameter_sets import atom_bound_fields
from molsysmt.native.molecular_mechanics import _normalize_parameter
from molsysmt.native.molecular_mechanics_dict import _encode_mechanics

_IMPLICIT = {
    "implicit_solvent",
    "salt_concentration",
    "kappa",
    "solute_dielectric",
    "solvent_dielectric",
}


def mechanical_inputs(source):
    """Identify source positions whose native mechanics can be inspected directly."""
    from molsysmt.form.molsysmt_MolecularMechanicsDict import is_form

    inputs = source if isinstance(source, (list, tuple)) else [source]
    return {
        index: item
        for index, item in enumerate(inputs)
        if isinstance(item, (MolSys, MolecularMechanics)) or is_form(item)
    }


def _inventory(item, caller):
    """Read scalar requests and inventory sizes without copying models or snapshots."""
    if isinstance(item, MolSys):
        item = item.molecular_mechanics
    if item is None:
        return {}, [], None, 0
    if isinstance(item, MolecularMechanics):
        settings = vars(item)
    elif isinstance(item, MolecularMechanicsDict):
        from molsysmt.form.molsysmt_MolecularMechanicsDict._access import read

        settings = {name: read(item, name) for name in SETTINGS}
        item = SimpleNamespace(
            **item.data,
            n_particles=read(item, "n_particles"),
            n_parameter_sets=read(item, "n_parameter_sets"),
        )
    else:
        requests = {
            name: _normalize_parameter(name, value, None, caller)
            for name, value in item.items()
            if name in SETTINGS and value is not None
        }
        fields = (
            ["atoms_ff"] if any(item.get(k) is not None for k in ATOM_UNITS) else []
        )
        return requests, fields, None, 0
    requests = {
        name: settings[name] for name in SETTINGS if settings.get(name) is not None
    }
    return requests, atom_bound_fields(item), item.n_particles, item.n_parameter_sets


def _deliver(target, requests, original):
    """Rebuild a settings-only result, retaining the input dictionary representation."""
    domain = MolecularMechanics(**deepcopy(requests))
    if isinstance(target, MolSys):
        target.molecular_mechanics = domain
        return target
    if isinstance(target, MolecularMechanics):
        return domain
    if isinstance(original, MolecularMechanicsDict):
        return _encode_mechanics(domain)
    return domain.to_dict()


def atom_count(system):
    """Use one in-memory carrier, avoiding file reads and multi-target queries."""
    from molsysmt.basic import get, get_form

    items = system if isinstance(system, (list, tuple)) else [system]
    for item in items:
        if isinstance(item, MolSys):
            return item._get_n_atoms()
        if get_form(item) in {
            "molsysmt.Topology",
            "openmm.Modeller",
            "openmm.Topology",
        }:
            return get(item, n_atoms=True)
    return None


def transfer_after_rebuild(
    source, output, *, engine, caller, explicit_water_model=None
):
    """Keep companion ownership on a round trip and resolve settings on a single MolSys."""
    from molsysmt.basic import get_form

    inputs = mechanical_inputs(source)
    if not inputs:
        return []
    aligned = isinstance(output, list) and get_form(source) == get_form(output)
    requests, providers, dropped = {}, {}, set()
    particles, saved = [], []
    for index, item in inputs.items():
        values, fields, count, sets = _inventory(item, caller)
        for name in (*values, *fields):
            providers.setdefault(name, []).append(index)
        if count is not None:
            particles.append(count)
        if sets:
            saved.append(sets)
        dropped.update(fields)
        if explicit_water_model is not None:
            # Implicit salt concentration is independent of the added ions.
            excluded = _IMPLICIT.intersection(values)
            if values.get("water_model", explicit_water_model) != explicit_water_model:
                excluded.add("water_model")
            for name in excluded:
                del values[name]
            dropped.update(excluded)
        if aligned:
            output[index] = _deliver(output[index], values, item)
        requests.update(values)

    if not providers:
        return []
    if not aligned:
        targets = output if isinstance(output, list) else [output]
        for target in targets:
            if isinstance(target, MolSys):
                _deliver(target, requests, source)
            else:
                dropped.update(requests)
    record_selection("mechanical_sources", **providers)
    if not dropped:
        return []
    fields = sorted(dropped)
    warn(
        StructuralAttributeDropWarning(
            attributes=fields, caller=caller, supports_strict=False
        ),
        stacklevel=3,
    )
    if captures_outputs():
        record_execution(
            "mechanical_inventory_drop",
            fields=fields,
            reason="explicit_solvation"
            if explicit_water_model is not None
            else "external_topology_rebuild",
            engine=engine,
            n_source_atoms=atom_count(source),
            n_output_atoms=atom_count(output),
            n_particles=particles[0] if len(particles) == 1 else None,
            n_parameter_sets=sum(saved) if len(saved) <= 1 else None,
        )
    return fields
