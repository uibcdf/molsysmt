from molsysmt._private.smonitor import ArgumentError

from ._attribute_query import digest_query_flag, is_setting_update


def digest_rigid_water(rigid_water, caller=None):
    if is_setting_update(caller, "rigid_water"):
        from molsysmt.native.molecular_mechanics import _normalize_parameter

        return _normalize_parameter("rigid_water", rigid_water, None, caller)

    if caller == "molsysmt.basic.get.get":
        return digest_query_flag("rigid_water", rigid_water, caller=caller)
    if caller == "molsysmt.basic.convert.convert" and isinstance(rigid_water, bool):
        return rigid_water
    if caller in {
        "molsysmt.third_party.openmm.build_parameterized_system.build_parameterized_system",
        "molsysmt.third_party.openmm.get_water_constraints.get_water_constraints",
    }:
        if rigid_water is None or isinstance(rigid_water, bool):
            return rigid_water

    if caller is not None and caller.startswith("molsysmt.form.") and ".to_" in caller:
        return rigid_water

    raise ArgumentError("rigid_water", value=rigid_water, caller=caller, message=None)
