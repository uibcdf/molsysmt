"""Validating attribute requests separately from physical or stored values."""

from molsysmt._private.smonitor import ArgumentError


def digest_query_flag(name, value, caller=None):
    if caller in {"molsysmt.basic.get.get", "molsysmt.basic.compare.compare"}:
        if isinstance(value, bool):
            return value
    raise ArgumentError(name, value=value, caller=caller, message=None)


def is_setting_update(caller, name):
    """Distinguish editing a stored field from supplying an engine control."""
    return caller == "molsysmt.basic.set.set" or (
        isinstance(caller, str)
        and caller.startswith("molsysmt.form.molsysmt_")
        and caller.endswith(f".set.set_{name}_to_system")
    )
