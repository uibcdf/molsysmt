"""Argument registry for explicit residue insertion and peptide geometry."""

from collections.abc import Mapping

from molsysmt._private.smonitor import ArgumentError

from .argument._quantity_parsing import parse_quantity_string
from .argument.attribute_policy import digest_attribute_policy
from .argument.molecular_system import digest_molecular_system
from .argument.pbc import digest_pbc
from .argument.return_report import digest_return_report
from .argument.selection import digest_selection
from .argument.skip_digestion import digest_skip_digestion
from .argument.structure_index import digest_structure_index
from .argument.syntax import digest_syntax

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


ARGUMENT_DIGESTERS = {
    "molecular_system": digest_molecular_system,
    "missing_residues": _missing,
    "residue_coordinates": _positions,
    "detection_report": _report,
    "group_pairs": _pairs,
    "selection": digest_selection,
    "structure_index": digest_structure_index,
    "clash_distance": _threshold,
    "pbc": digest_pbc,
    "syntax": digest_syntax,
    "attribute_policy": digest_attribute_policy,
    "return_report": digest_return_report,
    "skip_digestion": digest_skip_digestion,
}
