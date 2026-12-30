"""Share decoded inputs only for the lifetime of a query."""

from contextlib import contextmanager
from contextvars import ContextVar
from functools import wraps
from os import PathLike, fspath

_ACTIVE = ContextVar("molsysmt_query_inputs", default=None)
_TRAJECTORIES = (".xyz", ".xyznpy", ".crd")
_SUFFIXES = _TRAJECTORIES + (
    ".inpcrd",
    ".top",
    ".yaml",
    ".yml",
    ".fasta",
    ".fa",
    ".pir",
    ".smi",
)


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
            and (
                str(item).endswith(_SUFFIXES)
                or str(item).startswith(
                    ("smiles:", "uniprot_id:", "AF-", "alphafold_id:")
                )
                # Scope possible PDB and UniProt accessions without importing a form or
                # deciding whether a short literal is a molecular identifier.
                or len(str(item)) in {4, 6, 10}
                or str(item)[:3].lower() == "pdb"
            )
        }
        if not paths:
            return function(*args, **kwargs)
        active = _ACTIVE.get()
        if active is not None and paths <= active.keys():
            return function(*args, **kwargs)
        documents = {key: {} for key in paths}
        with reader_scope(documents):
            return function(*args, **kwargs)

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


@contextmanager
def reader_scope(documents):
    """Keep an input snapshot local to a call, including nested queries."""
    token = _ACTIVE.set(documents)
    try:
        yield
    finally:
        _ACTIVE.reset(token)


def trajectory_readers():
    """Keep coordinate file indexes for one iterator only."""
    return {
        key: value
        for key, value in (_ACTIVE.get() or {}).items()
        if key.endswith(_TRAJECTORIES)
    }
