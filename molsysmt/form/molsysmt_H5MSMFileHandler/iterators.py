import numpy as np

from molsysmt import pyunitwizard as puw
from molsysmt._private.argdigest import arg_digest
from molsysmt._private.h5msm_units import legacy_dataset_unit
from molsysmt._private.indices import indices_iterator
from molsysmt._private.variables import is_all
from molsysmt.form._inventory_iterator import _INVENTORY_DIGEST, _InventoryRows


class StructuresIterator:
    @arg_digest(form="molsysmt.H5MSMFileHandler")
    def __init__(
        self,
        molecular_system,
        atom_indices="all",
        start=0,
        stop=None,
        step=1,
        chunk=1,
        structure_indices=None,
        output_type="values",
        skip_digestion=False,
        **kwargs,
    ):

        self.molecular_system = molecular_system
        self.atom_indices = atom_indices
        self.structure_indices = structure_indices
        self.start = start
        self.step = step
        self.stop = stop
        self.chunk = chunk

        self.arguments = []
        self._output_dictionary = {}
        self._output_type = output_type

        for key, val in kwargs.items():
            if val:
                self.arguments.append(key)
                self._output_dictionary[key] = None

        if self.stop is None:
            if structure_indices is None:
                self.stop = molecular_system.file["structures"].attrs[
                    "n_structures_written"
                ]
            else:
                self.stop = len(structure_indices)

        self._indices_iterator = indices_iterator(
            indices=structure_indices,
            start=self.start,
            stop=self.stop,
            step=self.step,
            chunk=self.chunk,
        )

        self._units = {
            field: legacy_dataset_unit(molecular_system.file["structures"][field])
            for field in self.arguments
            if field in {"coordinates", "box", "time"}
            and molecular_system.file["structures"][field].size
        }

    def __iter__(self):

        return self

    def __next__(self):

        indices = self._indices_iterator.__next__()

        if indices is not None:
            f = self.molecular_system.file["structures"]

            for argument in self.arguments:
                if argument == "coordinates":
                    if is_all(self.atom_indices):
                        coords = f["coordinates"][indices, :, :].astype("float64")
                    else:
                        # h5py only supports 1D fancy indexing per axis.
                        # Load frames first (1D → valid), then slice atoms in numpy.
                        coords = f["coordinates"][
                            np.atleast_1d(np.array(indices)), :, :
                        ].astype("float64")
                        coords = coords[:, self.atom_indices, :]
                    self._output_dictionary["coordinates"] = puw.quantity(
                        coords, self._units["coordinates"]
                    )

                elif argument == "box":
                    if not f["box"].size:
                        self._output_dictionary["box"] = None
                        continue
                    if f.attrs["constant_box"]:
                        box = f["box"][0, :, :].astype("float64")
                        n = len(np.atleast_1d(indices))
                        box = np.repeat(box[np.newaxis, :, :], n, axis=0)
                    else:
                        box = f["box"][indices, :, :].astype("float64")
                    self._output_dictionary["box"] = puw.quantity(
                        box, self._units["box"]
                    )

                elif argument == "alternate_location":
                    from .get_structural_attributes import (
                        get_alternate_location_from_atom,
                    )

                    self._output_dictionary[argument] = (
                        get_alternate_location_from_atom(
                            self.molecular_system,
                            indices=self.atom_indices,
                            structure_indices=indices,
                            skip_digestion=True,
                        )
                    )

                elif argument == "time":
                    if f["time"].shape[0] == 0:
                        self._output_dictionary["time"] = None
                    elif f.attrs["constant_time_step"]:
                        init_time = f["time"][0]
                        time_step = f.attrs["time_step"]
                        self._output_dictionary["time"] = puw.quantity(
                            init_time
                            + time_step
                            * np.atleast_1d(np.array(indices, dtype="float64")),
                            self._units["time"],
                        )
                    else:
                        self._output_dictionary["time"] = puw.quantity(
                            f["time"][indices].astype("float64"),
                            self._units["time"],
                        )

                elif argument == "structure_id":
                    if f["id"].shape[0] == 0:
                        # The dataset exists but stores nothing, as with 'time' above:
                        # reading it would index an empty dimension.
                        self._output_dictionary["structure_id"] = None
                    elif f.attrs["constant_id_step"]:
                        init_id = f["id"][0]
                        id_step = f.attrs["id_step"]
                        self._output_dictionary["structure_id"] = (
                            init_id + id_step * np.atleast_1d(np.array(indices))
                        )
                    else:
                        self._output_dictionary["structure_id"] = f["id"][indices]

            for field in self._units:
                value = self._output_dictionary[field]
                if value is not None:
                    self._output_dictionary[field] = puw.standardize(value)

            if self._output_type == "values":
                output = list(self._output_dictionary.values())
                if len(output) == 1:
                    output = output[0]
            elif self._output_type == "dictionary":
                output = self._output_dictionary

            return output

        else:
            raise StopIteration

    def __enter__(self):
        return self

    def __exit__(self, *args):
        # The molecular system is owned by the caller — do not close it here.
        pass


class TopologyIterator(_InventoryRows):
    """Iterating selected inventory rows without closing a borrowed handler."""

    @arg_digest(form="molsysmt.H5MSMFileHandler", **_INVENTORY_DIGEST)
    def __init__(
        self,
        molecular_system,
        element="atom",
        indices="all",
        start=0,
        stop=None,
        step=1,
        chunk=1,
        output_type="values",
        skip_digestion=False,
        **kwargs,
    ):
        self._prepare_inventory(
            "molsysmt.H5MSMFileHandler",
            molecular_system,
            element,
            indices,
            start,
            stop,
            step,
            chunk,
            output_type,
            kwargs,
        )
