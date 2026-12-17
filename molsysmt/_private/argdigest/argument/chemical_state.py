"""Validating the public chemical-state resolver argument."""

import numpy as np

from molsysmt._private.smonitor import ArgumentError


def digest_chemical_state(
    chemical_state, caller=None, native_chemical_state=False, parameter_set_choice=False
):
    """Preserve omission for state-bound sets and normalize explicit state selectors."""

    if chemical_state is None:
        # A saved parameter set supplies its own state. Preserve omission.
        return None if parameter_set_choice else "reference"
    if isinstance(chemical_state, str) and chemical_state.lower() in {
        "reference",
        "structure",
    }:
        value = chemical_state.lower()
        if value != "structure" or not native_chemical_state:
            return value
    if isinstance(chemical_state, (int, np.integer)) and not isinstance(
        chemical_state, (bool, np.bool_)
    ):
        chemical_state = int(chemical_state)
        if chemical_state >= 0:
            return chemical_state
    raise ArgumentError(
        argument="chemical_state", value=chemical_state, caller=caller, message=None
    )
