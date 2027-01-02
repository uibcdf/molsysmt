"""Expose the structural queries of the loaded molecular system."""

from molsysmt.form.molsysmt_MolSys import get_structural_attributes as _molsys_get

from ._getters import wrap_getter

for _name, _func in vars(_molsys_get).items():
    if _name.startswith("get_") and "_from_" in _name and callable(_func):
        globals()[_name] = wrap_getter(_func)

del _name, _func
