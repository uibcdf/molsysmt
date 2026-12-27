from molsysmt._private.smonitor import ArgumentError

functions_with_boolean = (
    "molsysmt.basic.get.get",
    "molsysmt.basic.compare.compare",
)


def digest_n_atoms(n_atoms, caller=None, native_constructor=None):

    if caller == "molsysmt.basic.convert.convert":
        from molsysmt._private.argdigest.mdcrd import _atom_count

        return _atom_count(n_atoms, caller=caller)

    if native_constructor is not None:
        caller = native_constructor

    if caller is not None and caller.endswith(functions_with_boolean):
        if isinstance(n_atoms, bool):
            return n_atoms
        else:
            raise ArgumentError("n_atoms", value=n_atoms, caller=caller, message=None)
    elif caller == "molsysmt.basic.contains.contains":
        if isinstance(n_atoms, (bool, int)):
            return n_atoms
    elif caller == "molsysmt.basic.is_composed_of.is_composed_of":
        if isinstance(n_atoms, (bool, int)):
            return n_atoms
    elif caller == "molsysmt.native.topology.__init__":
        if isinstance(n_atoms, int):
            return n_atoms
    elif caller == "molsysmt.native.molsys.__init__":
        if isinstance(n_atoms, int):
            return n_atoms
    elif caller == "molsysmt.native.chemical_states.__init__":
        if isinstance(n_atoms, int) and not isinstance(n_atoms, bool):
            return n_atoms

    raise ArgumentError("n_atoms", value=n_atoms, caller=caller, message=None)
