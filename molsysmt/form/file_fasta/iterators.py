from molsysmt._private.argdigest import arg_digest
from molsysmt._private.smonitor import NotImplementedIteratorError
from molsysmt.form._inventory_iterator import _INVENTORY_DIGEST, _InventoryRows
from molsysmt.form._sequence_records import RECORD_ELEMENTS


class StructuresIterator:
    def __init__(
        self,
        molecular_system,
        atom_indices="all",
        start=0,
        interval=1,
        stop=None,
        chunk=1,
        structure_indices=None,
        skip_digestion=False,
    ):
        pass

    def __iter__(self):
        return self

    def __next__(self):
        raise NotImplementedIteratorError(form="file:fasta")


class TopologyIterator(_InventoryRows):
    """Iterating selected protein sequence rows from one source snapshot."""

    _elements = RECORD_ELEMENTS

    @arg_digest(form="file:fasta", **_INVENTORY_DIGEST)
    def __init__(
        self,
        molecular_system,
        element="group",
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
            "file:fasta",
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
