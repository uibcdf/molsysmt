"""Keep incoming scientific evidence intact for the interaction page checks."""

from collections.abc import Mapping

from molsysmt._private.smonitor import ArgumentError

from .argument.molecular_system import digest_molecular_system
from .argument.return_recorda import digest_return_recorda
from .argument.skip_digestion import digest_skip_digestion
from .interactions_result import _bind, _count, _mapping


def _index_map(value, caller=None, *, name):
    if value is None:
        return None
    if not isinstance(value, Mapping):
        raise ArgumentError(name, caller=caller)
    output = {
        _count(k, caller, name=name): _count(v, caller, name=name)
        for k, v in value.items()
    }
    if len(set(output.values())) != len(output):
        raise ArgumentError(
            name, caller=caller, message="Supply an injective source-to-model map."
        )
    return output


ARGUMENT_DIGESTERS = {
    "molecular_system": digest_molecular_system,
    "atom_map": _bind(_index_map, name="atom_map"),
    "structure_map": _bind(_index_map, name="structure_map"),
    "chemical_state_index": _bind(_count, name="chemical_state_index", optional=True),
    "page": _bind(_mapping, name="page"),
    "return_recorda": digest_return_recorda,
    "skip_digestion": digest_skip_digestion,
}
