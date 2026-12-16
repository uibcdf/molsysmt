"""Validate a whole-inventory particle charge comparison."""

from numbers import Real

import numpy as np

from molsysmt._private.smonitor import ArgumentError

from .argument.chemical_state import digest_chemical_state
from .argument.parameter_set_index import digest_parameter_set_index
from .argument.return_recorda import digest_return_recorda
from .argument.skip_digestion import digest_skip_digestion

DIGEST_OPTIONS = dict(
    digestion_source=__name__, digestion_style="registry", strictness="error"
)


def _model(model, caller=None):
    from molsysmt.native import MolecularMechanics, MolecularMechanicsDict, MolSys

    if isinstance(model, (MolSys, MolecularMechanics, MolecularMechanicsDict)):
        return model
    raise ArgumentError(
        "model",
        caller=caller,
        message="Supply a native model or typed mechanics dictionary.",
    )


def _convention(charge_convention, caller=None):
    if isinstance(charge_convention, str) and charge_convention in {
        "formal",
        "effective",
    }:
        return charge_convention
    raise ArgumentError(
        "charge_convention", caller=caller, message="Choose 'formal' or 'effective'."
    )


def _state(chemical_state, caller=None):
    if chemical_state is None:
        return None
    return digest_chemical_state(
        chemical_state, caller=caller, native_chemical_state=True
    )


def _expected(expected_total_charge, caller=None):
    from molsysmt._private.partial_charges import _charge_value

    return _charge_value(expected_total_charge, caller=caller)


def _tolerance(charge_tolerance, caller=None):
    from molsysmt import pyunitwizard as puw

    try:
        if puw.is_quantity(charge_tolerance):
            value = np.asanyarray(
                puw.get_value(charge_tolerance, to_unit="elementary_charge")
            )
            if value.ndim or np.ma.isMaskedArray(value):
                raise ValueError
            charge_tolerance = value.item()
        if isinstance(charge_tolerance, Real) and not isinstance(
            charge_tolerance, (bool, np.bool_)
        ):
            value = float(charge_tolerance)
            if np.isfinite(value) and value >= 0:
                return value
    except (TypeError, ValueError, OverflowError):
        pass
    raise ArgumentError(
        "charge_tolerance",
        caller=caller,
        message="Supply a finite nonnegative absolute tolerance in elementary charge.",
    )


ARGUMENT_DIGESTERS = {
    "model": _model,
    "charge_convention": _convention,
    "expected_total_charge": _expected,
    "charge_tolerance": _tolerance,
    "chemical_state": _state,
    "parameter_set_index": digest_parameter_set_index,
    "return_recorda": digest_return_recorda,
    "skip_digestion": digest_skip_digestion,
}
