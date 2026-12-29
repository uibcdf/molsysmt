from molsysmt._private.smonitor import ArgumentError

from ._attribute_query import digest_query_flag, is_setting_update


def digest_constraints(constraints, caller=None):
    if constraints is None and is_setting_update(caller, "constraints"):
        return None

    if caller == "molsysmt.basic.get.get":
        return digest_query_flag("constraints", constraints, caller=caller)

    if constraints is None and caller in {
        "molsysmt.basic.convert.convert",
        "molsysmt.third_party.openmm.build_parameterized_system.build_parameterized_system",
        "molsysmt.third_party.openmm.get_water_constraints.get_water_constraints",
    }:
        return None
    if caller is not None and caller.startswith("molsysmt.form.") and ".to_" in caller:
        return constraints
    elif isinstance(constraints, str):
        return constraints

    raise ArgumentError("constraints", value=constraints, caller=caller, message=None)
