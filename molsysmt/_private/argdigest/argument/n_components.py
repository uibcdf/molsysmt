from molsysmt._private.smonitor import ArgumentError

functions_with_boolean = (
    "molsysmt.basic.get.get",
    "molsysmt.basic.compare.compare",
    "molsysmt.basic.iterator.__init__",
)


def digest_n_components(n_components, caller=None, native_constructor=None):

    if native_constructor is not None:
        caller = native_constructor

    if caller is not None and caller.endswith(functions_with_boolean):
        if isinstance(n_components, bool):
            return n_components
        else:
            raise ArgumentError(
                "n_components", value=n_components, caller=caller, message=None
            )
    elif caller == "molsysmt.basic.contains.contains":
        if isinstance(n_components, (bool, int)):
            return n_components
    elif caller == "molsysmt.basic.is_composed_of.is_composed_of":
        if isinstance(n_components, (bool, int)):
            return n_components
    elif caller == "molsysmt.native.topology.__init__":
        if isinstance(n_components, int):
            return n_components
    elif caller == "molsysmt.native.molsys.__init__":
        if isinstance(n_components, int):
            return n_components

    raise ArgumentError("n_components", value=n_components, caller=caller, message=None)
