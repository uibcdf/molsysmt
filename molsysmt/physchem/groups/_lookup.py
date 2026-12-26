"""Shared per-group property-table lookup with dummy-group tolerance.

The ``physchem`` group functions map each group name to a value in a property
table (charge, hydrophobicity, polarity, ...). Systems built from dummy atoms
(coarse beads, alchemical placeholders, synthetic probe atoms such as TopoMT's
DFND ``AR``/``DUM`` catalog) carry group names that have no table entry. This
helper treats those dummy groups as chemically neutral instead of raising, so
``physchem`` functions can run over whole systems that contain dummy entries,
while genuine unknown groups still raise so real gaps are not masked.
"""

from molsysmt._private.smonitor import UnknownGroupInTableError

# Placeholder / dummy group names treated as chemically neutral.
NEUTRAL_GROUP_NAMES = {"DUM", "X"}


def group_table_value(
    values,
    group_name,
    neutral=0.0,
    table="property",
    caller=None,
    *,
    allow_placeholders=True,
):
    """
    Return the property value for ``group_name`` from a group table.


    Parameters
    ----------
    values : object
        Argument values.
    group_name : str
        Name of the chemical group (group).
    neutral : object, default=0.0
        Argument neutral.
    table : str, default='property'
        Name of the property table, used to say which one has no entry.
    caller : str, optional
        Qualified name of the public function to name in the failure.
    allow_placeholders : bool, default=True
        Whether unlisted DUM/X groups receive the explicit neutral value.
        False raises the same unknown-group diagnostic as other missing names.

    Returns
    -------
    float
        ``values[group_name.upper()]`` when present; ``neutral`` for permitted
        dummy groups. Set ``allow_placeholders=False`` for strict lookup.


    Raises
    ------
    UnknownGroupInTableError
        If ``group_name`` is neither in ``values`` nor a recognised dummy
        group.
    """
    key = group_name.upper()
    try:
        return values[key]
    except KeyError:
        if allow_placeholders and key in NEUTRAL_GROUP_NAMES:
            return neutral
        # Raising here is deliberate — see the module docstring: a genuine gap must
        # not be read as a neutral value. What is reported is not: the bare KeyError
        # named only the group, so it read as an internal defect rather than as a
        # system the caller has to decide about (uibcdf/molsysmt#179).
        raise UnknownGroupInTableError(
            group_name=group_name, table=table, caller=caller
        ) from None


def reference_population(
    molecular_system, element, selection, syntax, *, definition, interpretation, units
):
    """Resolve the population once for reference tables and optional Recorda evidence."""
    from molsysmt._recorda import captures_outputs, record_execution, record_selection
    from molsysmt.basic import get

    axis = "group" if element == "system" else element
    selection = "all" if element == "system" else selection
    options = dict(element=axis, selection=selection, syntax=syntax, group_name=True)
    if not captures_outputs():
        return get(molecular_system, **options)

    key = f"{axis}_index"
    result = get(molecular_system, **options, **{key: True}, output_type="dictionary")
    names = result["group_name"]
    record_selection("property_axis", **{f"{axis}_indices": result[key]})
    facts = dict(
        definition=definition,
        element=element,
        interpretation=interpretation,
        aggregation="lookup" if element == "group" else "sum",
        source_unit=units,
        unit_status="physical",
    )
    if definition == "collantes":
        # Report known discrepancies separately from the unresolved primary source.
        species = names if axis == "group" else (name for row in names for name in row)
        present = {str(name).upper() for name in species}
        eci = interpretation == "collantes_eci"
        disputed = {"ASN", "GLN", "LEU" if eci else "GLY"}
        facts.update(
            unit_status="compatibility_wrapper" if eci else "provisional",
            source_review="pending_primary_table",
            source_doi="10.1021/jm00014a022",
            disputed_group_names=sorted(disputed & present),
        )
    record_execution("reference_property", **facts)
    return names
