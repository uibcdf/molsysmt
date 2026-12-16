from molsysmt._private.smonitor import ArgumentError

from ._attribute_query import digest_query_flag, is_setting_update


def digest_flexible_constraints(flexible_constraints, caller=None):
    if is_setting_update(caller, "flexible_constraints"):
        from molsysmt.native.molecular_mechanics import _normalize_parameter

        return _normalize_parameter(
            "flexible_constraints", flexible_constraints, None, caller
        )

    if caller == "molsysmt.basic.get.get":
        return digest_query_flag(
            "flexible_constraints", flexible_constraints, caller=caller
        )
    if caller == "molsysmt.basic.convert.convert" and isinstance(
        flexible_constraints, bool
    ):
        return flexible_constraints

    if caller is not None and caller.startswith("molsysmt.form.") and ".to_" in caller:
        return flexible_constraints
    elif isinstance(flexible_constraints, str):
        return flexible_constraints

    raise ArgumentError(
        "flexible_constraints", value=flexible_constraints, caller=caller, message=None
    )
