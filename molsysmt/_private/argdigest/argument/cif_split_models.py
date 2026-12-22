import numpy as np

from molsysmt._private.smonitor import ArgumentError


def digest_cif_split_models(cif_split_models, caller=None):
    """Checking the request for independent CIF structures."""
    if isinstance(cif_split_models, (bool, np.bool_)):
        return bool(cif_split_models)
    raise ArgumentError("cif_split_models", value=cif_split_models, caller=caller)
