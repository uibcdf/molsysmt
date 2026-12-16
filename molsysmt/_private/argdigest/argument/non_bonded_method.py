from molsysmt._private.smonitor import ArgumentError

from ._attribute_query import digest_query_flag, is_setting_update


def digest_non_bonded_method(non_bonded_method, caller=None):
    if non_bonded_method is None and is_setting_update(caller, "non_bonded_method"):
        return None

    if caller == "molsysmt.basic.get.get":
        return digest_query_flag("non_bonded_method", non_bonded_method, caller=caller)

    if caller is not None and caller.startswith("molsysmt.form.") and ".to_" in caller:
        return non_bonded_method
    elif isinstance(non_bonded_method, str):
        return non_bonded_method

    raise ArgumentError(
        "non_bonded_method", value=non_bonded_method, caller=caller, message=None
    )
