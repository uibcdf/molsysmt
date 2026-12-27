"""Expose the underlying openmm.Topology inventory and the supported projections."""

from molsysmt.form.openmm_Topology.attributes import attributes as _base

attributes = dict(_base)
attributes["chain_name"] = True
attributes["connectivity_completeness"] = True
attributes["n_structures"] = True
attributes["structure_index"] = True
