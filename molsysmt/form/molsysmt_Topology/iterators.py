from molsysmt._private.argdigest import arg_digest
from molsysmt.form._inventory_iterator import _INVENTORY_DIGEST, _InventoryRows


class TopologyIterator(_InventoryRows):
    """Iterating selected native inventory values in bounded result chunks.

    Explicit indices select positions on the requested stable element axis,
    preserving order and repetitions. The traversal window applies to those
    selected positions. Values are queried once through the validated native
    get boundary; no coordinates or chemical state is constructed. Query arrays
    and the traversal plan are resident, so this is not an out-of-core reader.
    """

    @arg_digest(form="molsysmt.Topology", **_INVENTORY_DIGEST)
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

        self._prepare(
            "molsysmt.Topology",
            molecular_system.get,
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
