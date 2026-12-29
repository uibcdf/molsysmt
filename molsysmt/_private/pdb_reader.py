"""Own a parsed PDB reference for the duration of a single conversion."""

from contextlib import ExitStack, closing, contextmanager
from contextvars import ContextVar
from functools import wraps
from os import PathLike, fspath

_ACTIVE = ContextVar("molsysmt_conversion_pdb_readers", default=None)


def has_pdb_cell(lines):
    """Inspect only the crystallographic record, without building all models."""
    from molsysmt.native._pdb_file_handler_content import _cryst1_cell

    return any(
        _cryst1_cell(line) is not None for line in lines if line.startswith("CRYST1")
    )


def file_has_pdb_cell(item):
    """Use the conversion snapshot when one was requested for this file."""
    scope = _ACTIVE.get()
    if scope is not None and fspath(item) in scope[0]:
        with pdb_reader(item) as reader:
            return reader.content.cryst1 is not None
    with open(item) as stream:
        return has_pdb_cell(stream)


def with_pdb_readers(function):
    """Let validation, selection and materialization read the same input snapshot."""

    @wraps(function)
    def scoped(*args, **kwargs):
        source = args[0] if args else kwargs.get("molecular_system")
        items = source if isinstance(source, (tuple, list)) else (source,)
        readers = {
            fspath(item): None
            for item in items
            if isinstance(item, (str, PathLike)) and str(item).endswith(".pdb")
        }
        if not readers:
            return function(*args, **kwargs)

        with ExitStack() as stack:
            token = _ACTIVE.set((readers, stack))
            try:
                return function(*args, **kwargs)
            finally:
                _ACTIVE.reset(token)
                # Copied contexts must not reuse a finished stack.
                readers.clear()

    return scoped


@contextmanager
def pdb_reader(item):
    """Borrow a private reader. A handler returned to a caller has its own lifetime."""
    from molsysmt.form.molsysmt_PDBFileHandler.to_molsysmt_PDBFileHandler import (
        to_molsysmt_PDBFileHandler,
    )

    scope = _ACTIVE.get()
    key = fspath(item)
    if scope is None or key not in scope[0]:
        with closing(to_molsysmt_PDBFileHandler(item, skip_digestion=True)) as reader:
            yield reader
        return

    readers, stack = scope
    if readers[key] is None:
        reader = to_molsysmt_PDBFileHandler(item, skip_digestion=True)
        readers[key] = stack.enter_context(closing(reader))
    yield readers[key]
