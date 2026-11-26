from os import PathLike
from pathlib import Path

from molsysmt._private.smonitor import ArgumentError


def digest_parameter_files(parameter_files, caller=None):
    if isinstance(parameter_files, (list, tuple)) and all(
        isinstance(path, (str, PathLike)) and Path(path).suffix.lower() == ".xml"
        for path in parameter_files
    ):
        return tuple(Path(path) for path in parameter_files)
    raise ArgumentError("parameter_files", value=parameter_files, caller=caller)
