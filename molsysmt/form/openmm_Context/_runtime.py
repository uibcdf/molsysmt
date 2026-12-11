"""Validate whole-object access separately from snapshot projection."""

from molsysmt._private.smonitor import NotImplementedMethodError
from molsysmt._private.variables import is_all
from molsysmt._recorda import record_conversion_result


def require_one_pose(item, structure_indices, caller):
    from molsysmt.basic._index_validation import validate_structure_indices

    models = validate_structure_indices(
        item, structure_indices, caller, count_getter=lambda _: 1
    )
    if not is_all(models) and models != [0]:
        raise NotImplementedMethodError(
            method="exporting zero or multiple structures to a single OpenMM pose",
            caller=caller,
        )


def require_whole(item, atom_indices, structure_indices, caller):
    require_one_pose(item, structure_indices, caller)
    if not is_all(atom_indices):
        raise NotImplementedMethodError(
            method="projecting a live OpenMM runtime or its System onto selected atoms",
            caller=caller,
        )
    record_conversion_result("openmm_access", ownership="borrowed")


def reuse(item, atom_indices, structure_indices, copy_if_all, form):
    if copy_if_all or not is_all(atom_indices) or not is_all(structure_indices):
        raise NotImplementedMethodError(
            method=f"independent copy or subset of {form}",
            message=f"{form} supports only unrestricted reuse with copy_if_all=False.",
        )
    record_conversion_result("openmm_access", ownership="same_object")
    return item
