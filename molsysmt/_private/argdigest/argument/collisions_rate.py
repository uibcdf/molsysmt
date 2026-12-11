"""Reuse the friction contract for the legacy OpenMM spelling."""

from ._quantity_parsing import parse_quantity_string
from .friction import digest_friction


def digest_collisions_rate(collisions_rate, caller=None):
    if isinstance(collisions_rate, str):
        collisions_rate = parse_quantity_string(
            "collisions_rate", collisions_rate, caller
        )
    return digest_friction(collisions_rate, caller=caller)
