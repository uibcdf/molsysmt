"""Delegate structural reads to the aligned entry within one query."""

from molsysmt.form._query_delegation import entry_structure_getters

from . import _entry

_getters = entry_structure_getters("string:alphafold_id", _entry, __name__)
__all__ = list(_getters)
globals().update(_getters)
