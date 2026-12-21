"""Internal boundary between XTC files, native Structures and the Rust codec."""

from os import fspath
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

from molsysmt import pyunitwizard as puw
from molsysmt._private.smonitor import ArgumentError
from molsysmt._recorda import captures_outputs, record_conversion_result

PRECISION_COLUMN = "xtc_precision"
PRECISION_UNIT = "1/nm"
DEFAULT_PRECISION = 1000.0
_CALLER = "molsysmt.native.xtc_file_handler"


class XtcFileHandler:
    """Own an indexed Rust trajectory handle and expose a local read cursor."""

    def __init__(self, filename):
        from molsysmt._rust import XtcFileReader

        self._native = XtcFileReader(fspath(filename))
        self._position = 0

    def __len__(self):
        return len(self._native)

    @property
    def n_atoms(self):
        return self._native.n_atoms

    def seek(self, index):
        if not 0 <= index <= len(self):
            raise IndexError("XTC structure index is out of bounds.")
        self._position = index

    def tell(self):
        return self._position

    def read(self, n_frames, atom_indices=None):
        if isinstance(atom_indices, slice):
            atom_indices = range(self.n_atoms)[atom_indices]
        if atom_indices is not None:
            indices = np.asarray(list(atom_indices))
            if (indices.size and indices.dtype.kind not in "iu") or np.any(
                (indices < -self.n_atoms) | (indices >= self.n_atoms)
            ):
                raise ArgumentError("atom_indices", value=atom_indices, caller=_CALLER)
            atom_indices = np.where(
                indices < 0, indices + self.n_atoms, indices
            ).tolist()
        data = self._native.read(self._position, n_frames, atom_indices)
        self._position += n_frames
        return data

    def close(self):
        self._native = None

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()


def write_structures(structures, output_filename):
    """Atomically write native coordinates, preserving stored XTC precision."""
    from molsysmt._rust import write_xtc

    count, n_atoms = structures.n_structures, structures.n_atoms
    if structures.coordinates is None or not count or not n_atoms:
        raise ArgumentError(
            "item",
            caller=_CALLER,
            message="XTC requires coordinates and a nonempty structure and atom axis.",
        )
    if output_filename is None:
        raise ArgumentError(
            "output_filename", caller=_CALLER, message="Supply an XTC output file."
        )
    target = Path(output_filename)
    steps = (
        np.arange(count)
        if structures.structure_id is None
        else np.asarray(structures.structure_id)
    )
    if (
        steps.dtype.kind not in "iu"
        or np.any(steps > np.iinfo(np.int32).max)
        or np.any(steps < np.iinfo(np.int32).min)
    ):
        raise ArgumentError(
            "item",
            caller=_CALLER,
            message="XTC structure IDs must fit signed 32-bit steps.",
        )
    xyz = puw.get_value(structures.coordinates, to_unit="nm")
    times = (
        np.arange(count)
        if structures.time is None
        else puw.get_value(structures.time, to_unit="ps")
    )
    cell = (
        None if structures.box is None else puw.get_value(structures.box, to_unit="nm")
    )
    precision = np.full(count, DEFAULT_PRECISION, dtype=np.float32)
    n_stored = 0
    try:
        stored = structures.get_column(PRECISION_COLUMN)
    except KeyError:
        pass
    else:
        mask = stored["covered"] & stored["current"]
        precision[mask] = puw.get_value(stored["values"], to_unit=PRECISION_UNIT)[mask]
        n_stored = int(mask.sum())
    record_outputs = captures_outputs()
    with TemporaryDirectory(prefix=".molsysmt-xtc-", dir=target.parent) as directory:
        staged = Path(directory) / target.name
        raw, absolute, differential = write_xtc(
            staged,
            np.asarray(xyz, dtype=np.float64),
            np.asarray(times, dtype=np.float64),
            np.asarray(steps, dtype=np.int64),
            precision,
            None if cell is None else np.asarray(cell, dtype=np.float64),
        )
        output_size = staged.stat().st_size if record_outputs else None
        staged.replace(target)
    if record_outputs:
        record_conversion_result(
            "trajectory_write",
            engine="molsysmt.rust",
            format="xtc",
            output_structures=count,
            output_atoms=n_atoms,
            time_defaulted=structures.time is None,
            step_defaulted=structures.structure_id is None,
            stored_precision_structures=n_stored if n_atoms > 9 else 0,
            default_precision_inverse_nm=DEFAULT_PRECISION if n_atoms > 9 else None,
            raw_structures=raw,
            absolute_structures=absolute,
            differential_structures=differential,
            output_size_bytes=output_size,
        )
    return str(target)
