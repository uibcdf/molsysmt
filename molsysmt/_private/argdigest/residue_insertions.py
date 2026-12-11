"""Argument registry for explicit residue insertion, transfer, and geometry."""

import json
from collections.abc import Mapping
from numbers import Integral, Real

import numpy as np

from molsysmt._private.smonitor import ArgumentError

from .argument._quantity_parsing import parse_quantity_string
from .argument.alignment_index import digest_alignment_index
from .argument.atom_names import _flat_atom_name_list
from .argument.attribute_policy import digest_attribute_policy
from .argument.engine import digest_engine
from .argument.max_alignment_cells import digest_max_alignment_cells
from .argument.max_alignments import digest_max_alignments
from .argument.molecular_system import digest_molecular_system
from .argument.pbc import digest_pbc
from .argument.random_seed import digest_random_seed
from .argument.return_recorda import digest_return_recorda
from .argument.return_report import digest_return_report
from .argument.selection import digest_selection
from .argument.skip_digestion import digest_skip_digestion
from .argument.structure_index import digest_structure_index
from .argument.syntax import digest_syntax
from .argument.template import digest_template

DIGEST_OPTIONS = {
    "digestion_source": "molsysmt._private.argdigest.residue_insertions",
    "digestion_style": "registry",
    "strictness": "error",
}


def _missing(missing_residues, caller=None):
    if isinstance(missing_residues, Mapping):
        return missing_residues
    raise ArgumentError("missing_residues", caller=caller)


def _positions(residue_coordinates, caller=None):
    if isinstance(residue_coordinates, Mapping):
        return residue_coordinates
    raise ArgumentError("residue_coordinates", caller=caller)


def _report(detection_report, caller=None):
    if detection_report is None or isinstance(detection_report, dict):
        return detection_report
    raise ArgumentError("detection_report", caller=caller)


def _pairs(group_pairs, caller=None):
    from molsysmt.build._peptide_junctions import pair_indices

    return pair_indices(group_pairs, caller=caller)


def _threshold(clash_distance, caller=None):
    if isinstance(clash_distance, str):
        return parse_quantity_string("clash_distance", clash_distance, caller)
    return clash_distance


def _position(value, argument, caller, *, minimum):
    if (
        isinstance(value, Integral)
        and not isinstance(value, (bool, np.bool_))
        and value >= minimum
    ):
        return int(value)
    raise ArgumentError(argument, caller=caller, value=value)


def _template_chain(template_chain_index, caller=None):
    return _position(template_chain_index, "template_chain_index", caller, minimum=0)


def _flanks(flank_size, caller=None):
    return _position(flank_size, "flank_size", caller, minimum=1)


def _attempts(max_attempts, caller=None):
    return _position(max_attempts, "max_attempts", caller, minimum=1)


def _seconds(max_seconds, caller=None):
    if (
        isinstance(max_seconds, Real)
        and not isinstance(max_seconds, (bool, np.bool_))
        and np.isfinite(max_seconds)
        and max_seconds > 0
    ):
        return float(max_seconds)
    raise ArgumentError("max_seconds", caller=caller, value=max_seconds)


def _refinement(refinement, caller=None):
    if refinement is None:
        return None
    if isinstance(refinement, str) and refinement.casefold() == "openmm":
        return "OpenMM"
    raise ArgumentError("refinement", caller=caller, value=refinement)


def _fit_names(fit_atom_names, caller=None):
    names = _flat_atom_name_list(fit_atom_names, caller, argument="fit_atom_names")
    if not names or any(not name for name in names) or len(set(names)) != len(names):
        raise ArgumentError("fit_atom_names", caller=caller, value=fit_atom_names)
    return names


def _provenance(value, argument, caller):
    if value is None:
        return {}
    if isinstance(value, dict):
        try:
            return json.loads(json.dumps(value, allow_nan=False))
        except (TypeError, ValueError) as error:
            raise ArgumentError(argument, caller=caller, cause=error) from error
    raise ArgumentError(argument, caller=caller)


def _source(template_source, caller=None):
    return _provenance(template_source, "template_source", caller)


def _anchor_source(anchor_source, caller=None):
    return _provenance(anchor_source, "anchor_source", caller)


def _confidence(template_confidence, caller=None):
    if template_confidence is None or (
        isinstance(template_confidence, dict)
        and template_confidence.keys() <= {"plddt", "pae"}
    ):
        return template_confidence
    raise ArgumentError("template_confidence", caller=caller)


ARGUMENT_DIGESTERS = {
    "molecular_system": digest_molecular_system,
    "missing_residues": _missing,
    "residue_coordinates": _positions,
    "template": digest_template,
    "template_chain_index": _template_chain,
    "flank_size": _flanks,
    "fit_atom_names": _fit_names,
    "alignment_index": digest_alignment_index,
    "max_alignments": digest_max_alignments,
    "max_alignment_cells": digest_max_alignment_cells,
    "template_source": _source,
    "anchor_source": _anchor_source,
    "template_confidence": _confidence,
    "detection_report": _report,
    "engine": digest_engine,
    "random_seed": digest_random_seed,
    "max_attempts": _attempts,
    "max_seconds": _seconds,
    "refinement": _refinement,
    "group_pairs": _pairs,
    "selection": digest_selection,
    "structure_index": digest_structure_index,
    "clash_distance": _threshold,
    "pbc": digest_pbc,
    "syntax": digest_syntax,
    "attribute_policy": digest_attribute_policy,
    "return_recorda": digest_return_recorda,
    "return_report": digest_return_report,
    "skip_digestion": digest_skip_digestion,
}
