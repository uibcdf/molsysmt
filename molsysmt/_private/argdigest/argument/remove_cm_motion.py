from molsysmt._private.smonitor import ArgumentError


def digest_remove_cm_motion(remove_cm_motion, caller=None):
    if isinstance(remove_cm_motion, bool):
        return remove_cm_motion
    raise ArgumentError("remove_cm_motion", value=remove_cm_motion, caller=caller)
