"""Read the fixed-population H5MD trajectory profile through HDF5."""

from os import PathLike

import h5py
import numpy as np

from molsysmt import pyunitwizard as puw
from molsysmt._private.h5msm_storage.indexing import read_atom_rows, read_rows
from molsysmt._private.variables import is_all
from molsysmt._recorda import (
    captures_outputs,
    record_conversion_result,
    record_selection,
)
from molsysmt.native.structures import Structures

_UNITS = {
    "length": {"nm": "nm", "angstrom": "angstrom", "Å": "angstrom"},
    "time": {"ps": "ps", "fs": "fs", "ns": "ns"},
    "velocity": {"nm/ps": "nm/ps", "nm ps-1": "nm/ps", "angstrom/fs": "angstrom/fs"},
}
_GMX_UNITS = {"length": "nm", "time": "ps", "velocity": "nm/ps"}


def _text(value):
    if isinstance(value, bytes):
        return value.decode("utf-8")
    return value if isinstance(value, str) else None


def _positions(indices, size, name):
    if is_all(indices):
        return None
    values = np.atleast_1d(indices)
    if values.ndim != 1 or (values.size and values.dtype.kind not in "iu"):
        raise ValueError(f"{name} must contain integer positions.")
    if np.any(values >= size) or np.any(values < -size):
        raise IndexError(f"{name} contains a position outside the stored axis.")
    values = values.astype(np.int64)
    return np.where(values < 0, values + size, values)


def _axis(group, name, count, kinds):
    value = group.get(name)
    if (
        not isinstance(value, h5py.Dataset)
        or value.shape != (count,)
        or value.dtype.kind not in kinds
    ):
        raise ValueError(
            f"{group.name}/{name} must contain one explicit value per sample."
        )
    return value


