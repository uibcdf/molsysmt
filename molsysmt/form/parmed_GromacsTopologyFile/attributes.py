"""Expose the underlying parmed.Structure inventory and the supported projections."""

from molsysmt.form.parmed_Structure.attributes import attributes as _base

attributes = dict(_base)
attributes["atom_ff_type"] = True
attributes["bonded_atom_pairs"] = True
attributes["inner_bonded_atom_pairs"] = True
