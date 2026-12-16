from molsysmt._private.smonitor import ArgumentError

from ._attribute_query import digest_query_flag, is_setting_update


def digest_solvent_dielectric(solvent_dielectric, caller=None):
    if is_setting_update(caller, "solvent_dielectric"):
        from molsysmt.native.molecular_mechanics import _normalize_parameter

        return _normalize_parameter(
            "solvent_dielectric", solvent_dielectric, None, caller
        )

    if caller == "molsysmt.basic.get.get":
        return digest_query_flag(
            "solvent_dielectric", solvent_dielectric, caller=caller
        )

    if caller.startswith("molsysmt.form.") and caller.count(".to_") == 2:
        return solvent_dielectric

    raise ArgumentError(
        "solvent_dielectric", value=solvent_dielectric, caller=caller, message=None
    )
