from molsysmt._private.smonitor import ArgumentError

from ._attribute_query import digest_query_flag, is_setting_update


def digest_particle_parameters(
    particle_parameters, caller=None, parameter_set_choice=False
):
    if (
        caller
        == "molsysmt.third_party.openmm.build_system_from_particle_parameters.build_system_from_particle_parameters"
    ):
        if type(particle_parameters) is dict:
            return particle_parameters
        raise ArgumentError("particle_parameters", caller=caller)
    if parameter_set_choice or is_setting_update(caller, "particle_parameters"):
        if particle_parameters is None or type(particle_parameters) is dict:
            return particle_parameters
        raise ArgumentError(
            "particle_parameters", value=particle_parameters, caller=caller
        )
    return digest_query_flag("particle_parameters", particle_parameters, caller)
