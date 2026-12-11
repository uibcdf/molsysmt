from molsysmt._private.smonitor import ArgumentError

from ._attribute_query import digest_query_flag


def digest_rigid_water(rigid_water, caller=None):

    if caller == "molsysmt.basic.get.get":
        return digest_query_flag("rigid_water", rigid_water, caller=caller)
    if caller == "molsysmt.basic.convert.convert" and isinstance(rigid_water, bool):
        return rigid_water
    if (
        caller
        == "molsysmt.third_party.openmm.build_parameterized_system.build_parameterized_system"
    ):
        if rigid_water is None or isinstance(rigid_water, bool):
            return rigid_water

    if caller is not None and caller.startswith("molsysmt.form.") and ".to_" in caller:
        return rigid_water

    raise ArgumentError("rigid_water", value=rigid_water, caller=caller, message=None)
