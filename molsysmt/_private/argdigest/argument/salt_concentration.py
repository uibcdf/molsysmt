from molsysmt._private.smonitor import ArgumentError

from ._attribute_query import digest_query_flag, is_setting_update


def digest_salt_concentration(salt_concentration, caller=None):
    if is_setting_update(caller, "salt_concentration"):
        from molsysmt.native.molecular_mechanics import _normalize_parameter

        return _normalize_parameter(
            "salt_concentration", salt_concentration, None, caller
        )

    if caller == "molsysmt.basic.get.get":
        return digest_query_flag(
            "salt_concentration", salt_concentration, caller=caller
        )

    if caller.startswith("molsysmt.form.") and caller.count(".to_") == 2:
        return salt_concentration

    raise ArgumentError(
        "salt_concentration", value=salt_concentration, caller=caller, message=None
    )
