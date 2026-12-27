"""Read selected structures from the two MolSysMT coordinate streams."""

from itertools import islice
from math import prod
from os import fstat

import numpy as np

from molsysmt import pyunitwizard as puw
from molsysmt._private.query_readers import read_input
from molsysmt._private.variables import is_all


def record_document(method, *, shape=None, atom_order="requested", **facts):
    from molsysmt._recorda import record_conversion_result

    if shape is not None:
        facts.update(
            n_structures=int(shape[0]),
            n_atoms=int(shape[1]),
            atom_order=atom_order,
            structure_order="requested",
            length_unit="nm",
        )
    record_conversion_result("coordinate_document", method=method, **facts)


def select_coordinates(data, atoms, rows):
    """Gather both axes together without materializing unselected structures."""
    if is_all(rows):
        return data if is_all(atoms) else data[:, atoms, :]
    if is_all(atoms):
        return data[rows]
    return data[np.ix_(rows, atoms)]


def _identity(stream):
    stat = fstat(stream.fileno())
    return stat.st_dev, stat.st_ino, stat.st_size, stat.st_mtime_ns


class _TextIndex:
    """Store byte offsets, never coordinate payloads or open file handles."""

    def __init__(self, path):
        with open(path, "rb") as stream:
            self.identity = _identity(stream)
            self.n_structures, self.n_atoms = map(int, stream.readline().split())
            if self.n_structures < 0 or self.n_atoms < 0:
                raise ValueError("XYZ counts must be nonnegative.")
            self.offsets = [stream.tell()]

    def read(self, path, atoms, rows):
        if is_all(rows):
            rows = range(self.n_structures)
        n_atoms = self.n_atoms if is_all(atoms) else len(atoms)
        output = np.empty((len(rows), n_atoms, 3))
        with open(path, "rb") as stream:
            if self.identity != _identity(stream):
                raise ValueError("The XYZ file changed during traversal.")
            for position, row in enumerate(rows):
                if row < 0 or row >= self.n_structures:
                    raise IndexError("Structure index outside the XYZ stream.")
                if not self.n_atoms:
                    continue
                # Forward seeks scan intervening lines without parsing floats.
                if row >= len(self.offsets):
                    stream.seek(self.offsets[-1])
                    while row >= len(self.offsets):
                        for _ in range(self.n_atoms):
                            if not stream.readline():
                                raise ValueError("Truncated XYZ structure.")
                        self.offsets.append(stream.tell())
                stream.seek(self.offsets[row])
                values = np.loadtxt(
                    islice(stream, self.n_atoms), comments=None, ndmin=2
                )
                if values.shape != (self.n_atoms, 3):
                    raise ValueError("XYZ structure size disagrees with the header.")
                if row + 1 == len(self.offsets):
                    self.offsets.append(stream.tell())
                output[position] = values if is_all(atoms) else values[atoms]
        return output


def text_shape(path):
    index = read_input(path, _TextIndex)
    return index.n_structures, index.n_atoms


def read_text(path, atoms, rows):
    return read_input(path, _TextIndex).read(path, atoms, rows)


class _BinaryIndex:
    """Validate the shape record against the numeric .npy payload before mapping."""

    def __init__(self, path):
        with open(path, "rb") as stream:
            self.identity = _identity(stream)
            declared = np.load(stream, allow_pickle=False)
            version = np.lib.format.read_magic(stream)
            reader = {
                (1, 0): np.lib.format.read_array_header_1_0,
                (2, 0): np.lib.format.read_array_header_2_0,
            }.get(version)
            if reader is None:
                raise ValueError("Unsupported XYZNPY array version.")
            shape, fortran, dtype = reader(stream)
            if (
                declared.shape != (3,)
                or declared.dtype.kind not in "iu"
                or len(shape) != 3
                or shape[2] != 3
                or min(shape) < 0
                or tuple(declared) != shape
                or dtype.kind not in "iuf"
            ):
                raise ValueError("Invalid XYZNPY coordinate shape or dtype.")
            self.offset = stream.tell()
            if self.offset + prod(shape) * dtype.itemsize != self.identity[2]:
                raise ValueError("XYZNPY payload length disagrees with the header.")
            self.shape = shape
            self.dtype = dtype
            self.order = "F" if fortran else "C"

    def read(self, path, atoms, rows):
        with open(path, "rb") as stream:
            if self.identity != _identity(stream):
                raise ValueError("The XYZNPY file changed during traversal.")
            if prod(self.shape):
                data = np.memmap(
                    stream,
                    self.dtype,
                    mode="r",
                    offset=self.offset,
                    shape=self.shape,
                    order=self.order,
                )
            else:
                data = np.empty(self.shape, dtype=self.dtype)
            result = select_coordinates(data, atoms, rows)
            # Advanced indexing already owns an independent allocation.
            return np.array(result) if result is data else np.asarray(result)


def binary_shape(path):
    return read_input(path, _BinaryIndex).shape


def read_binary(path, atoms, rows):
    return read_input(path, _BinaryIndex).read(path, atoms, rows)


def write_binary(path, coordinates):
    with open(path, "wb") as stream:
        np.save(stream, coordinates.shape, allow_pickle=False)
        np.save(stream, coordinates, allow_pickle=False)
    return path


def quantity_nm(coordinates):
    return puw.standardize(puw.quantity(coordinates, "nm"))
