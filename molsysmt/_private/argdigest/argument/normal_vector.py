import numpy as np

from molsysmt._private.smonitor import ArgumentError


def digest_normal_vector(normal_vector, caller=None):

    if caller and caller.endswith(".build_position_restraint"):
        if normal_vector is None:
            return None
        if hasattr(normal_vector, "unit") or hasattr(normal_vector, "units"):
            raise ArgumentError("normal_vector", value=normal_vector, caller=caller)
        try:
            vector = np.asarray(normal_vector)
        except (TypeError, ValueError) as error:
            raise ArgumentError(
                "normal_vector", value=normal_vector, caller=caller
            ) from error
        if vector.shape != (3,) or vector.dtype.kind not in "iuf":
            raise ArgumentError("normal_vector", value=normal_vector, caller=caller)
        norm = np.linalg.norm(vector.astype(float))
        if not np.isfinite(norm) or not norm:
            raise ArgumentError("normal_vector", value=normal_vector, caller=caller)
        return vector / norm

    if isinstance(normal_vector, (list, tuple)):
        normal_vector = np.array(normal_vector, dtype=np.float64)
        normal_vector = normal_vector / np.linalg.norm(normal_vector)
        return normal_vector

    if isinstance(normal_vector, np.ndarray):
        if (len(normal_vector.shape) == 1) and (normal_vector.shape[0] == 3):
            normal_vector = normal_vector.astype(np.float64)
            normal_vector = normal_vector / np.linalg.norm(normal_vector)
            return normal_vector

    raise ArgumentError(
        "normal_vector", value=normal_vector, caller=caller, message=None
    )
