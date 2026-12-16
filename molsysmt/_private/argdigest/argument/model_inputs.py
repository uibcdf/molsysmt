"""Check the original inputs required to verify a prepared model."""

from molsysmt._private.smonitor import ArgumentError


def digest_model_inputs(model_inputs, caller=None):
    if model_inputs is None:
        return None

    from molsysmt.native import MolSys

    from ..amber_inheritance import _model

    if (
        not isinstance(model_inputs, dict)
        or model_inputs.keys() != {"molecular_system", "prepared_model"}
        or not isinstance(model_inputs["molecular_system"], MolSys)
    ):
        raise ArgumentError(
            "model_inputs",
            caller=caller,
            message="Supply the dry molecular_system and prepared_model together.",
        )
    _model(model_inputs["prepared_model"], "model_inputs", caller)
    return model_inputs
