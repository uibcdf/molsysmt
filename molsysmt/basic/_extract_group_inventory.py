"""Resolve a partial hierarchy at the public extraction boundary."""

from molsysmt._private.variables import is_all
from molsysmt._recorda import record_execution, record_selection


def extract_inventory(
    molecular_system,
    form,
    selection,
    structure_indices,
    element,
    syntax,
    copy_if_all,
    to_form,
):
    from molsysmt.basic import convert, get, has_attribute, select
    from molsysmt.native import MolSys, Topology
    from molsysmt.native._extract_group_inventory import extract

    if isinstance(molecular_system, (MolSys, Topology)):
        native = molecular_system
    else:
        from molsysmt.form import _dict_modules

        if form in ("biopython.Seq", "biopython.SeqRecord"):
            if element not in (None, "group"):
                from molsysmt._private.smonitor import NotWithThisFormError

                raise NotWithThisFormError(
                    form=form, requested_attribute=f"{element}_index"
                )
            indices = (
                "all"
                if is_all(selection)
                else select(
                    molecular_system,
                    element="group",
                    selection=selection,
                    syntax=syntax,
                )
            )
            record_execution("extraction", method="sequence_positions", element="group")
            record_selection("adapter_indices", group_indices=indices)
            if to_form is not None and to_form != form:
                return convert(
                    molecular_system,
                    selection=indices,
                    structure_indices=structure_indices,
                    to_form=to_form,
                )
            return _dict_modules[form].extract(
                molecular_system,
                atom_indices=indices,
                structure_indices=structure_indices,
                copy_if_all=copy_if_all,
                skip_digestion=True,
            )

        # An unrestricted same-form class operation belongs to its adapter.
        # A native round trip can discard provider-only inventory metadata.
        if (
            element is None
            and to_form is None
            and is_all(selection)
            and _dict_modules[form].form_type == "class"
        ):
            return None
        if (
            element is None
            and to_form is None
            and _dict_modules[form].form_type == "string"
        ):
            return None
        if has_attribute(molecular_system, "n_atoms", include_none=True):
            n_atoms = get(molecular_system, n_atoms=True)
            if n_atoms is None or n_atoms > 0:
                return None
        elif not has_attribute(molecular_system, "group_index", include_none=True):
            return None
        targets = _dict_modules[form]._convert_to
        if "molsysmt.MolSys" not in targets and "molsysmt.Topology" not in targets:
            return None
        target = (
            "molsysmt.MolSys"
            if "molsysmt.MolSys" in _dict_modules[form]._convert_to
            else "molsysmt.Topology"
        )
        native = convert(molecular_system, to_form=target)
    topology = native.topology if isinstance(native, MolSys) else native
    if (
        topology is None
        or topology.n_atoms
        or element not in (None, "group", "chain", "molecule", "entity")
    ):
        return None
    element = "group" if element is None else element
    indices = (
        "all"
        if is_all(selection)
        else select(native, selection=selection, element=element, syntax=syntax)
    )
    record_execution("extraction", method="native_inventory", element=element)
    record_selection("adapter_indices", **{f"{element}_indices": indices})
    subset = extract(topology, indices, element, copy_if_all=copy_if_all)
    if isinstance(native, MolSys):
        output = native.extract(
            structure_indices=structure_indices,
            copy_if_all=copy_if_all or not is_all(indices),
        )
        output.topology = subset
    else:
        output = subset
    target = to_form or form
    if target in ("molsysmt.MolSys", "molsysmt.Topology"):
        if target == "molsysmt.MolSys" and isinstance(output, MolSys):
            return output
        if target == "molsysmt.Topology":
            return subset
    return convert(output, to_form=target)
