from molsysmt._private.smonitor import ArgumentError


def digest_prepared_model(prepared_model, caller=None):
    if prepared_model is None or isinstance(prepared_model, dict):
        return prepared_model
    raise ArgumentError("prepared_model", value=prepared_model, caller=caller)
