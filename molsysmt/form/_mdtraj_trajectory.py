"""Gather resident XTC and DCD projections in source order, then restore query order."""

from contextlib import contextmanager, nullcontext

import numpy as np

from molsysmt import pyunitwizard as puw
from molsysmt._private.backend_output import silence_backend_stdout
from molsysmt._private.variables import is_all

from ._mdtraj_file import structure_runs


@contextmanager
def borrowed_reader(reader, *, format_name):
    """Restore even the EOF position that XTC cannot seek to directly."""
    position = reader.tell()
    with silence_backend_stdout() if format_name == "dcd" else nullcontext():
        try:
            yield
        finally:
            if format_name == "xtc" and position and position == len(reader):
                if reader.tell() != position:
                    reader.seek(position - 1)
                    reader.read(n_frames=1, atom_indices=slice(0, 0))
            else:
                reader.seek(position)


def _read_block(reader, start, count, atoms):
    reader.seek(start)
    fields = reader.read(n_frames=count, atom_indices=atoms)
    if len(fields[0]) != count:
        raise OSError(
            f"Short trajectory read at structure {start}, expected {count} structures."
        )
    return fields


def _missing_box_count(boxes, count):
    if boxes is None:
        return count
    if count == 0:
        return 0
    rows = boxes.reshape(count, -1)
    return int(np.count_nonzero(np.all(np.abs(rows) < 1e-10, axis=1)))


def selected_box_coverage(reader, structure_indices, *, format_name):
    """Count distinct selected cells without allocating an output coordinate series."""
    cell_column = 3 if format_name == "xtc" else 1
    if structure_indices is None:
        structure_indices = "all"
    runs, _, _ = structure_runs(reader, structure_indices, selected_box_coverage)
    total = missing = 0
    with borrowed_reader(reader, format_name=format_name):
        for start, count in runs:
            for offset in range(0, count, 1024):
                n_rows = min(1024, count - offset)
                cells = _read_block(reader, start + offset, n_rows, slice(0, 0))[
                    cell_column
                ]
                missing += _missing_box_count(cells, n_rows)
                total += n_rows
    return total - missing, missing


