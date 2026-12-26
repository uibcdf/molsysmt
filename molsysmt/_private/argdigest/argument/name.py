import numpy as np

from molsysmt._private.argdigest.record_metadata import is_record_writer, record_text
from molsysmt._private.smonitor import ArgumentError


def digest_name(name, caller=None):
    if is_record_writer(caller):
        return record_text(name, "name", caller)

    if isinstance(name, (tuple, list)):
        name = np.asarray(name)

    if isinstance(name, np.ndarray):
        return name

    raise ArgumentError("name", caller=caller, message=None)
