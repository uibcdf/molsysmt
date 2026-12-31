"""File transport and experimental native document I/O for BinaryCIF."""

from os import fspath

from .cif_file_handler import (
    _ProjectionBlock,
    _provider_block,
    _read_document_bytes,
    _write_document_bytes,
)


class BinaryCifFileHandler:
    """Internal handler for plain and gzip-compressed BinaryCIF."""

    def __init__(self, filename):
        self.filename = fspath(filename)
        self.compressed = self.filename.lower().endswith(".gz")
        self.file_format = "BCIF_GZ" if self.compressed else "BCIF"

    def read_containers(self):
        """Read the data blocks using the installed BinaryCIF provider."""
        from mmcif.io.BinaryCifReader import BinaryCifReader

        return BinaryCifReader().deserialize(self.filename)

    def read_document(self, *, tags=None):
        """Return ordered blocks, categories, typed columns and source masks.

        Full item names select columns case-insensitively. Only selected
        payloads are decoded. Block names and file order are retained.
        """
        from molsysmt._rust import _parse_bcif

        payload = _read_document_bytes(self.filename, self.compressed)
        return _parse_bcif(payload, tags)

    def write_document(self, document):
        """Write a new BinaryCIF 0.3 document, preserving the logical columns.

        Each (header, categories) block contains (name, row_count, columns)
        categories. A column is (name, values, mask). Values are integer,
        float or text lists. Mask bytes 0, 1 and 2 mean present, inapplicable
        and unknown respectively. None denotes an absent mask.
        """
        from molsysmt._rust import _write_bcif

        _write_document_bytes(self.filename, self.compressed, _write_bcif(document))

    def read_native_containers(self, *, tags=None):
        """Adapt decoded columns to the existing molecular projection boundary."""
        blocks = self.read_document(tags=tags)
        return [
            _provider_block(block[0], self._tables(block, None, consume=True))
            for block in blocks
        ]

    @staticmethod
    def container_from_block(block, *, fields=None):
        """Project a caller-owned block without modifying its masks or values."""
        return _provider_block(block[0], BinaryCifFileHandler._tables(block, fields))

    @classmethod
    def _projection_block(cls, block, fields):
        return _ProjectionBlock(block[0], cls._tables(block, fields, lazy=True))

    @staticmethod
    def _tables(block, fields, *, consume=False, lazy=False):
        for name, size, columns in block[1]:
            attributes, data = [], []
            category = name[1:]
            for field, values, mask in columns:
                if fields is not None:
                    category, field = fields[f"{name}.{field}".lower()]
                attributes.append(field)
                if mask is not None:
                    if not consume:
                        values = values.copy()
                    for index, code in enumerate(mask):
                        if code:
                            values[index] = "." if code == 1 else "?"
                data.append(values)
            if consume and size > 4096:
                # Restore sharing for repetitive atom labels after the Rust-to-Python
                # transfer. Bound the per-column dictionary even for unique IDs.
                for values in data:
                    _share_repeated_labels(values)
            rows = (
                _ColumnRows(data, size)
                if lazy
                else list(map(list, zip(*data, strict=True)))
            )
            yield category, True, attributes, rows


class _ColumnRows:
    """Expose indexed observations without keeping a transposed row matrix."""

    def __init__(self, columns, size):
        self.columns = columns
        self.size = size

    def __len__(self):
        return self.size

    def __getitem__(self, index):
        return tuple(column[index] for column in self.columns)

    def __iter__(self):
        return zip(*self.columns, strict=True)


def _share_repeated_labels(values):
    sample = values[:512]
    if not all(isinstance(v, str) for v in sample):
        return
    labels = {v: v for v in sample if len(v) > 1}
    if not labels or len(labels) > 128:
        return
    values[:] = [labels.get(v, v) for v in values]
