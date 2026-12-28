"""Expose the original PDB getter signatures with native axis handling."""

from molsysmt.form import molsysmt_MolSys as _native
from molsysmt.form._query_delegation import make_native_getter, make_routed_getter

from ._entry import native as _read_source


def _metadata(target, item, **kwargs):
    from .. import mmcif_PdbxContainers_DataContainer as reader
    from ._entry import container

    return getattr(reader, target.__name__)(
        container(item), skip_digestion=True, **kwargs
    )


_METADATA = {
    "get_n_structures_from_system",
    "get_structure_id_from_system",
    "get_time_from_system",
    "get_box_from_system",
    "get_n_bioassemblies_from_system",
}
_GETTERS = [
    "get_coordinates_from_atom",
    "get_occupancy_from_atom",
    "get_alternate_location_from_atom",
    "get_b_factor_from_atom",
    "get_formal_charge_from_atom",
    "get_partial_charge_from_atom",
    "get_n_structures_from_system",
    "get_coordinates_from_system",
    "get_box_from_system",
    "get_time_from_system",
    "get_structure_id_from_system",
    "get_bioassembly_from_system",
    "get_n_bioassemblies_from_system",
    "get_alternate_location_from_system",
]
__all__ = _GETTERS
for _name in _GETTERS:
    _target = getattr(_native, _name)
    if _name in _METADATA:
        globals()[_name] = make_routed_getter(
            _name, _target, "string:pdb_id", _metadata, module=__name__
        )
    else:
        globals()[_name] = make_native_getter(
            _name, _target, "string:pdb_id", _read_source, module=__name__
        )
