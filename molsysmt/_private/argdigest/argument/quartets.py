import numpy as np

from molsysmt._private.smonitor import ArgumentError


def digest_quartets(quartets, caller=None):

    if caller and caller.endswith(".build_dihedral_restraint"):
        from ._correspondence_axes import _has_units, flat_axis

        if (
            not isinstance(quartets, (list, tuple, np.ndarray))
            or _has_units(quartets)
            or np.ma.is_masked(quartets)
        ):
            raise ArgumentError("quartets", value=quartets, caller=caller)
        try:
            rows = (
                quartets
                if len(quartets) and isinstance(quartets[0], (list, tuple, np.ndarray))
                else [quartets]
            )
            axes = [flat_axis(row, "quartets", caller) for row in rows]
            if axes and all(
                isinstance(row, np.ndarray) and row.shape == (4,) for row in axes
            ):
                return np.stack(axes)
        except (TypeError, ValueError, IndexError):
            pass
        raise ArgumentError("quartets", value=quartets, caller=caller)

    if quartets is None:
        return None

    if isinstance(quartets, (list, tuple, np.ndarray)):
        if not isinstance(quartets, np.ndarray):
            quartets = np.array(quartets)
        shape = quartets.shape
        if len(shape) == 1:
            if shape[0] == 4:
                return quartets[np.newaxis, :]
        if len(shape) == 2:
            if shape[1] == 4:
                return quartets

    raise ArgumentError("quartets", value=quartets, caller=caller, message=None)
