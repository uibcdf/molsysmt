"""Resolve resident documents to their native owners for traversal."""

_COORDINATE_FILES = (
    "file:gro",
    "molsysmt.GROFileHandler",
    "file:pdb",
    "file:pdb.gz",
    "molsysmt.PDBFileHandler",
)

ITERATION_TARGETS = {
    **dict.fromkeys(_COORDINATE_FILES, "molsysmt.MolSys"),
    "string:pdb_id": "molsysmt.MolSys",
    "string:alphafold_id": "molsysmt.MolSys",
    "file:prmtop": "molsysmt.MolSys",
    "openmm.AmberPrmtopFile": "molsysmt.MolSys",
    "molsysmt.ViewerJSON": "molsysmt.MolSys",
    "molsysviewer.View": "molsysmt.MolSys",
    "biopython.PDBStructure": "molsysmt.MolSys",
    "file:molsys_yaml": "molsysmt.MolSys",
    "file:topology_yaml": "molsysmt.Topology",
    "file:structures_yaml": "molsysmt.Structures",
    "molsysmt.MolSysDict": "molsysmt.MolSys",
    "molsysmt.MolSysBuilder": "molsysmt.MolSys",
    "molsysmt.TopologyDict": "molsysmt.Topology",
    "molsysmt.StructuresDict": "molsysmt.Structures",
}


def iteration_source(
    molecular_system,
    *,
    element="atom",
    attributes=(),
    selection="all",
    structure_indices=None,
    _part=False,
):
    """Decode once per cursor, including declarative parts of a composite."""
    from molsysmt._private.sequence_conversion import RECORD_INVENTORIES
    from molsysmt.basic import convert, get_form

    if isinstance(molecular_system, (list, tuple)):
        return type(molecular_system)(
            iteration_source(
                item,
                element=element,
                attributes=attributes,
                selection=selection,
                _part=True,
            )
            for item in molecular_system
        )
    source = get_form(molecular_system)
    if not _part and source in RECORD_INVENTORIES:
        from ._sequence_records import check_record_query
        from ._sequence_topology import require_no_structures

        if structure_indices is not None:
            require_no_structures(
                structure_indices, caller="molsysmt.Iterator", form=source
            )
        check_record_query(source, element, attributes, cursor=True)
        return molecular_system
    target = ITERATION_TARGETS.get(source)
    if target is None:
        return molecular_system
    if source == "molsysmt.MolSysBuilder" and attributes:
        # Field cursors read pending assignments. Only a system output finalizes them.
        return molecular_system._query_view()
    if source in _COORDINATE_FILES and attributes:
        from molsysmt._private.variables import is_all
        from molsysmt.attribute import bonds_are_required_to_get_attribute

        # A free selection expression may refer to a chemical component.
        needs_graph = (isinstance(selection, str) and not is_all(selection)) or any(
            bonds_are_required_to_get_attribute(name, element, skip_digestion=True)
            for name in attributes
        )
        return convert(molecular_system, to_form=target, get_missing_bonds=needs_graph)
    return convert(molecular_system, to_form=target)


EDIT_TARGETS = {
    "molsysmt.MolSysDict": "molsysmt.MolSys",
    "molsysmt.TopologyDict": "molsysmt.Topology",
}


def edit_dictionary(item, edit, args, kwargs):
    """Apply one transaction to the native owner and publish only a valid payload."""
    from molsysmt._private.smonitor import NotWithThisFormError
    from molsysmt._recorda import record_execution
    from molsysmt.form import _dict_modules
    from molsysmt.native import MolSysDict

    from ._native_dict import (
        decode_molsys,
        decode_topology,
        encode_molsys,
        encode_topology,
    )

    if isinstance(item, MolSysDict):
        source = "molsysmt.MolSysDict"
        decode, encode = decode_molsys, encode_molsys
        versions = ("0.2",)
    else:
        source = "molsysmt.TopologyDict"
        decode, encode = decode_topology, encode_topology
        versions = ("0.2", "0.3")
    version = item.data.get("version", "0.1")
    module = _dict_modules[source]
    if version not in versions:
        raise NotWithThisFormError(
            caller="molsysmt.set",
            form=source,
            message="Convert legacy dictionary data to a native object before editing.",
        )
    for key in kwargs:
        if key in module.attributes and not module.attributes[key]:
            raise NotWithThisFormError(
                caller="molsysmt.set",
                form=source,
                requested_attribute=key,
                message=f"{source} cannot store {key!r}.",
            )
    owner = decode(item.data)
    edit(owner, *args, **kwargs)
    updated = encode(owner)
    item.data = updated.data
    record_execution(
        "dictionary_edit",
        source=source,
        owner=EDIT_TARGETS[source],
        source_version=version,
        output_version=item.data["version"],
        published=True,
    )
