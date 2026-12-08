from numbers import Integral

from molsysmt._private.smonitor import ArgumentError


def digest_history_stride(history_stride, caller=None):
    if history_stride is None:
        return None
    if isinstance(history_stride, Integral) and not isinstance(history_stride, bool):
        if history_stride > 0:
            return int(history_stride)
    raise ArgumentError("history_stride", value=history_stride, caller=caller)
