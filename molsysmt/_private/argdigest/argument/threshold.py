from molsysmt import pyunitwizard as puw
from molsysmt._private.smonitor import ArgumentError

from ._quantity_parsing import parse_quantity_string

common_functions_with_threshold = [
    "molsysmt.native.molsys.add_missing_bonds",
    "molsysmt.structure.get_contacts.get_contacts",
    "molsysmt.structure.get_group_contacts.get_group_contacts",
    "molsysmt.build.remove_overlapping_molecules.remove_overlapping_molecules",
]

common_functions_with_threshold_and_None = [
    "molsysmt.structure.get_neighbors.get_neighbors",
]


def digest_threshold(threshold, caller=None):

    if isinstance(threshold, str):
        threshold = parse_quantity_string("threshold", threshold, caller=caller)

    if caller in common_functions_with_threshold:
        if puw.is_quantity(threshold):
            if puw.check(threshold, dimensionality={"[L]": 1}):
                return puw.standardize(threshold)

    elif caller in common_functions_with_threshold_and_None:
        if threshold is None:
            return None

        if puw.is_quantity(threshold):
            if puw.check(threshold, dimensionality={"[L]": 1}):
                return puw.standardize(threshold)

    raise ArgumentError("threshold", value=threshold, caller=caller, message=None)
