"""Use the original OpenMM graph for selection and projection when requested."""


def declared_openmm_inventory(
    item, source, selection, *, mask=None, fields=(), element="atom"
):
    """Use the declared graph for an edge-free provider's hierarchy or expression."""
    from molsysmt._private.variables import is_all
    from molsysmt.attribute import attributes

    expressions = [v for v in (selection, mask) if isinstance(v, str) and not is_all(v)]
    hierarchy = element in {"component", "molecule", "entity"} or any(
        name.startswith(("component_", "molecule_", "entity_"))
        or name in {"n_components", "n_molecules", "n_entities"}
        for name in fields
    )
    if not expressions and not hierarchy:
        return None
    topology = item if source == "openmm.Topology" else item.topology
    if topology.getNumBonds():
        return None
    # A plain inventory query must leave any live Context untouched.
    if not any("within" in expr for expr in expressions) and not any(
        n == "n_structures" or attributes[n]["runs_on_structures"] for n in fields
    ):
        from molsysmt.form.openmm_Topology._read_native import read_native

        return read_native(topology, get_missing_bonds=False, skip_digestion=True)

    from molsysmt.form import _dict_modules, load_converter

    adapter = _dict_modules[source]
    convert = load_converter(adapter, adapter._convert_to["molsysmt.MolSys"])
    return convert(item, get_missing_bonds=False, skip_digestion=True)


def declared_query(item, source, names, available, **options):
    """Keep missing source fields and live integrator settings out of the projection."""
    from molsysmt.basic import get

    runtime = (
        {"temperature", "integrator", "friction"}
        if source == "openmm.Simulation"
        else set()
    )
    fields = [n for n in names if available[n] and n not in runtime]
    if not fields:
        return None
    native = declared_openmm_inventory(
        item,
        source,
        options["selection"],
        mask=options["mask"],
        fields=fields,
        element=options["element"],
    )
    if native is None:
        return None
    values = get(
        native,
        **options,
        get_missing_bonds=False,
        output_type="dictionary",
        skip_digestion=True,
        **dict.fromkeys(fields, True),
    )
    # The provider counts the bonds of the selection once. The native
    # atom getter reports a count per occurrence. On this edge-free graph
    # every subset has the same bond count as the original topology.
    counts = {"n_bonds", "n_inner_bonds"}.intersection(values)
    if counts and options["element"] in ("atom", "system"):
        values.update(dict.fromkeys(counts, native.get(n_bonds=True)))
    if settings := [n for n in names if n in runtime]:
        values.update(
            get(
                item,
                structure_indices=options["structure_indices"],
                output_type="dictionary",
                skip_digestion=True,
                **dict.fromkeys(settings, True),
            )
        )
    return {n: values[n] if available[n] else None for n in names}
