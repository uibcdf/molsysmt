"""Read the declared inventory and state from one aligned PDB ensemble."""

from molsysmt.form._query_delegation import make_native_getter
from molsysmt.form.molsysmt_MolSys import get_topological_attributes as _native

from ._entry import native as _read_source
from .attributes import attributes as _attributes

# Keep the historical charge entry point in get_structural_attributes.
__all__ = []
for _name in _native.__all__:
    _attribute, _element = _name[4:].rsplit("_from_", 1)
    if _attributes.get(_attribute) and _attribute != "formal_charge":
        globals()[_name] = make_native_getter(
            _name, getattr(_native, _name), "string:pdb_id", _read_source
        )
        __all__.append(_name)
