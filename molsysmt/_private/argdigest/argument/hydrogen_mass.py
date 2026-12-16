from molsysmt._private.smonitor import ArgumentError

from ._attribute_query import digest_query_flag, is_setting_update


def digest_hydrogen_mass(hydrogen_mass, caller=None):
    if is_setting_update(caller, "hydrogen_mass"):
        from molsysmt.native.molecular_mechanics import _normalize_parameter

        return _normalize_parameter("hydrogen_mass", hydrogen_mass, None, caller)

    if caller == "molsysmt.basic.get.get":
        return digest_query_flag("hydrogen_mass", hydrogen_mass, caller=caller)

    if caller in {
        "molsysmt.basic.convert.convert",
        "molsysmt.form.file_pdb.to_openmm_System.to_openmm_System",
        "molsysmt.form.openmm_Modeller.to_openmm_System.to_openmm_System",
    }:
        from molsysmt import pyunitwizard as puw

        from ._quantity_parsing import parse_quantity_string

        if isinstance(hydrogen_mass, str):
            hydrogen_mass = parse_quantity_string(
                "hydrogen_mass", hydrogen_mass, caller
            )
        if hydrogen_mass is None or (
            puw.is_quantity(hydrogen_mass)
            and puw.check(hydrogen_mass, dimensionality={"[M]": 1})
        ):
            return hydrogen_mass

    raise ArgumentError(
        "hydrogen_mass", value=hydrogen_mass, caller=caller, message=None
    )
