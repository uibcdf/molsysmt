"""Iterating over MDAnalysis inventory and retained connectivity."""

from molsysmt._private.argdigest import arg_digest

from .._inventory_iterator import _INVENTORY_DIGEST, _InventoryRows


class TopologyIterator(_InventoryRows):
    """Snapshot the reference graph without borrowing a trajectory frame."""

    _elements = _InventoryRows._elements | {"bond", "component"}

    @arg_digest(**_INVENTORY_DIGEST)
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
        from molsysmt.basic import get_form

        form = get_form(molecular_system)
        if form in {"MDAnalysis.Topology", "MDAnalysis.Universe"}:
            from ._read_native import read_native

            topology = (
                molecular_system._topology
                if form == "MDAnalysis.Universe"
                else molecular_system
            )
            molecular_system = read_native(topology, skip_digestion=True)
        # An AtomGroup needs its own query adapter to retain local positions.
        self._prepare_inventory(
            form,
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
