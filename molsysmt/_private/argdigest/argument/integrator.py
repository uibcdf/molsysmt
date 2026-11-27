from molsysmt._private.smonitor import ArgumentError

functions_with_boolean = (
    "molsysmt.basic.get.get",
    "molsysmt.basic.compare.compare",
)


def digest_integrator(integrator, caller=None):

    if caller is not None and caller.endswith(functions_with_boolean):
        if isinstance(integrator, bool):
            return integrator

    if isinstance(integrator, str):
        from molsysmt.attribute import attributes

        if integrator in attributes["integrator"]["values"]:
            return integrator

    elif caller == "molsysmt.basic.convert.convert" or (
        caller is not None and caller.endswith(".to_openmm_Context")
    ):
        # Used only when the caller supplied a configured provider object.
        try:
            from openmm import Integrator
        except ImportError:
            pass
        else:
            if isinstance(integrator, Integrator):
                return integrator

    raise ArgumentError("integrator", value=integrator, caller=caller, message=None)
