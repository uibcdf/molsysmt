from molsysmt._private.argdigest import arg_digest
from molsysmt.form._inventory_iterator import _INVENTORY_DIGEST, _InventoryRows


class TopologyIterator(_InventoryRows):
    """Iterating selected GROMACS inventory fields in inventory order."""

    @arg_digest(form="file:top", **_INVENTORY_DIGEST)
    def __init__(
        self,
        molecular_system,
        element="atom",
        indices="all",
        start=0,
        step=1,
        stop=None,
        chunk=1,
        output_type="values",
        skip_digestion=False,
        **kwargs,
    ):

        from functools import partial

        from molsysmt.basic import get

        self._prepare(
            "file:top",
            partial(get, molecular_system),
            molecular_system,
            element,
            indices,
            start,
            stop,
            step,
            chunk,
            output_type,
            kwargs or {f"{element}_index": True},
        )
