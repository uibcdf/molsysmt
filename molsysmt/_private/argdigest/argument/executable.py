"""Validating an external executable name or path."""

from os import PathLike, fspath

from molsysmt._private.smonitor import ArgumentError


def digest_executable(executable, caller=None):
    if isinstance(executable, (str, PathLike)):
        path = fspath(executable)
        if isinstance(path, str) and path and "\0" not in path:
            return path
    raise ArgumentError("executable", value=executable, caller=caller)
