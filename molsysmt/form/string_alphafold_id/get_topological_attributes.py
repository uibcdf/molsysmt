"""Delegate topological reads to the aligned entry within one query."""

from molsysmt.form._query_delegation import entry_inventory_getters

from . import _entry
from .attributes import attributes as _attributes

_getters = entry_inventory_getters("string:alphafold_id", _entry, _attributes)
__all__ = list(_getters)
globals().update(_getters)
