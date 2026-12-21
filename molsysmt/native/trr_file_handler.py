"""Internal boundary between TRR files, native Structures and the Rust codec."""

from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

from molsysmt import pyunitwizard as puw
from molsysmt._private.files_and_directories import file_copy_destination
from molsysmt._private.smonitor import ArgumentError
from molsysmt._private.variables import is_all
from molsysmt._recorda import (
    captures_outputs,
    record_conversion_result,
    record_execution,
    record_selection,
)

_CALLER = "molsysmt.native.trr_file_handler"
_UNITS = {"box": "nm", "coordinates": "nm", "velocities": "nm/ps"}


def _indices(indices, size, name):
    if is_all(indices):
        return None
    index = np.atleast_1d(indices)
    if index.ndim != 1 or (index.size and index.dtype.kind not in "iu"):
        raise ArgumentError(name, value=indices, caller=_CALLER)
    if np.any(index >= size) or (index.dtype.kind == "i" and np.any(index < -size)):
        raise ArgumentError(name, value=indices, caller=_CALLER)
    index = index.astype(np.intp)
    index[index < 0] += size
    return index.tolist()


class TrrFileHandler:
    """Owning an indexed TRR reader with independent selections on both axes."""

    def __init__(self, filename):
        from molsysmt._rust import TrrFileReader

        self.filename = Path(filename)
        self._native = TrrFileReader(self.filename)

    def __len__(self):
        return len(self._native)

    @property
    def n_atoms(self):
        return self._native.n_atoms

    def read(self, structure_indices="all", atom_indices="all", *, include_forces=True):
        """Reading TRR fields with explicit per-structure coverage.

        Vector arrays use nm, nm/ps and kJ/(mol*nm) for coordinates and box,
        velocities and forces respectively. Times use ps. Each absent field
        is None if absent throughout, or a NaN row in a partially covered
        array. The masks distinguish missing records from stored NaN values.
        Excluding force values retains their source coverage.
        """
        rows = _indices(structure_indices, len(self), "structure_indices")
        atoms = _indices(atom_indices, self.n_atoms, "atom_indices")
        return self._native.read(
            list(range(len(self))) if rows is None else rows, atoms, include_forces
        )

    def read_structures(
        self, atom_indices="all", structure_indices="all", *, record=False
    ):
        """Projecting fields with dense native representations onto Structures."""
        from molsysmt.native.structures import Structures

        data = self.read(structure_indices, atom_indices, include_forces=False)
        time = data["time"]
        if not len(time):
            sample = (
                self.read([0], atom_indices, include_forces=False)
                if len(self)
                else None
            )
            if sample is not None:
                for name in _UNITS:
                    if sample[name] is not None:
                        data[name] = sample[name][:0]

        fields = {}
        for name, unit in _UNITS.items():
            values = data[name]
            mask = data["coverage"][name]
            if np.any(mask) and not np.all(mask):
                raise ArgumentError(
                    "structure_indices",
                    caller=_CALLER,
                    message=f"TRR {name} are only present in part of the selection. Select structures with consistent field coverage.",
                )
            fields[name] = None if values is None else puw.quantity(values, unit)
        result = Structures(
            structure_id=data["steps"], time=puw.quantity(time, "ps"), **fields
        )
        if len(time):
            result.set_column("trr_lambda", data["lambda"], source={"format": "trr"})
            result.set_column(
                "trr_precision_bytes", data["precision_bytes"], source={"format": "trr"}
            )
        if record and captures_outputs():
            record_conversion_result(
                "trajectory_read",
                engine="molsysmt.rust",
                format="trr",
                output_structures=len(time),
                output_atoms=result.n_atoms,
                source_field_coverage={
                    name: int(mask.sum()) for name, mask in data["coverage"].items()
                },
                omitted_force_structures=int(data["coverage"]["forces"].sum()),
            )
        return result

    def has_field(self, name):
        return self._native.has_field(name)

    def _output_indices(self, structure_indices, atom_indices):
        rows = _indices(structure_indices, len(self), "structure_indices")
        atoms = _indices(atom_indices, self.n_atoms, "atom_indices")
        if rows == [] or not len(self):
            raise ArgumentError(
                "structure_indices",
                caller=_CALLER,
                message="A selected TRR requires at least one structure.",
            )
        if atoms == []:
            raise ArgumentError(
                "atom_indices",
                caller=_CALLER,
                message="A selected TRR requires at least one atom.",
            )
        return rows, atoms

    def selection_info(self, structure_indices, atom_indices):
        """Inspecting field coverage for the specified output axes."""
        rows, atoms = self._output_indices(structure_indices, atom_indices)
        return self._native.selection_info(rows, atoms)

    def write_selection(self, structure_indices, atom_indices, output_filename):
        """Writing selected records or projecting their encoded atom vectors."""
        from shutil import copymode

        rows, atoms = self._output_indices(structure_indices, atom_indices)
        with file_copy_destination(
            self.filename, output_filename, caller=_CALLER
        ) as destination:
            target = Path(destination)
            with TemporaryDirectory(
                prefix=".molsysmt-trr-selection-", dir=target.parent
            ) as directory:
                staged = Path(directory) / target.name
                summary = self._native.write_selection(staged, rows, atoms)
                size = staged.stat().st_size
                copymode(target if output_filename is None else self.filename, staged)
                staged.replace(target)
        if captures_outputs():
            from molsysmt._private.mechanical_identity import json_sha256

            record_selection(
                "trr_output_to_source",
                atom_indices="all" if atoms is None else atoms,
                structure_indices="all" if rows is None else rows,
            )
            record_execution(
                "trr_selection",
                engine="molsysmt.rust",
                source_structures=len(self),
                source_atoms=self.n_atoms,
                output_size_bytes=size,
                output_to_source_atom_indices_sha256=(
                    None if atoms is None else json_sha256([self.n_atoms, atoms])
                ),
                output_to_source_structure_indices_sha256=(
                    None if rows is None else json_sha256([len(self), rows])
                ),
                **summary,
            )
        return str(target)

    def close(self):
        self._native = None

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()


