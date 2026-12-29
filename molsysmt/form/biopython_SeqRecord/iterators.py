"""Traverse the resident group positions of one Biopython SeqRecord."""

from molsysmt._private.argdigest import arg_digest
from molsysmt.form._inventory_iterator import _INVENTORY_DIGEST, _InventoryRows


class TopologyIterator(_InventoryRows):
    """Iterating original group positions and available one-letter names."""

    @arg_digest(form="biopython.SeqRecord", **_INVENTORY_DIGEST)
    def __init__(
        self,
        molecular_system,
        element="group",
        indices="all",
        start=0,
        step=1,
        stop=None,
        chunk=1,
        output_type="values",
        skip_digestion=False,
        **kwargs,
    ):
        self._prepare_inventory(
            "biopython.SeqRecord",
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
