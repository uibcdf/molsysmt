"""Accept an optional molecular system as a source of structures."""

from .molecular_system import digest_molecular_system


def digest_trajectory(trajectory, caller=None):
    if trajectory is None:
        return None
    return digest_molecular_system(trajectory, caller=caller)
