"""File transport and experimental native document I/O for BinaryCIF."""

from os import fspath

from .cif_file_handler import _read_document_bytes, _write_document_bytes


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
        return [
            self.container_from_block(block) for block in self.read_document(tags=tags)
        ]

    @staticmethod
    def container_from_block(block, *, fields=None):
        """Apply the column masks once, at the PDBx projection boundary."""
        from mmcif.api.DataCategory import DataCategory
        from mmcif.api.PdbxContainers import DataContainer

        header, categories = block
        container = DataContainer(header)
        for name, _, columns in categories:
            attributes, data = [], []
            category = name[1:]
            for field, values, mask in columns:
                if fields is not None:
                    category, field = fields[f"{name}.{field}".lower()]
                attributes.append(field)
                if mask is not None:
                    values = values.copy()
                    for index, code in enumerate(mask):
                        if code:
                            values[index] = "." if code == 1 else "?"
                data.append(values)
            container.append(
                DataCategory(
                    category,
                    attributeNameList=attributes,
                    rowList=list(map(list, zip(*data, strict=True))),
                    copyInputData=False,
                )
            )
        return container
