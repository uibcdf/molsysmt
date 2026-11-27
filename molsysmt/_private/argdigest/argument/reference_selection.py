from molsysmt._private.smonitor import ArgumentError


def digest_reference_selection(reference_selection, syntax="MolSysMT", caller=None):

    from .selection import digest_selection

    try:
        if (
            caller
            == "molsysmt.third_party.openmm.forces.build_rmsd_force.build_rmsd_force"
        ):
            from ._correspondence_axes import flat_axis

            return flat_axis(reference_selection, "selection", caller)
        return digest_selection(reference_selection, syntax=syntax, caller=caller)
    except Exception:
        raise ArgumentError(
            "reference_selection",
            value=reference_selection,
            caller=caller,
            message=None,
        )
