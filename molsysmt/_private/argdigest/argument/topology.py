"""Validate a native topology layer or a caller-supplied OpenMM particle axis."""

from argdigest.core.caller import caller_matches

from molsysmt._private.smonitor import ArgumentError


def digest_topology(topology, caller=None, native_chemical_rebuild=False):
    if (
        caller
        == "molsysmt.third_party.openmm.get_water_constraints.get_water_constraints"
    ):
        from molsysmt.basic import get_form

        if get_form(topology) != "openmm.Topology":
            raise ArgumentError("topology", caller=caller)
        return topology
    if (
        not native_chemical_rebuild and not caller_matches(caller, "write_layers")
    ) or topology is None:
        return topology
    from molsysmt.native import Topology

    if not isinstance(topology, Topology):
        raise ArgumentError("topology", value=topology, caller=caller)
    return topology
