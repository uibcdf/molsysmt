"""Resolve the single chemistry carried by an external topology."""

from molsysmt._private.smonitor import StructuralInconsistencyError


def resolve_export_state(item, chemical_state, structure_indices, *, record=False):
    """Apply the same state policy at preflight and at topology construction."""
    from molsysmt._private.argdigest.argument.chemical_state import (
        digest_chemical_state,
    )

    requested = digest_chemical_state(chemical_state, caller=__name__)
    states = item.chemical_states
    if requested == "reference":
        index = states.reference_chemical_state_index if states is not None else None
    elif states is None:
        raise StructuralInconsistencyError(
            reason="Topology export requires an existing chemical state for this selection.",
            caller=__name__,
        )
    elif requested == "structure":
        index = item._resolve_structure_chemical_state_index(structure_indices)
    else:
        index = states._resolve_index(requested)

    if record:
        from molsysmt._recorda import record_conversion_result

        record_conversion_result(
            "chemical_state_projection",
            overwrite=False,
            requested=requested,
            chemical_state_index=index,
            n_chemical_states=0 if states is None else states.n_chemical_states,
        )
    return index
