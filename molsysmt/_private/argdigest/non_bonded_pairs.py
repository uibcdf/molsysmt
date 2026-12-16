"""Validate ordered source pairs without collapsing their orientation."""

import numpy as np

from molsysmt._private.smonitor import ArgumentError

from .argument._correspondence_axes import flat_axis
from .argument.return_recorda import digest_return_recorda
from .argument.skip_digestion import digest_skip_digestion

DIGEST_OPTIONS = dict(
    digestion_source=__name__, digestion_style="registry", strictness="error"
)


def _openmm_model(model, caller=None):
    if isinstance(model, dict):
        return model
    raise ArgumentError("model", caller=caller)


def _model(model, caller=None):
    from molsysmt.native import MolecularMechanics, MolecularMechanicsDict, MolSys

    if isinstance(model, (MolSys, MolecularMechanics, MolecularMechanicsDict)):
        return model
    return _openmm_model(model, caller)


def pair_axis(value, name, caller):
    """Keep the original order and reject ambiguous or malformed positional rows."""
    if isinstance(value, np.ndarray):
        if (
            value.ndim != 2
            or value.shape[1] != 2
            or np.ma.isMaskedArray(value)
            or hasattr(value, "unit")
            or hasattr(value, "units")
            or value.dtype.kind not in "iu"
            or np.any(value < 0)
            or np.any(value > np.iinfo(np.int64).max)
            or np.any(value[:, 0] == value[:, 1])
        ):
            raise ArgumentError(name, caller=caller)
        return np.asarray(value).astype(np.int64)
    elif not isinstance(value, (tuple, list)):
        raise ArgumentError(name, caller=caller)
    pairs = []
    for pair in value:
        axis = flat_axis(pair, name, caller)
        if not isinstance(axis, np.ndarray) or len(axis) != 2 or axis[0] == axis[1]:
            raise ArgumentError(name, value=pair, caller=caller)
        pairs.append(tuple(axis.tolist()))
    return pairs


def _pairs(atom_pairs, caller=None):
    return None if atom_pairs is None else pair_axis(atom_pairs, "atom_pairs", caller)


def _particle_pairs(particle_pairs, caller=None):
    return (
        None
        if particle_pairs is None
        else pair_axis(particle_pairs, "particle_pairs", caller)
    )


ARGUMENT_DIGESTERS = {
    "model": _model,
    "atom_pairs": _pairs,
    "particle_pairs": _particle_pairs,
    "return_recorda": digest_return_recorda,
    "skip_digestion": digest_skip_digestion,
}
