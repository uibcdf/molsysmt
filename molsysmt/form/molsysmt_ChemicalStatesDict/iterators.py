"""Traverse the stored chemical inventory without constructing a topology."""

from molsysmt._private.argdigest import arg_digest
from molsysmt.form._inventory_iterator import _INVENTORY_DIGEST, _InventoryRows


class TopologyIterator(_InventoryRows):
    """Snapshotting selected atom, bond or component rows of the reference state."""

    _elements = frozenset({"atom", "bond", "component"})

    @arg_digest(form="molsysmt.ChemicalStatesDict", **_INVENTORY_DIGEST)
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
            "molsysmt.ChemicalStatesDict",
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
