"""Validate disjoint partitions without sorting the supplied axes."""

import numpy as np

from molsysmt._private.smonitor import ArgumentError

from .argument._correspondence_axes import flat_axis
from .argument.non_bonded_method import digest_non_bonded_method
from .argument.parameter_set_index import digest_parameter_set_index
from .argument.particle_parameters import digest_particle_parameters
from .argument.return_recorda import digest_return_recorda
from .argument.skip_digestion import digest_skip_digestion
from .non_bonded_pairs import _openmm_model

DIGEST_OPTIONS = dict(
    digestion_source=__name__, digestion_style="registry", strictness="error"
)


def _model(model, caller=None):
    from molsysmt.native import MolSys

    if isinstance(model, MolSys):
        return model
    return _openmm_model(model, caller)


def _table(particle_parameters, caller=None):
    return digest_particle_parameters(
        particle_parameters, caller=caller, parameter_set_choice=True
    )


def _method(non_bonded_method, caller=None):
    return digest_non_bonded_method(
        non_bonded_method, caller=caller, parameter_set_choice=True
    )


def _axis(value, caller=None, *, name):
    if not isinstance(value, (list, tuple, np.ndarray)) or (
        isinstance(value, np.ndarray) and value.ndim not in (1, 2)
    ):
        raise ArgumentError(name, caller=caller)
    if not len(value):
        raise ArgumentError(name, caller=caller)
    rows = value if isinstance(value[0], (tuple, list, np.ndarray)) else [value]
    output = []
    seen = set()
    for row in rows:
        if not isinstance(row, (list, tuple, np.ndarray)) or (
            isinstance(row, np.ndarray) and row.ndim != 1
        ):
            raise ArgumentError(name, caller=caller)
        indices = flat_axis(row, name, caller)
        if not isinstance(indices, np.ndarray) or not len(indices):
            raise ArgumentError(name, caller=caller)
        items = indices.tolist()
        if len(set(items)) != len(items) or not seen.isdisjoint(items):
            raise ArgumentError(
                name,
                caller=caller,
                message="Partition atoms must be unique across the axis.",
            )
        seen.update(items)
        output.append(items)
    return output


def _rows(selection, caller=None):
    return _axis(selection, caller, name="selection")


def _columns(selection_2, caller=None):
    return _axis(selection_2, caller, name="selection_2")


def _cell_coverage(return_cell_coverage, caller=None):
    if type(return_cell_coverage) is bool:
        return return_cell_coverage
    raise ArgumentError(
        "return_cell_coverage", value=return_cell_coverage, caller=caller
    )


ARGUMENT_DIGESTERS = {
    "return_cell_coverage": _cell_coverage,
    "model": _model,
    "particle_parameters": _table,
    "parameter_set_index": digest_parameter_set_index,
    "non_bonded_method": _method,
    "return_recorda": digest_return_recorda,
    "skip_digestion": digest_skip_digestion,
    "selection": _rows,
    "selection_2": _columns,
}
