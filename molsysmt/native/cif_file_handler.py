"""File transport and experimental native document I/O for text CIF."""

import gzip
from io import BytesIO
from operator import index
from pathlib import Path
from tempfile import TemporaryDirectory

from molsysmt._private.files_and_directories import atomic_new_file

_MAX_DOCUMENT_BYTES = 512 * 1024 * 1024


def _read_document_bytes(path, compressed):
    """Bound decompressed CIF and BinaryCIF data before handing it to Rust."""
    opener = gzip.open if compressed else open
    with opener(path, "rb") as source, BytesIO() as output:
        while True:
            remaining = _MAX_DOCUMENT_BYTES - output.tell()
            part = source.read(min(remaining + 1, 1024 * 1024))
            if len(part) > remaining:
                raise ValueError("CIF document exceeds the materialized reader limit.")
            if not part:
                return output.getvalue()
            output.write(part)


def _write_document_bytes(path, compressed, payload):
    """Publish a new, reproducible file within the reader's size limit."""
    if len(payload) > _MAX_DOCUMENT_BYTES:
        raise ValueError("CIF document exceeds the materialized reader limit.")
    with atomic_new_file(Path(path)) as staged:
        if compressed:
            with staged.open("wb") as raw:
                with gzip.GzipFile(
                    filename="", fileobj=raw, mode="wb", mtime=0
                ) as output:
                    output.write(payload)
        else:
            staged.write_bytes(payload)


class CifFileHandler:
    """Internal handler for plain and gzip-compressed CIF data documents."""

    def __init__(self, filename):
        self.path = Path(filename)
        self.compressed = self.path.suffix.lower() == ".gz"
        self.file_format = "CIF_GZ" if self.compressed else "CIF"

    def read_containers(self):
        """Read through the installed mmCIF provider for existing form adapters."""
        from molsysmt._private.mmcif_io import load_io

        with TemporaryDirectory(prefix="molsysmt-cif-") as directory:
            return load_io().IoAdapter().readFile(self.path, outDirPath=directory)

    def read_document(self, *, tags=None):
        """Read all blocks with raw tags and value lexemes in input order.

        Optional tags select full CIF item names case-insensitively. The reader
        validates the complete file and retains the source order and row axes
        of selected items and loops. Absent names add no columns.
        """
        text = _read_document_bytes(self.path, self.compressed).decode("utf-8")
        if tags is None:
            from molsysmt._rust import _parse_cif_text

            return _parse_cif_text(text)
        from molsysmt._rust import _parse_cif_columns

        return _parse_cif_columns(text, tags)

    def read_native_containers(self, *, tags=None):
        """Adapt the selected items to PDBx tables in original block order."""
        return [
            self.container_from_block(block) for block in self.read_document(tags=tags)
        ]

    @staticmethod
    def _tables(block, fields, *, columnar=False):
        """Read row-oriented text loops and consolidate scalar categories."""
        from molsysmt._private.smonitor import FormatError

        caller = "molsysmt.native.cif_file_handler.CifFileHandler"
        name, items = block
        tables = {}
        for is_loop, tags, values in items:
            if fields is None:
                names = [tag[1:].partition(".") for tag in tags]
                if any(
                    not category or not attribute for category, _, attribute in names
                ):
                    raise FormatError(
                        "Expected a PDBx category and item.", caller=caller
                    )
                names = [(category, attribute) for category, _, attribute in names]
            else:
                names = [fields[tag.lower()] for tag in tags]
            category = names[0][0]
            key = category.lower()
            if any(name.lower() != key for name, _ in names):
                raise FormatError(
                    "A structural CIF loop spans multiple categories.", caller=caller
                )
            if key in tables and (is_loop or tables[key][1]):
                raise FormatError(f"Split CIF category {category!r}.", caller=caller)
            attributes = [attribute for _, attribute in names]
            if is_loop:
                width = len(attributes)
                if columnar and key == "atom_site":
                    rows = _ColumnRows(
                        [list(map(_value, values[col::width])) for col in range(width)],
                        len(values) // width,
                    )
                else:
                    rows = [
                        [_value(value) for value in values[start : start + width]]
                        for start in range(0, len(values), width)
                    ]
                tables[key] = (category, True, attributes, rows)
            else:
                _, _, columns, rows = tables.setdefault(
                    key, (category, False, [], [[]])
                )
                columns.append(attributes[0])
                rows[0].append(_value(values[0]))
        yield from tables.values()

    @classmethod
    def _projection_block(cls, block, fields):
        return _ProjectionBlock(block[0], cls._tables(block, fields, columnar=True))

    @staticmethod
    def container_from_block(block, *, fields=None):
        return _provider_block(block[0], CifFileHandler._tables(block, fields))

    def write_document(self, document):
        """Write a validated CIF document to a new path without replacing a file.

        The document is a list of (block name, tables) pairs. Each table is a
        tuple of (is loop, tags, values). Loop values are in row-major order.
        Values are raw CIF tokens including delimiters when present.
        """
        from molsysmt._rust import _write_cif_text

        payload = _write_cif_text(document).encode("utf-8")
        _write_document_bytes(self.path, self.compressed, payload)


def _value(lexeme):
    if lexeme[0] in {"'", '"'}:
        return lexeme[1:-1]
    if lexeme[0] == ";" and lexeme.endswith(("\n;", "\r;")):
        return lexeme[1:-3] if lexeme.endswith("\r\n;") else lexeme[1:-2]
    return lexeme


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


class _ColumnRows:
    """Expose indexed observations without keeping a transposed row matrix."""

    def __init__(self, columns, size):
        self.columns = columns
        self.size = size
        self.model_axis = None
        self.projection_engine = "python"

    def take(self, positions):
        """Keep independent model projections columnar."""
        return _ColumnRows(
            [[column[i] for i in positions] for column in self.columns], len(positions)
        )

    def __len__(self):
        return self.size

    def __getitem__(self, index):
        return tuple(column[index] for column in self.columns)

    def __iter__(self):
        return zip(*self.columns, strict=True)


class _ProjectionBlock:
    """Read-only category access used by the shared structural projection."""

    def __init__(self, name, tables):
        self.name = name
        self.tables = {
            key: _ProjectionTable(attributes, rows)
            for key, _, attributes, rows in tables
        }

    def getName(self):
        return self.name

    def getObj(self, key):
        return self.tables.get(key)

    def getObjNameList(self):
        return list(self.tables)

    def exists(self, key):
        return key in self.tables


class _ProjectionTable:
    def __init__(self, attributes, rows):
        self.attributes = attributes
        self.data = rows

    def getAttributeList(self):
        return self.attributes

    def hasAttribute(self, field):
        return field in self.attributes

    def getValue(self, field):
        return self.data[0][self.attributes.index(field)]

    def __iter__(self):
        return iter(self.data)


def _provider_block(name, tables):
    """Build independent mutable tables only for the external container form."""
    from mmcif.api.DataCategory import DataCategory
    from mmcif.api.PdbxContainers import DataContainer

    container = DataContainer(name)
    for category, _, attributes, rows in tables:
        container.append(
            DataCategory(
                category,
                attributeNameList=attributes,
                rowList=rows,
                copyInputData=False,
            )
        )
    return container
