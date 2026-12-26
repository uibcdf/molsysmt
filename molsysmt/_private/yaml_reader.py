"""Share decoded MolSysMT YAML inputs only for the lifetime of a query."""

from contextvars import ContextVar
from functools import wraps
from os import PathLike, fspath
from pathlib import Path

_ACTIVE = ContextVar("molsysmt_yaml_inputs", default=None)
_SUFFIXES = (".yaml", ".yml")


def with_yaml_readers(function):
    """Reuse each source document during detection, validation and conversion."""

    @wraps(function)
    def scoped(*args, **kwargs):
        source = args[0] if args else kwargs.get("molecular_system")
        if not isinstance(source, (str, PathLike, tuple, list)):
            return function(*args, **kwargs)
        items = source if isinstance(source, (tuple, list)) else (source,)
        paths = {
            fspath(item)
            for item in items
            if isinstance(item, (str, PathLike)) and str(item).endswith(_SUFFIXES)
        }
        if not paths:
            return function(*args, **kwargs)
        active = _ACTIVE.get()
        if active is not None and paths <= active.keys():
            return function(*args, **kwargs)
        documents = dict.fromkeys(paths)
        token = _ACTIVE.set(documents)
        try:
            return function(*args, **kwargs)
        finally:
            _ACTIVE.reset(token)
            documents.clear()

    return scoped


def read_document(item):
    """Read a source snapshot. Only input paths belong to the current scope."""
    import yaml

    active = _ACTIVE.get()
    key = fspath(item)
    scoped = active is not None and key in active
    if scoped and active[key] is not None:
        return active[key]
    with open(item, encoding="utf-8") as stream:
        data = yaml.safe_load(stream)
    if scoped:
        active[key] = data
    return data


def is_yaml_document(item, kind):
    """Detect native documents from their format and kind fields."""
    if not isinstance(item, (str, PathLike)) or not str(item).endswith(_SUFFIXES):
        return False
    if not Path(item).is_file():
        return False
    try:
        data = read_document(item)
    except (ImportError, OSError, UnicodeError, ValueError):
        return False
    except Exception as error:
        from yaml import YAMLError

        if isinstance(error, YAMLError):
            return False
        raise
    return (
        isinstance(data, dict)
        and data.get("format") == "molsysmt"
        and data.get("kind") == kind
    )
