"""Share decoded inputs only for the lifetime of a query."""

from contextvars import ContextVar
from functools import wraps
from os import PathLike, fspath

_ACTIVE = ContextVar("molsysmt_query_inputs", default=None)
_SUFFIXES = (".yaml", ".yml", ".fasta", ".fa", ".pir", ".smi")


def with_query_readers(function):
    """Reuse each source document during detection, validation and conversion."""

    position = 1 if function.__name__ == "__init__" else 0

    @wraps(function)
    def scoped(*args, **kwargs):
        source = (
            args[position] if len(args) > position else kwargs.get("molecular_system")
        )
        if not isinstance(source, (str, PathLike, tuple, list)):
            return function(*args, **kwargs)
        items = source if isinstance(source, (tuple, list)) else (source,)
        paths = {
            fspath(item)
            for item in items
            if isinstance(item, (str, PathLike))
            and (str(item).endswith(_SUFFIXES) or str(item).startswith("smiles:"))
        }
        if not paths:
            return function(*args, **kwargs)
        active = _ACTIVE.get()
        if active is not None and paths <= active.keys():
            return function(*args, **kwargs)
        documents = {key: {} for key in paths}
        token = _ACTIVE.set(documents)
        try:
            return function(*args, **kwargs)
        finally:
            _ACTIVE.reset(token)
            documents.clear()

    return scoped


def read_input(item, decoder, *args):
    """Read each declared input once per decoder and argument tuple."""
    active = _ACTIVE.get()
    snapshots = active.get(fspath(item)) if active is not None else None
    if snapshots is None:
        return decoder(item, *args)
    key = (decoder, args)
    if key not in snapshots:
        snapshots[key] = decoder(item, *args)
    return snapshots[key]
