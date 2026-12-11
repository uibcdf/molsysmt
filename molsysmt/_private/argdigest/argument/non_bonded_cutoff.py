"""Validate the Modeller adapter's legacy cutoff spelling."""

from .cutoff_distance import digest_cutoff_distance


def digest_non_bonded_cutoff(non_bonded_cutoff, caller=None):
    return digest_cutoff_distance(non_bonded_cutoff, caller=caller)
