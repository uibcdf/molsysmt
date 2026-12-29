"""File transport and experimental native document I/O for text CIF."""

import gzip
from io import TextIOWrapper
from operator import index
from pathlib import Path
from tempfile import TemporaryDirectory

from molsysmt._private.files_and_directories import atomic_new_file


class CifFileHandler:
    """Internal handler for plain and gzip-compressed CIF data documents."""

    def __init__(self, filename):
        self.path = Path(filename)
        self.compressed = self.path.suffix == ".gz"

    def read_containers(self):
        """Read through the installed mmCIF provider for existing form adapters."""
        from mmcif.io import IoAdapter

        with TemporaryDirectory(prefix="molsysmt-cif-") as directory:
            return IoAdapter().readFile(self.path, outDirPath=directory)

    def read_document(self, *, tags=None):
        """Read all blocks with raw tags and value lexemes in input order.

        Optional tags select full CIF item names case-insensitively. The reader
        validates the complete file and retains the source order and row axes
        of selected items and loops. Absent names add no columns.
        """
        opener = gzip.open if self.compressed else open
        with opener(self.path, "rt", encoding="utf-8", newline="") as stream:
            text = stream.read()
        if tags is None:
            from molsysmt._rust import _parse_cif_text

            return _parse_cif_text(text)
        from molsysmt._rust import _parse_cif_columns

        return _parse_cif_columns(text, tags)

    def write_document(self, document):
        """Write a validated CIF document to a new path without replacing a file.

        The document is a list of (block name, tables) pairs. Each table is a
        tuple of (is loop, tags, values). Loop values are in row-major order.
        Values are raw CIF tokens including delimiters when present.
        """
        from molsysmt._rust import _write_cif_text

        text = _write_cif_text(document)
        with atomic_new_file(self.path) as staged:
            if self.compressed:
                with staged.open("wb") as raw:
                    with gzip.GzipFile(
                        filename="", fileobj=raw, mode="wb", mtime=0
                    ) as stream:
                        with TextIOWrapper(
                            stream, encoding="utf-8", newline=""
                        ) as output:
                            output.write(text)
            else:
                staged.write_text(text, encoding="utf-8", newline="")


def first_cif_container(containers, *, file_format, caller):
    """Apply the first-block convention used by the molecular form adapters."""
    from smonitor.integrations import context_extra, emit_from_catalog

    from molsysmt._private.smonitor import CATALOG, FormatError

    if not containers:
        raise FormatError(f"No data blocks in {file_format} input", caller=caller)
    if len(containers) > 1:
        emit_from_catalog(
            CATALOG["warnings"]["MultiContainerWarning"],
            extra=context_extra(
                caller=caller, operation="parse", extra={"format": file_format}
            ),
        )
    return containers[0]


def select_cif_container(containers, block_index, *, caller):
    """Select one zero-based data block from a parsed document."""
    from molsysmt._private.smonitor import ArgumentError

    position = index(block_index)
    if not 0 <= position < len(containers):
        raise ArgumentError(
            "cif_block_index",
            value=block_index,
            caller=caller,
            message=f"CIF data block indices must be in [0, {len(containers)}).",
        )
    return containers[position]
