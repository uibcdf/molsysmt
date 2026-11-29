"""Argument contracts for named structural columns."""

import numpy as np

from molsysmt import pyunitwizard as puw
from molsysmt._private.smonitor import ArgumentError

from .argument.filename import digest_filename
from .argument.skip_digestion import digest_skip_digestion
from .argument.structure_indices import digest_structure_indices

DIGEST_OPTIONS = {
    "digestion_source": "molsysmt._private.argdigest.structure_columns",
    "digestion_style": "registry",
    "strictness": "error",
}


def column_name(name, caller=None):
    """Validate column names for both API arguments and stored declarations."""
    if isinstance(name, str) and name.strip() and "\x00" not in name:
        return name
    raise ArgumentError(
        "name", value=name, caller=caller or "molsysmt.native.Structures"
    )


def _values(values, caller=None):
    if (
        isinstance(values, (list, tuple, range, np.ndarray))
        or np.isscalar(values)
        or puw.is_quantity(values)
    ):
        return values
    raise ArgumentError("values", caller=caller)


def _source(source, caller=None):
    if source is None or isinstance(source, dict):
        return source
    raise ArgumentError("source", caller=caller)


def _depends_on_geometry(depends_on_geometry, caller=None):
    if isinstance(depends_on_geometry, (bool, np.bool_)):
        return bool(depends_on_geometry)
    raise ArgumentError("depends_on_geometry", caller=caller)


ARGUMENT_DIGESTERS = dict(
    name=column_name,
    values=_values,
    source=_source,
    depends_on_geometry=_depends_on_geometry,
    structure_indices=digest_structure_indices,
    filename=digest_filename,
    skip_digestion=digest_skip_digestion,
)
