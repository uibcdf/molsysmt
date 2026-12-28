"""Resolve resident documents to their native owners for traversal."""

ITERATION_TARGETS = {
    "molsysmt.ViewerJSON": "molsysmt.MolSys",
    "molsysviewer.View": "molsysmt.MolSys",
    "biopython.PDBStructure": "molsysmt.MolSys",
    "file:molsys_yaml": "molsysmt.MolSys",
    "file:topology_yaml": "molsysmt.Topology",
    "file:structures_yaml": "molsysmt.Structures",
    "molsysmt.MolSysDict": "molsysmt.MolSys",
    "molsysmt.TopologyDict": "molsysmt.Topology",
    "molsysmt.StructuresDict": "molsysmt.Structures",
}


def iteration_source(molecular_system):
    """Decode once per cursor, including declarative parts of a composite."""
    from molsysmt.basic import convert, get_form

    if isinstance(molecular_system, (list, tuple)):
        return type(molecular_system)(
            iteration_source(item) for item in molecular_system
        )
    target = ITERATION_TARGETS.get(get_form(molecular_system))
    if target is None:
        return molecular_system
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
