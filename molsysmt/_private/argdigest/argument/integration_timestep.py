"""Reuse the time_step contract for the legacy OpenMM spelling."""

from ._quantity_parsing import parse_quantity_string
from .time_step import digest_time_step


def digest_integration_timestep(integration_timestep, caller=None):
    if isinstance(integration_timestep, str):
        integration_timestep = parse_quantity_string(
            "integration_timestep", integration_timestep, caller
        )
    return digest_time_step(integration_timestep, caller=caller)
