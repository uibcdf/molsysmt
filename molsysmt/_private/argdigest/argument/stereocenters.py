"""Validate absolute atom labels on the synthetic peptide group axis."""

from numbers import Integral

from molsysmt._private.smonitor import ArgumentError


def digest_stereocenters(stereocenters, caller=None):
    if stereocenters is None:
        return None
    if not isinstance(stereocenters, (tuple, list)):
        raise ArgumentError("stereocenters", caller=caller)
    declared = {}
    for entry in stereocenters:
        if not isinstance(entry, (tuple, list)) or len(entry) != 3:
            raise ArgumentError("stereocenters", caller=caller)
        group, name, label = entry
        if (
            not isinstance(group, Integral)
            or isinstance(group, bool)
            or group < 0
            or not isinstance(name, str)
            or name not in ("CA", "CB")
            or not isinstance(label, str)
            or label not in ("R", "S")
            or (group, name) in declared
        ):
            raise ArgumentError(
                "stereocenters",
                caller=caller,
                message="Supply one absolute R or S declaration per template group and supported atom.",
            )
        declared[(int(group), name)] = label
    return [(g, name, declared[(g, name)]) for g, name in sorted(declared)]