def read_trajectory(
    reader, atom_indices, structure_indices, *, format_name, borrowed=True, record=False
):
    """Materialize a selected native payload, including zero-width atom axes."""
    from molsysmt.native import Structures

    atoms = None if is_all(atom_indices) else atom_indices
    if atoms is not None and not len(atoms):
        # MDTraj calls min/max on explicit lists. A zero-width slice returns
        # the system fields without allocating an output series of positions.
        atoms = slice(0, 0)
    if structure_indices is None:
        structure_indices = "all"
    runs, unique, order = structure_runs(reader, structure_indices, read_trajectory)
    cell_column = 3 if format_name == "xtc" else 1
    cursor = (
        borrowed_reader(reader, format_name=format_name)
        if borrowed
        else (silence_backend_stdout() if format_name == "dcd" else nullcontext())
    )
    with cursor:
        blocks = [_read_block(reader, start, count, atoms) for start, count in runs]
        if not runs:
            # Neither reader exposes the atom count or cell availability in
            # its public header. Probe a single row to type the empty result.
            if not len(reader):
                return Structures()
            sample = _read_block(reader, 0, 1, atoms)
            if sample[cell_column] is not None and np.all(
                np.abs(sample[cell_column]) < 1e-10
            ):
                sample = tuple(
                    None if index == cell_column else value
                    for index, value in enumerate(sample)
                )
            blocks = [
                tuple(None if value is None else value[:0].copy() for value in sample)
            ]

    def gather(column):
        parts = [block[column] for block in blocks]
        if any(part is None for part in parts):
            return None
        data = parts[0] if len(parts) == 1 else np.concatenate(parts)
        return data if order is None else data[order]

    # MDTraj reports None for a whole run with no cell, but keeps zero
    # rows in a mixed run. Native boxes must cover the entire selected axis.
    missing_cells = sum(
        _missing_box_count(block[cell_column], len(block[0])) for block in blocks
    )
    xyz = gather(0)
    native_xtc = format_name == "xtc" and len(blocks[0]) == 5
    from molsysmt._recorda import captures_outputs, record_conversion_result

    if record and captures_outputs():
        if native_xtc:
            from molsysmt import __version__ as engine_version

            engine = "molsysmt.rust"
        else:
            import mdtraj

            engine, engine_version = "mdtraj", mdtraj.__version__

        record_conversion_result(
            "trajectory_read",
            engine=engine,
            engine_version=engine_version,
            format=format_name,
            source_intervals=len(runs),
            distinct_structures=sum(count for _, count in runs),
            distinct_structures_without_box=missing_cells,
            output_structures=len(xyz),
            output_atoms=xyz.shape[1],
            reordered_or_repeated=order is not None,
            empty_axis_probe=not runs,
        )
    if format_name == "xtc":
        time, labels = gather(1), gather(2)
        box = None if missing_cells else gather(3)
        result = Structures(
            coordinates=puw.quantity(xyz, "nm"),
            time=None if time is None else puw.quantity(time, "ps"),
            structure_id=labels,
            box=None if box is None else puw.quantity(box, "nm"),
        )
        if native_xtc:
            from molsysmt.native.xtc_file_handler import (
                PRECISION_COLUMN,
                PRECISION_UNIT,
            )

            precision = gather(4)
            covered = np.flatnonzero(np.isfinite(precision))
            if len(covered):
                result.set_column(
                    PRECISION_COLUMN,
                    puw.quantity(precision[covered], PRECISION_UNIT),
                    structure_indices=covered,
                    source={"format": "xtc", "meaning": "inverse quantization spacing"},
                )
        return result

    from molsysmt.pbc import get_box_from_lengths_and_angles

    lengths, angles = (None, None) if missing_cells else (gather(1), gather(2))
    box = None
    if lengths is not None and angles is not None:
        box = get_box_from_lengths_and_angles(
            puw.quantity(lengths.astype(np.float64), "angstrom"),
            puw.quantity(angles.astype(np.float64), "degree"),
        )
    labels = np.arange(len(xyz)) if unique is None else unique
    return Structures(
        coordinates=puw.quantity(xyz.astype(np.float64), "angstrom", standardized=True),
        structure_id=labels if order is None else labels[order],
        box=box,
    )


def numeric_axes(item, selection, structure_indices, names, n_atoms, n_rows):
    """Validate positional queries against the source, before projecting any rows."""
    from molsysmt.basic._index_validation import (
        validate_element_indices,
        validate_structure_indices,
    )

    atoms = validate_element_indices(
        item,
        selection,
        "atom",
        "selection",
        "molsysmt.get",
        count_getter=lambda _: n_atoms,
    )
    rows = validate_structure_indices(
        item, structure_indices, "molsysmt.get", count_getter=lambda _: n_rows
    )
    output = {}
    if "atom_index" in names:
        output["atom_index"] = list(range(n_atoms)) if is_all(atoms) else atoms
    if "n_atoms" in names:
        output["n_atoms"] = n_atoms if is_all(atoms) else len(atoms)
    if "structure_index" in names:
        output["structure_index"] = list(range(n_rows)) if is_all(rows) else rows
    if "n_structures" in names:
        output["n_structures"] = n_rows if is_all(rows) else len(rows)
    return atoms, rows, output


def project_indexed_trajectory(
    reader_type, item, element, selection, structure_indices, requested
):
    """Gather one numeric query on the original particle and structure axes."""
    from molsysmt.basic import get

    axes = {"atom_index", "n_atoms", "structure_index", "n_structures"}
    fields = set(requested) - axes
    if not fields <= {"coordinates", "velocities", "time", "box", "structure_id"}:
        return None
    if selection is None or (isinstance(selection, str) and not is_all(selection)):
        return None
    with reader_type(item) as reader:
        atoms, rows, result = numeric_axes(
            item, selection, structure_indices, requested, reader.n_atoms, len(reader)
        )
        if fields:
            particles = atoms if fields & {"coordinates", "velocities"} else []
            selected = reader.read_structures(particles, rows, record=True)
            result.update(
                get(selected, output_type="dictionary", **dict.fromkeys(fields, True))
            )
    return result


