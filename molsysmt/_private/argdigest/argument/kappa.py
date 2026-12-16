from molsysmt._private.smonitor import ArgumentError

from ._attribute_query import digest_query_flag, is_setting_update


def digest_kappa(kappa, caller=None):
    if is_setting_update(caller, "kappa"):
        from molsysmt.native.molecular_mechanics import _normalize_parameter

        return _normalize_parameter("kappa", kappa, None, caller)

    if caller == "molsysmt.basic.get.get":
        return digest_query_flag("kappa", kappa, caller=caller)

    if caller.startswith("molsysmt.form.") and caller.count(".to_") == 2:
        return kappa

    raise ArgumentError("kappa", value=kappa, caller=caller, message=None)
