"""Bounded reading of AMBER 10F8.3 coordinate records with explicit layout."""

from os import fstat
from pathlib import Path

import numpy as np

from molsysmt import pyunitwizard as puw
from molsysmt._private.argdigest import arg_digest
from molsysmt._private.argdigest.mdcrd import DIGEST_OPTIONS
from molsysmt._private.smonitor import ArgumentError, FormatError
from molsysmt._private.variables import is_all

_CALLER = "molsysmt.native.MDCRDFileHandler"


def _stamp(stream):
    stat = fstat(stream.fileno())
    return stat.st_dev, stat.st_ino, stat.st_size, stat.st_mtime_ns, stat.st_ctime_ns


def _positions(values, size, element):
    from molsysmt.basic._index_validation import validate_element_indices

    if is_all(values):
        return range(size)
    if values is None:
        raise ArgumentError(f"{element}_indices", caller=_CALLER)
    return validate_element_indices(
        None,
        values,
        element,
        f"{element}_indices",
        _CALLER,
        count_getter=lambda _: size,
    )


def _read_title(stream):
    title = stream.readline(4097)
    if len(title) > 4096 or not title.endswith(b"\n"):
        raise FormatError("Expected an AMBER MDCRD title line of at most 4096 bytes.")
    return title.rstrip(b"\r\n")


class MDCRDFileHandler:
    """Reading a fixed-width AMBER coordinate trajectory with known dimensions.

    Parameters
    ----------
    filename : str or pathlib.Path
        Path to an uncompressed MDCRD trajectory with one title line.
    n_atoms : int
        Positive atom count from the matching topology.
    box_shape : {'none', 'orthorhombic'}
        Use 'none' for coordinates alone. 'orthorhombic' requires a line
        of three lengths in angstroms after each structure and asserts
        right angles. Verify this assumption from the simulation input.

    Notes
    -----
    MDCRD supplies neither the atom count nor box angles. Distinct layouts
    can have identical bytes. This reader checks record widths and validates
    the requested values. It never infers the layout, time or structure IDs.
    File descriptors are scoped to each read. Reopen the reader after editing
    or replacing the source.

    .. versionadded:: 1.0.0
    """

    __slots__ = (
        "_path",
        "_atoms",
        "_box",
        "_start",
        "_stride",
        "_newline",
        "_stamp",
        "_size",
        "_title",
    )

    @arg_digest(**DIGEST_OPTIONS)
    def __init__(self, filename, *, n_atoms, box_shape):
        self._box = box_shape == "orthorhombic"
        self._atoms = int(n_atoms)
        self._path = Path(filename).absolute()
        with self._path.open("rb") as stream:
            self._stamp = _stamp(stream)
            self._title = _read_title(stream)
            self._start = stream.tell()
            first = stream.readline(83)
            self._newline = b"\r\n" if first.endswith(b"\r\n") else b"\n"
            n = 3 * self._atoms
            self._stride = 8 * (n + 3 * self._box) + len(self._newline) * (
                (n + 9) // 10 + self._box
            )
            remaining = self._stamp[2] - self._start
            if remaining:
                stream.seek(-1, 2)
                if stream.read(1) != b"\n":
                    remaining += len(self._newline)
            self._size, extra = divmod(remaining, self._stride)
            if extra or not self._size:
                raise FormatError(
                    "Incomplete MDCRD record. Check n_atoms, box_shape and line endings."
                )
            # Catch a wrong record shape even when the total byte count fits.
            self._row(stream, 0)

    @property
    def filename(self):
        """Return the absolute path used for each independent read."""
        return self._path

    @property
    def n_atoms(self):
        """Return the declared number of particles in each record."""
        return self._atoms

    @property
    def box_shape(self):
        """Return the box convention supplied with the atom count."""
        return "orthorhombic" if self._box else "none"

    @property
    def title(self):
        """Return the original title bytes without the line ending."""
        return self._title

    def __len__(self):
        return self._size

    def _check(self, stream):
        if self._stamp != _stamp(stream):
            raise FormatError(
                "The MDCRD source changed. Open a new reader before querying it."
            )

    def _row(self, stream, index):
        stream.seek(self._start + index * self._stride)
        raw = stream.read(self._stride)
        if index == self._size - 1 and len(raw) == self._stride - len(self._newline):
            raw += self._newline
        if len(raw) != self._stride:
            raise FormatError(f"Incomplete MDCRD structure at position {index}.")
        full, partial = divmod(self._atoms * 3, 10)
        width = 80 + len(self._newline)
        data = np.frombuffer(raw[: full * width], dtype=np.uint8).reshape(full, width)
        tail = raw[full * width :]
        valid = np.all(data[:, 80:] == np.frombuffer(self._newline, dtype=np.uint8))
        if partial:
            valid = valid and tail[8 * partial :].startswith(self._newline)
        if self._box:
            valid = valid and tail.endswith(self._newline)
        try:
            if not valid:
                raise ValueError
            packed = raw.translate(None, b"\r\n")
            if len(packed) != 24 * (self._atoms + self._box):
                raise ValueError
            values = np.frombuffer(packed, dtype="S8").astype(np.float64)
            if not np.isfinite(values).all() or (
                self._box and (values[-3:] <= 0).any()
            ):
                raise ValueError
        except ValueError as exc:
            raise FormatError(
                f"Invalid MDCRD structure at position {index}. Check values, n_atoms and box_shape."
            ) from exc
        return values

    def _read(self, atom_indices="all", structure_indices="all"):
        from molsysmt.native import Structures

        atoms = _positions(atom_indices, self._atoms, "atom")
        rows = _positions(structure_indices, len(self), "structure")
        xyz = np.empty((len(rows), len(atoms), 3))
        select = slice(None) if is_all(atom_indices) else atoms
        box = np.zeros((len(rows), 3, 3)) if self._box else None
        with self._path.open("rb") as stream:
            self._check(stream)
            for i, index in enumerate(rows):
                values = self._row(stream, index)
                xyz[i] = values[: self._atoms * 3].reshape(-1, 3)[select]
                if box is not None:
                    np.fill_diagonal(box[i], values[-3:])
            self._check(stream)
        return Structures(
            coordinates=puw.quantity(xyz, "angstroms", standardized=True),
            box=None
            if box is None
            else puw.quantity(box, "angstroms", standardized=True),
        )
