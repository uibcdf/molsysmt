"""File transport for BinaryCIF."""

from os import fspath


class BinaryCifFileHandler:
    """Internal handler for plain and gzip-compressed BinaryCIF."""

    def __init__(self, filename):
        self.filename = fspath(filename)

    def read_containers(self):
        """Read the data blocks using the installed BinaryCIF provider."""
        from mmcif.io.BinaryCifReader import BinaryCifReader

        return BinaryCifReader().deserialize(self.filename)
