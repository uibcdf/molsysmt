"""Delegate declared form queries through an explicit bounded native reader."""

import inspect

from molsysmt._private.argdigest import arg_digest


def group_atom_rows(form, item, indices, field):
    """Project reader atom fields by position in its consecutive group inventory."""
    import numpy as np

    from molsysmt._private.variables import is_all
    from molsysmt.form import _dict_modules
    from molsysmt.native._membership import lookup, pack

    if indices is None:
        return None
    adapter = _dict_modules[form]
    parents = np.asarray(
        adapter.get_group_index_from_atom(item, skip_digestion=True), dtype=np.intp
    )
    count = int(parents[-1]) + 1 if parents.size else 0
    selected = range(count) if is_all(indices) else indices
    if field == "n_atoms":
        counts = np.bincount(parents, minlength=count)
        return [int(counts[i]) for i in selected]
    packed = pack(parents, count)
    if field == "atom_index":
        return [lookup(i, packed).tolist() for i in selected]
    read = getattr(adapter, f"get_{field}_from_atom")
    values = read(item, skip_digestion=True)
    return [[values[j] for j in lookup(i, packed)] for i in selected]


def make_native_getter(name, target, form, read_source, *, module=None):
    """Preserve a known getter signature and validate once at the source boundary."""
    parameters = inspect.signature(target).parameters
    declaration = ", ".join(str(value) for value in parameters.values())
    arguments = ", ".join(
        "read_source(item)"
        if key == "item"
        else "skip_digestion=True"
        if key == "skip_digestion"
        else f"{key}={key}"
        for key in parameters
    )
    namespace = {
        "__name__": module
        or "molsysmt.form."
        + form.replace(".", "_", 1).replace(":", "_")
        + ".get_topological_attributes",
        "arg_digest": arg_digest,
        "target": target,
        "form": form,
        "read_source": read_source,
    }
    exec(
        f"@arg_digest(form=form)\ndef {name}({declaration}):\n"
        f"    return target({arguments})\n",
        namespace,
    )
    result = namespace[name]
    result.__doc__ = target.__doc__.replace("molsysmt.MolSys", form)
    return result


def make_routed_getter(name, target, form, route, *, module=None):
    """Validate an adapter signature once before schema-aware dispatch."""
    parameters = inspect.signature(target).parameters
    declaration = ", ".join(str(value) for value in parameters.values())
    arguments = ", ".join(
        f"{key}={key}" for key in parameters if key not in {"item", "skip_digestion"}
    )
    namespace = {
        "__name__": target.__module__ if module is None else module,
        "arg_digest": arg_digest,
        "route": route,
        "target": target,
        "form": form,
    }
    exec(
        f"@arg_digest(form=form)\ndef {name}({declaration}):\n"
        f"    return route(target, item, {arguments})\n",
        namespace,
    )
    result = namespace[name]
    result.__doc__ = target.__doc__
    return result


def entry_inventory_getters(form, entry, attributes):
    """Bind the supported native inventory levels with their public signatures."""
    from .molsysmt_MolSys import get_topological_attributes as native

    getters = {}
    for name in native.__all__:
        attribute, _ = name[4:].rsplit("_from_", 1)
        # The charge getter historically belongs to the structural module.
        if attributes.get(attribute) and attribute != "formal_charge":
            getters[name] = make_native_getter(
                name, getattr(native, name), form, entry.native
            )
    return getters


_METADATA = {
    "get_n_structures_from_system",
    "get_structure_id_from_system",
    "get_time_from_system",
    "get_box_from_system",
    "get_n_bioassemblies_from_system",
}
_GETTERS = [
    "get_coordinates_from_atom",
    "get_occupancy_from_atom",
    "get_alternate_location_from_atom",
    "get_b_factor_from_atom",
    "get_formal_charge_from_atom",
    "get_partial_charge_from_atom",
    "get_n_structures_from_system",
    "get_coordinates_from_system",
    "get_box_from_system",
    "get_time_from_system",
    "get_structure_id_from_system",
    "get_bioassembly_from_system",
    "get_n_bioassemblies_from_system",
    "get_alternate_location_from_system",
]


def entry_structure_getters(form, entry, module):
    """Use the original metadata routes and one aligned projection per query."""
    from . import molsysmt_MolSys as native

    def metadata(target, item, **kwargs):
        from . import mmcif_PdbxContainers_DataContainer as reader

        return getattr(reader, target.__name__)(
            entry.container(item), skip_digestion=True, **kwargs
        )

    getters = {}
    for name in _GETTERS:
        target = getattr(native, name)
        if name in _METADATA:
            getters[name] = make_routed_getter(
                name, target, form, metadata, module=module
            )
        else:
            getters[name] = make_native_getter(
                name, target, form, entry.native, module=module
            )
    return getters


def sequence_file_getters(fmt, module):
    """Expose the same inventory operations on FASTA and PIR files."""
    from depdigest import dep_digest

    from ._sequence_records import _doc, _read, record_queries

    def route(target, item, **kwargs):
        return _read(item, target, fmt, **kwargs)

    getters = {}
    for target, attribute, element in record_queries():
        name = target.__name__
        getter = make_routed_getter(name, target, f"file:{fmt}", route, module=module)
        getter.__doc__ = _doc(fmt, name, attribute, element)
        getters[name] = dep_digest("Bio")(getter)
    return getters
