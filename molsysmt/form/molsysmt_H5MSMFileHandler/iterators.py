from molsysmt import pyunitwizard as puw
from molsysmt._private.argdigest import arg_digest
from molsysmt._private.indices import indices_iterator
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

    def __iter__(self):

        return self

    def __next__(self):

        indices = self._indices_iterator.__next__()

        if indices is not None:
            from . import get_structural_attributes

            for argument in self.arguments:
                if argument in {"coordinates", "occupancy", "alternate_location"}:
                    getter = getattr(
                        get_structural_attributes, f"get_{argument}_from_atom"
                    )
                    value = getter(
                        self.molecular_system,
                        indices=self.atom_indices,
                        structure_indices=indices,
                        skip_digestion=True,
                    )
                elif argument in {"box", "time", "structure_id"}:
                    getter = getattr(
                        get_structural_attributes, f"get_{argument}_from_system"
                    )
                    value = getter(
                        self.molecular_system,
                        structure_indices=indices,
                        skip_digestion=True,
                    )
                else:
                    continue
                if value is not None and argument in ("coordinates", "box", "time"):
                    value = puw.standardize(value)
                self._output_dictionary[argument] = value

            if self._output_type == "values":
                output = list(self._output_dictionary.values())
                if len(output) == 1:
                    output = output[0]
            elif self._output_type == "dictionary":
                output = self._output_dictionary.copy()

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
