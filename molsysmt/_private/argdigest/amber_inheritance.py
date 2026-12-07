"""Digest arguments for comparison of imported AMBER models."""

from os import PathLike

from molsysmt._private.smonitor import ArgumentError

from .argument.skip_digestion import digest_skip_digestion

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


ARGUMENT_DIGESTERS = {
    "reference_model": _reference_model,
    "partner_model": _partner_model,
    "skip_digestion": digest_skip_digestion,
}
