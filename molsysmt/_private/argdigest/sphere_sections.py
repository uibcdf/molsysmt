"""Validate the physical inputs of a finite planar section."""

import numpy as np

from molsysmt._private.smonitor import ArgumentError

from .argument._correspondence_axes import flat_axis
from .argument._quantity_parsing import parse_quantity_string
from .argument.molecular_system import digest_molecular_system
from .argument.pbc import digest_pbc
from .argument.return_recorda import digest_return_recorda
from .argument.skip_digestion import digest_skip_digestion
from .argument.syntax import digest_syntax

DIGEST_OPTIONS = {
    "digestion_source": __name__,
    "digestion_style": "registry",
    "strictness": "error",
}


def _length(value, *, name, caller=None):
    from molsysmt import pyunitwizard as puw

    if name == "box" and value is None:
        return None
    if isinstance(value, str):
        value = parse_quantity_string(name, value, caller)
    try:
        if not puw.is_quantity(value):
            raise TypeError("Supply a length with units.")
        raw = np.asarray(puw.get_value(value, to_unit="nm"))
    except Exception as error:
        raise ArgumentError(name, caller=caller, cause=error) from error
    if (
        raw.dtype.kind not in "iuf"
        or np.ma.is_masked(value)
        or not np.isfinite(raw).all()
    ):
        raise ArgumentError(name, value=value, caller=caller)
    if name in {"grid_spacing", "radii"} and np.any(raw <= 0):
        raise ArgumentError(name, value=value, caller=caller)
    if name == "grid_spacing" and raw.ndim != 0:
        raise ArgumentError(name, value=value, caller=caller)
    return np.asarray(raw, dtype=np.float64)


def _axis(value, *, name, caller=None):
    if value is None:
        raise ArgumentError(name, value=value, caller=caller)
    return flat_axis(value, name, caller, allow_boolean=name == "selection")


ARGUMENT_DIGESTERS = {
    "molecular_system": digest_molecular_system,
    "selection": lambda selection, caller=None: _axis(
        selection, name="selection", caller=caller
    ),
    "structure_indices": lambda structure_indices, caller=None: _axis(
        structure_indices, name="structure_indices", caller=caller
    ),
    "pbc": digest_pbc,
    "syntax": digest_syntax,
    "skip_digestion": digest_skip_digestion,
    "return_recorda": digest_return_recorda,
    "plane_origins": lambda plane_origins, caller=None: _length(
        plane_origins, name="plane_origins", caller=caller
    ),
    "plane_vectors": lambda plane_vectors, caller=None: _length(
        plane_vectors, name="plane_vectors", caller=caller
    ),
    "radii": lambda radii, caller=None: _length(radii, name="radii", caller=caller),
    "grid_spacing": lambda grid_spacing, caller=None: _length(
        grid_spacing, name="grid_spacing", caller=caller
    ),
    "box": lambda box, caller=None: _length(box, name="box", caller=caller),
}
