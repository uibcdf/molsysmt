"""Validate ordered source pairs without collapsing their orientation."""

import numpy as np

from molsysmt._private.smonitor import ArgumentError

from .argument._correspondence_axes import flat_axis
from .argument.return_recorda import digest_return_recorda
from .argument.skip_digestion import digest_skip_digestion

DIGEST_OPTIONS = dict(
    digestion_source=__name__, digestion_style="registry", strictness="error"
)


def _model(model, caller=None):
    if isinstance(model, dict):
        return model
    raise ArgumentError("model", caller=caller)


def _pairs(atom_pairs, caller=None):
    if atom_pairs is None:
        return []
    if isinstance(atom_pairs, np.ndarray):
        if atom_pairs.ndim != 2 or atom_pairs.shape[1] != 2:
            raise ArgumentError("atom_pairs", caller=caller)
    elif not isinstance(atom_pairs, (tuple, list)):
        raise ArgumentError("atom_pairs", caller=caller)
    pairs = []
    for pair in atom_pairs:
        axis = flat_axis(pair, "atom_pairs", caller)
        if not isinstance(axis, np.ndarray) or len(axis) != 2 or axis[0] == axis[1]:
            raise ArgumentError("atom_pairs", value=pair, caller=caller)
        pairs.append(tuple(axis.tolist()))
    return pairs


ARGUMENT_DIGESTERS = {
    "model": _model,
    "atom_pairs": _pairs,
    "return_recorda": digest_return_recorda,
    "skip_digestion": digest_skip_digestion,
}
