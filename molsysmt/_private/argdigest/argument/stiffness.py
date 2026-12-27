import numpy as np

from molsysmt._private.smonitor import ArgumentError

from ._quantity_parsing import parse_quantity_string


def digest_stiffness(stiffness, caller=None):
    if stiffness is None:
        return None
    from molsysmt.native._mechanical_vectors import normalize_vectors

    try:
        q = (
            parse_quantity_string("stiffness", stiffness, caller)
            if isinstance(stiffness, str)
            else stiffness
        )
        k = normalize_vectors({"stiffness": q}, {"stiffness": "kJ/mol/radian**2"})[
            "stiffness"
        ]
        if k.ndim or not np.isfinite(k) or k <= 0:
            raise ValueError
        return float(k)
    except Exception as error:
        raise ArgumentError(
            "stiffness",
            value=stiffness,
            caller=caller,
            message="Supply a positive finite scalar stiffness in kJ or kcal per mole per squared radian or degree.",
            cause=error,
        ) from error
