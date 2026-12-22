import io
import re
from math import isfinite
from pathlib import PosixPath

import numpy as np

from molsysmt import pyunitwizard as puw
from molsysmt._private.smonitor import FormatError

_CALLER = "molsysmt.native.GROFileHandler"
_TIME = re.compile(
    r"(?<!\w)t=\s*([+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?)(?![\w.])"
)
_STEP = re.compile(r"(?<!\w)step=\s*([+-]?\d+)(?![\w.])")


def _coordinate_width(payload):
    """Infer fixed columns from the first three coordinate decimal points."""
    first = payload.find(".")
    second = payload.find(".", first + 1)
    third = payload.find(".", second + 1)
    if min(first, second, third) < 0 or not first < second < third:
        return 8
    width = second - first
    if width < 5 or third - second != width:
        raise ValueError("Inconsistent coordinate column widths.")
    return width


def _read_vector(payload, width):
    values = tuple(float(payload[i : i + width]) for i in (0, width, 2 * width))
    if not all(map(isfinite, values)):
        raise ValueError("A coordinate or velocity field is not finite.")
    return values


class GROAtomicCoordinateEntry:
    """In-memory representation of a GRO coordinate entry."""

    def __repr__(self):
        """Summarizing stored metadata without reading or rendering payloads."""
        from ._repr import summary

        return summary(
            self, n_atoms=vars(self).get("n_atoms"), n_groups=vars(self).get("n_groups")
        )

    def __init__(self):

        self.header = None
        self.n_atoms = 0
        self.atom_names = None
        self.atom_ids = None
        self.atom_group_index = None
        self.n_groups = 0
        self.group_names = None
        self.group_ids = None
        self.coordinates = None
        self.velocities = None
        self.box = None
        self.time = None
        self.step = None
        self.coordinate_field_width = None


def parse(file):
    """
    Parse a GRO file-like object into a GROAtomicCoordinateEntry.

    Parameters
    ----------
    file : object
        Argument file.
    """

    gro = GROAtomicCoordinateEntry()

    gro.header = file.readline().strip()
    if time_match := _TIME.search(gro.header):
        time = float(time_match[1])
        if isfinite(time):
            gro.time = puw.quantity(np.array([time]), "ps")
    if step_match := _STEP.search(gro.header):
        step = int(step_match[1])
        if -(2**63) <= step < 2**63:
            gro.step = step
    gro.n_atoms = int(file.readline().strip())

    gro.atom_names = np.ndarray(shape=[gro.n_atoms], dtype=object)
    gro.atom_ids = np.ndarray(shape=[gro.n_atoms], dtype=int)
    gro.atom_group_index = np.ndarray(shape=[gro.n_atoms], dtype=int)
    gro.group_names = []
    gro.group_ids = []
    gro.coordinates = np.ndarray(shape=[gro.n_atoms, 3], dtype=float)
    gro.velocities = None
    gro.box = np.zeros([3, 3], dtype=float)

    group_index = -1
    former_group_id = -1
    former_group_name = None
    width = None

    for ii in range(gro.n_atoms):
        line = file.readline().rstrip("\r\n")
        payload = line[20:]
        try:
            group_id = int(line[:5])
            group_name = line[5:10].strip()
            gro.atom_ids[ii] = int(line[15:20])
            gro.atom_names[ii] = line[10:15].strip()
            if width is None:
                width = _coordinate_width(payload)
            gro.coordinates[ii, :] = _read_vector(payload, width)
            velocities = payload[3 * width :]
            if velocities.strip():
                if velocities[3 * width :].strip():
                    raise ValueError("Extra fields after the velocity triple.")
                if gro.velocities is None:
                    gro.velocities = np.full((gro.n_atoms, 3), np.nan)
                gro.velocities[ii, :] = _read_vector(velocities, width)
        except ValueError as error:
            raise FormatError(
                f"Invalid GRO atom record on line {ii + 3}: {error}",
                caller=_CALLER,
            ) from error

        if former_group_id != group_id or former_group_name != group_name:
            gro.group_ids.append(group_id)
            gro.group_names.append(group_name)
            group_index += 1
            former_group_id = group_id
            former_group_name = group_name

        gro.atom_group_index[ii] = group_index

    gro.coordinate_field_width = width
    try:
        box_values = [float(value) for value in file.readline().split()]
        if len(box_values) not in {3, 9} or not all(map(isfinite, box_values)):
            raise ValueError("Expected three or nine finite box values.")
    except ValueError as error:
        raise FormatError(f"Invalid GRO box record: {error}", caller=_CALLER) from error

    gro.box[0, 0], gro.box[1, 1], gro.box[2, 2] = box_values[:3]

    if len(box_values) == 9:
        (
            gro.box[0, 1],
            gro.box[0, 2],
            gro.box[1, 0],
            gro.box[1, 2],
            gro.box[2, 0],
            gro.box[2, 1],
        ) = box_values[3:]

    gro.coordinates = puw.quantity(gro.coordinates, "nm")
    gro.box = puw.quantity(gro.box, "nm")
    if gro.velocities is not None:
        gro.velocities = puw.quantity(gro.velocities, "nm/ps")

    gro.group_ids = np.array(gro.group_ids, dtype=int)
    gro.group_names = np.array(gro.group_names, dtype=object)
    gro.n_groups = gro.group_ids.shape[0]

    return gro


class GROFileHandler:
    """Handle reading and writing GRO coordinate files."""

    def __repr__(self):
        """Summarizing stored metadata without reading or rendering payloads."""
        from ._repr import summary

        file = getattr(self, "file", None)
        return summary(
            self,
            is_open=file is not None and not file.closed,
            has_entry=getattr(self, "entry", None) is not None,
        )

    def __init__(self, file, io_mode="r", closed=False, skip_digestion=False):
        """Open a GRO file path or buffer in the requested mode."""

        self.file = None
        self.entry = None

        if isinstance(file, PosixPath):
            file = str(file)

        if isinstance(file, str):
            if file.endswith(".gro"):
                if io_mode == "w":
                    self.file = None

                elif io_mode == "r":
                    with open(file, "r") as fff:
                        self.file = io.StringIO(fff.read())
                    self.load()

                else:
                    raise NotImplementedError

            else:
                if io_mode == "r":
                    file = io.StringIO(file)

        if isinstance(file, io.StringIO):
            if io_mode == "r":
                self.file = file
                self.load()

        if closed:
            self.file.close()

    def close(self):
        """Close the underlying file."""

        if self.file is not None:
            self.file.close()

    def __del__(self):
        """Ensure the file is closed upon deletion."""
        self.close()

    def load(self):
        """Load and parse the current GRO entry."""

        self.entry = parse(self.file)

    def dump(self):
        """Serialize the current entry back to GRO format."""

        pass
