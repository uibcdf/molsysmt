"""Stream aligned rows into a new modular trajectory with a fixed inventory."""

import h5py
import pandas as pd

from molsysmt.form._h5msm05_structures import (
    append_independent_structures,
    empty_structures,
)

from .modular import _native_links, _sizes, write_modular_file
from .versions import DEFAULT_WRITE_VERSION


class TrajectoryWriter:
    """Own one new H5MSM file with optional fixed, single-state chemistry."""

    def __init__(
        self,
        path,
        *,
        n_atoms,
        fields,
        topology=None,
        chemical_states=None,
        compression="gzip",
    ):
        if chemical_states is not None and chemical_states.n_chemical_states != 1:
            raise ValueError("A fixed trajectory requires exactly one chemical state.")
        if any(
            layer is not None and layer.n_atoms != n_atoms
            for layer in (topology, chemical_states)
        ):
            raise ValueError("The fixed inventory must match the trajectory atom axis.")
        empty = empty_structures(fields, n_atoms)
        payload = dict(
            topology=topology, chemical_states=chemical_states, structures=empty
        )
        indices = None if chemical_states is None else pd.array([], dtype="Int64")
        links = _native_links(payload, _sizes(payload), indices)
        write_modular_file(
            path,
            **payload,
            associations=links or None,
            format_version=DEFAULT_WRITE_VERSION,
            structure_compression=compression,
        )
        self._file = h5py.File(path, "r+")
        self._state_indices = None
        for index, link in enumerate(links):
            if link["axis"] == "structure_state":
                # Starting at zero rows and one state forces an explicit resizable map.
                self._state_indices = self._file[f"associations/{index}/indices"]
        self.n_structures = 0

    def append(self, structures):
        """Append a validated block without reading earlier state assignments."""
        count = self.n_structures
        stop = count + structures.n_structures
        group = self._file["structures"]
        before = dict(group.attrs)
        try:
            append_independent_structures(self._file, structures)
            if self._state_indices is not None:
                self._state_indices.resize(stop, axis=0)
                self._state_indices[count:stop] = 0
            self._file.flush()
        except Exception:
            # Restore the previous complete prefix on recoverable write errors.
            for dataset in group.values():
                if len(dataset) > count:
                    dataset.resize(count, axis=0)
            if self._state_indices is not None and len(self._state_indices) > count:
                self._state_indices.resize(count, axis=0)
            for name in set(group.attrs) - set(before):
                del group.attrs[name]
            group.attrs.update(before)
            raise
        self.n_structures = stop

    def close(self):
        self._file.close()
