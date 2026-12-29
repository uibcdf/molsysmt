from molsysmt._private.argdigest import arg_digest
from molsysmt.form._inventory_iterator import _INVENTORY_DIGEST, _InventoryRows
from molsysmt.form._sequence_records import RECORD_ELEMENTS


class TopologyIterator(_InventoryRows):
    """Iterating selected rows from one UniProt sequence record."""

    _elements = RECORD_ELEMENTS

    @arg_digest(form="string:uniprot_id", **_INVENTORY_DIGEST)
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
            "string:uniprot_id",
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
