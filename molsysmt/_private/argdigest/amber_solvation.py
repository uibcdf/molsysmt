"""Validate the bounded explicit-solvent AMBER profile."""

from molsysmt._private.smonitor import ArgumentError

from .amber_inheritance import _model
from .argument.clearance import digest_clearance
from .argument.cutoff_distance import digest_cutoff_distance
from .argument.molecular_system import digest_molecular_system
from .argument.return_recorda import digest_return_recorda
from .argument.skip_digestion import digest_skip_digestion
from .argument.structure_index import digest_structure_index

DIGEST_OPTIONS = {
    "digestion_source": "molsysmt._private.argdigest.amber_solvation",
    "digestion_style": "registry",
    "strictness": "error",
}


def _source(prepared_model, caller=None):
    return _model(prepared_model, "prepared_model", caller)


def _wet(solvated_model, caller=None):
    if not isinstance(solvated_model, dict):
        raise ArgumentError("solvated_model", caller=caller)
    return solvated_model


def _count(n_anions, caller=None):
    from molsysmt.build._ion_replacement import nonnegative_integer

    return nonnegative_integer(n_anions, "n_anions", neutralize=True, caller=caller)


def _seed(random_seed, caller=None):
    from molsysmt.build._ion_replacement import nonnegative_integer

    return nonnegative_integer(random_seed, "random_seed", caller=caller)


ARGUMENT_DIGESTERS = {
    "molecular_system": digest_molecular_system,
    "prepared_model": _source,
    "solvated_model": _wet,
    "structure_index": digest_structure_index,
    "clearance": digest_clearance,
    "cutoff_distance": digest_cutoff_distance,
    "n_anions": _count,
    "random_seed": _seed,
    "skip_digestion": digest_skip_digestion,
    "return_recorda": digest_return_recorda,
}
