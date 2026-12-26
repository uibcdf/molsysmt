import numpy as np

from molsysmt._private.argdigest.record_metadata import is_record_writer, record_text
from molsysmt._private.smonitor import ArgumentError


def digest_id(id, caller=None):
    if is_record_writer(caller):
        return record_text(id, "id", caller)

    if isinstance(id, (tuple, list)):
        id = np.array(id)

    if isinstance(id, np.ndarray):
        return id

    raise ArgumentError("id", caller=caller, message=None)