class H5mdFileHandler:
    """Read one fixed particle population in source order through a local handle."""

    def __init__(self, filename: str | PathLike):
        self._file = h5py.File(filename, "r")
        try:
            self._initialize()
        except BaseException:
            self.close()
            raise

    def _initialize(self):
        metadata = self._file.get("h5md")
        if not isinstance(metadata, h5py.Group):
            raise ValueError("Missing H5MD metadata group.")
        version = np.asarray(metadata.attrs.get("version"))
        if (
            version.shape != (2,)
            or version.dtype.kind not in "iu"
            or tuple(version)
            not in (
                (1, 0),
                (1, 1),
            )
        ):
            raise ValueError("This reader requires H5MD 1.0 or 1.1.")
        self._version = version.tolist()
        creator = metadata.get("creator")
        self._creator = (
            _text(creator.attrs.get("name")) if creator is not None else None
        )
        particles = self._file.get("particles")
        if not isinstance(particles, h5py.Group) or len(particles) != 1:
            raise ValueError("This H5MD reader requires one particle population.")
        self._group = next(iter(particles.values()))
        if not isinstance(self._group, h5py.Group):
            raise ValueError("An H5MD particle population must be a group.")
        self._position = self._group.get("position")
        data = self._vectors(self._position, "position")
        self._length, self.n_atoms, _ = data.shape
        self._step = _axis(self._position, "step", self._length, "iu")
        self._time = (
            _axis(self._position, "time", self._length, "iuf")
            if "time" in self._position
            else None
        )

    @staticmethod
    def _vectors(group, name):
        value = group.get("value") if isinstance(group, h5py.Group) else None
        if (
            not isinstance(value, h5py.Dataset)
            or value.ndim != 3
            or value.shape[-1] != 3
            or value.dtype.kind != "f"
        ):
            raise ValueError(
                f"H5MD {name} must have a floating-point (structures, atoms, 3) dataset."
            )
        return value

    def __len__(self):
        return self._length

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()

    def close(self):
        self._file.close()

    def _unit(self, dataset, dimension):
        name = _text(dataset.attrs.get("unit"))
        if "unit" not in dataset.attrs and self._creator == "GROMACS":
            return _GMX_UNITS[dimension]
        if name in _UNITS[dimension]:
            return _UNITS[dimension][name]
        raise ValueError(
            f"Missing or unsupported H5MD unit for {dataset.name}: {name!r}."
        )

    def _canonical(self, dataset, values, dimension):
        return puw.get_value(
            puw.quantity(values, self._unit(dataset, dimension)),
            to_unit=_GMX_UNITS[dimension],
        )

    def _aligned(self, series, dataset, rows):
        count = dataset.shape[0]
        if count != len(self):
            return False
        step = _axis(series, "step", count, "iu")
        if step.id != self._step.id and not np.array_equal(
            read_rows(step, rows), read_rows(self._step, rows)
        ):
            return False
        if self._time is None or "time" not in series:
            return True
        times = _axis(series, "time", count, "iuf")
        if times.id == self._time.id:
            return True
        return np.array_equal(
            self._canonical(times, read_rows(times, rows), "time"),
            self._canonical(self._time, read_rows(self._time, rows), "time"),
        )

    def _velocities(self, rows):
        velocity = self._group.get("velocity")
        if velocity is None:
            return None, "absent"
        values = self._vectors(velocity, "velocity")
        if values.shape[1] != self.n_atoms:
            raise ValueError(
                "H5MD velocity has a different particle axis from position."
            )
        if not values.shape[0]:
            return None, "empty"
        if not self._aligned(velocity, values, rows):
            return None, "unaligned"
        return values, "aligned"

    def _box(self, rows):
        edges = self._group.get("box/edges")
        if isinstance(edges, h5py.Group):
            dataset = edges.get("value")
            if not isinstance(dataset, h5py.Dataset) or dataset.shape[1:] not in (
                (3,),
                (3, 3),
            ):
                raise ValueError(
                    "H5MD time-dependent box edges require cell lengths or vectors."
                )
            if not self._aligned(edges, dataset, rows):
                raise ValueError(
                    "H5MD box edges do not align with the position samples."
                )
            values = read_rows(dataset, rows)
        elif isinstance(edges, h5py.Dataset):
            dataset = edges
            if edges.shape not in ((3,), (3, 3)):
                raise ValueError(
                    "H5MD fixed box edges require cell lengths or vectors."
                )
            count = len(self) if rows is None else len(rows)
            values = np.broadcast_to(dataset[()], (count, *dataset.shape))
        else:
            return None
        values = self._canonical(dataset, values, "length")
        if values.ndim == 2:
            values = values[:, None, :] * np.eye(3)
        return puw.quantity(values, "nm")

    def has_field(self, name):
        if name == "time":
            return self._time is not None
        if name == "box":
            return "box/edges" in self._group
        if name == "velocities":
            return self._velocities(None)[0] is not None
        return name in {"coordinates", "structure_id"}

    def read_structures(
        self, atom_indices="all", structure_indices="all", *, record=False
    ):
        """Read selected coordinates, cell and aligned velocity data."""
        rows = _positions(structure_indices, len(self), "structure_indices")
        atoms = _positions(atom_indices, self.n_atoms, "atom_indices")
        position = self._position["value"]
        velocity, velocity_coverage = self._velocities(rows)
        time = None
        if self._time is not None:
            time = puw.quantity(
                self._canonical(self._time, read_rows(self._time, rows), "time"), "ps"
            )
        steps = read_rows(self._step, rows)
        if steps.dtype.kind == "u" and np.any(steps > np.iinfo(np.int64).max):
            raise ValueError("H5MD steps exceed the supported signed 64-bit range.")
        result = Structures(
            structure_id=steps.astype(np.int64, copy=False),
            coordinates=puw.quantity(
                self._canonical(
                    position, read_atom_rows(position, rows, atoms), "length"
                ),
                "nm",
            ),
            velocities=None
            if velocity is None
            else puw.quantity(
                self._canonical(
                    velocity, read_atom_rows(velocity, rows, atoms), "velocity"
                ),
                "nm/ps",
            ),
            box=self._box(rows),
            time=time,
        )
        if record and captures_outputs():
            force = self._group.get("force/value")
            record_selection(
                "h5md_trajectory_axes",
                atom_indices="all" if atoms is None else atoms,
                structure_indices="all" if rows is None else rows,
            )
            record_conversion_result(
                "trajectory_read",
                engine="h5py",
                format="h5md",
                version=self._version,
                creator=self._creator,
                source_atoms=self.n_atoms,
                source_structures=len(self),
                output_atoms=result.n_atoms,
                output_structures=result.n_structures,
                coordinate_unit=self._unit(position, "length"),
                time_unit=None
                if self._time is None
                else self._unit(self._time, "time"),
                velocity_coverage=velocity_coverage,
                omitted_force_samples=(
                    int(force.shape[0])
                    if isinstance(force, h5py.Dataset) and force.ndim
                    else 0
                ),
            )
        return result