def write_structures(structures, output_filename):
    """Writing a complete native series atomically with its TRR metadata."""
    from molsysmt._rust import write_trr

    count, n_atoms = structures.n_structures, structures.n_atoms
    if (
        not count
        or not n_atoms
        or (structures.coordinates is None and structures.velocities is None)
    ):
        raise ArgumentError(
            "item",
            caller=_CALLER,
            message="TRR requires a nonempty atom-aligned vector series.",
        )
    if output_filename is None:
        raise ArgumentError(
            "output_filename", caller=_CALLER, message="Supply a TRR output file."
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
            message="TRR structure IDs must fit signed 32-bit steps.",
        )
    times = (
        np.arange(count)
        if structures.time is None
        else puw.get_value(structures.time, to_unit="ps")
    )
    precision = np.full(count, 8, dtype=np.uint8)
    lambda_values = np.zeros(count, dtype=np.float64)
    for name, values in (
        ("trr_precision_bytes", precision),
        ("trr_lambda", lambda_values),
    ):
        if name in structures.column_names:
            stored = structures.get_column(name)
            mask = stored["covered"] & stored["current"]
            if name == "trr_precision_bytes" and not np.all(
                np.isin(stored["values"][mask], (4, 8))
            ):
                raise ArgumentError(
                    "item",
                    caller=_CALLER,
                    message="TRR precision must be 4 or 8 bytes.",
                )
            values[mask] = stored["values"][mask]
    vectors = {}
    for name, unit in _UNITS.items():
        value = getattr(structures, name)
        key = "box_vectors" if name == "box" else name
        vectors[key] = (
            None
            if value is None
            else np.asarray(puw.get_value(value, to_unit=unit), dtype=np.float64)
        )
    with TemporaryDirectory(prefix=".molsysmt-trr-", dir=target.parent) as directory:
        staged = Path(directory) / target.name
        write_trr(
            staged,
            n_atoms,
            np.asarray(times, dtype=np.float64),
            steps.astype(np.int64),
            lambda_values,
            precision,
            **vectors,
        )
        staged.replace(target)
    if captures_outputs():
        record_conversion_result(
            "trajectory_write",
            engine="molsysmt.rust",
            format="trr",
            output_structures=count,
            output_atoms=n_atoms,
            double_precision_structures=int(np.count_nonzero(precision == 8)),
            velocity_structures=count if vectors["velocities"] is not None else 0,
            time_defaulted=structures.time is None,
            step_defaulted=structures.structure_id is None,
        )
    return str(target)
