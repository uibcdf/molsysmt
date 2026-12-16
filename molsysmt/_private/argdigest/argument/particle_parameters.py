from molsysmt._private.smonitor import ArgumentError

from ._attribute_query import digest_query_flag, is_setting_update


def digest_particle_parameters(particle_parameters, caller=None):
    if is_setting_update(caller, "particle_parameters"):
        if particle_parameters is None or type(particle_parameters) is dict:
            return particle_parameters
        raise ArgumentError(
            "particle_parameters", value=particle_parameters, caller=caller
        )
    return digest_query_flag("particle_parameters", particle_parameters, caller)
