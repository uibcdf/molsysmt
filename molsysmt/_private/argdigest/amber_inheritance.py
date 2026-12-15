"""Digest arguments for comparison of imported AMBER models."""

from os import PathLike

from molsysmt._private.smonitor import ArgumentError

from .argument._correspondence_axes import flat_axis
from .argument.molecular_system import digest_molecular_system
from .argument.return_recorda import digest_return_recorda
from .argument.skip_digestion import digest_skip_digestion
from .argument.syntax import digest_syntax

DIGEST_OPTIONS = {
    "digestion_source": "molsysmt._private.argdigest.amber_inheritance",
    "digestion_style": "registry",
    "strictness": "error",
}


def _model(value, argument, caller):
    fields = {"system", "atom_map", "source_filename", "report"}
    if (
        not isinstance(value, dict)
        or not fields <= value.keys()
        or not isinstance(value["source_filename"], (str, PathLike))
        or not isinstance(value["atom_map"], dict)
    ):
        raise ArgumentError(
            argument, caller=caller, message="Supply the result of import_amber_model."
        )
    return value


def _reference_model(reference_model, caller=None):
    return _model(reference_model, "reference_model", caller)


def _partner_model(partner_model, caller=None):
    return _model(partner_model, "partner_model", caller)


def _output_directory(output_directory, caller=None):
    if not isinstance(output_directory, (str, PathLike)) or not str(output_directory):
        raise ArgumentError("output_directory", caller=caller)
    return output_directory


def _axis(value, name, caller):
    if isinstance(value, str):
        return value
    axis = flat_axis(value, name, caller)
    if axis is None or not len(axis) or len(set(axis)) != len(axis):
        raise ArgumentError(
            name, caller=caller, message="Supply unique carrier atom indices."
        )
    return axis


def _selection(selection, caller=None):
    return _axis(selection, "selection", caller)


def _selection_2(selection_2, caller=None):
    return _axis(selection_2, "selection_2", caller)


ARGUMENT_DIGESTERS = {
    "molecular_system": digest_molecular_system,
    "output_directory": _output_directory,
    "syntax": digest_syntax,
    "selection": _selection,
    "selection_2": _selection_2,
    "return_recorda": digest_return_recorda,
    "reference_model": _reference_model,
    "partner_model": _partner_model,
    "skip_digestion": digest_skip_digestion,
}
