from molsysmt._private.smonitor import ArgumentError


def digest_coupling(coupling, caller=None):
    if (
        isinstance(coupling, dict)
        and isinstance(coupling.get("report"), dict)
        and coupling["report"].get("schema") == "molsysmt.openmm_softcore@1"
    ):
        return coupling
    raise ArgumentError("coupling", caller=caller)