def projected_system_attributes(adapter, item, requested, structure_indices):
    """Resolve one XTC or DCD query without projecting unsupported properties."""
    from molsysmt.basic import get
    from molsysmt.form import load_converter

    if (
        len(requested) == 1
        and hasattr(adapter, f"get_{requested[0]}_from_system")
        and adapter.attributes[requested[0]]
    ):
        return None  # Keep the ordinary direct getter.

    # Preserve the provider's domain. In particular, positional labels on
    # native DCD output do not imply stored IDs or times in the original.
    fields = {key for key in requested if adapter.attributes[key]}
    values = dict.fromkeys(requested)
    if "structure_index" in fields:
        fields.remove("structure_index")
        if is_all(structure_indices):
            count = adapter.get_n_structures_from_system(item, skip_digestion=True)
            values["structure_index"] = list(range(count))
        elif structure_indices is not None:
            values["structure_index"] = list(structure_indices)
    if "n_atoms" in fields and "coordinates" not in fields:
        fields.remove("n_atoms")
        values["n_atoms"] = adapter.get_n_atoms_from_system(item, skip_digestion=True)
    if fields == {"n_structures"}:
        values["n_structures"] = adapter.get_n_structures_from_system(
            item, structure_indices=structure_indices, skip_digestion=True
        )
    elif fields:
        project = load_converter(adapter, adapter._convert_to["molsysmt.Structures"])
        selected = project(
            item,
            atom_indices="all" if "coordinates" in fields else [],
            structure_indices=structure_indices,
            skip_digestion=True,
        )
        values.update(
            get(selected, output_type="dictionary", **dict.fromkeys(fields, True))
        )
    return values


class _TrajectoryIterator:
    """Shared XTC and DCD traversal over a projected structure sequence."""

    _owns_reader = False
    _atom_fields = {"coordinates"}

    def _initialize(
        self,
        reader,
        atom_indices,
        structure_indices,
        start,
        stop,
        step,
        chunk,
        output_type,
        fields,
        *,
        format_name,
    ):
        self.molecular_system = reader
        self.atom_indices = atom_indices
        self.structure_indices = structure_indices
        self.start, self.stop, self.step, self.chunk = start, stop, step, chunk
        self.structure_index = None
        self._format_name = format_name
        self._output_type = output_type
        self.arguments = [key for key, requested in fields.items() if requested]
        self._output_dictionary = dict.fromkeys(self.arguments)
        positions = structure_indices
        if positions is None or is_all(positions):
            positions = range(len(reader))
        self._positions = positions[slice(start, stop, step)]
        self._offset = 0
        self._closed = False

    def __iter__(self):
        return self

    def __next__(self):
        if self._closed or self._offset >= len(self._positions):
            self._close()
            raise StopIteration
        try:
            stop = self._offset + max(1, self.chunk)
            positions = self._positions[self._offset : stop]
            atoms = (
                self.atom_indices
                if self._atom_fields.intersection(self.arguments)
                else []
            )
            data = self._read_structures(atoms, positions)
            self.structure_index = np.asarray(positions)
            for key in self.arguments:
                if key == "structure_index":
                    value = self.structure_index
                elif key in {"box", "coordinates", "time"}:
                    value = getattr(data, key)
                    if value is not None:
                        value = puw.standardize(value)
                elif key == "structure_id":
                    value = data.structure_id
                else:
                    from molsysmt.basic import get

                    value = get(data, **{key: True})
                self._output_dictionary[key] = value
            self._offset = stop
        except BaseException:
            self._close()
            raise

        if self._offset >= len(self._positions):
            self._close()
        if self._output_type == "dictionary":
            return self._output_dictionary
        values = list(self._output_dictionary.values())
        return values[0] if len(values) == 1 else values

    def _read_structures(self, atom_indices, structure_indices):
        return read_trajectory(
            self.molecular_system,
            atom_indices,
            structure_indices,
            format_name=self._format_name,
            borrowed=not self._owns_reader,
        )

    def _close(self):
        if not self._closed and self._owns_reader:
            self.molecular_system.close()
        self._closed = True

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self._close()
