from molsysmt._private.argdigest import arg_digest
from molsysmt.form._inventory_iterator import _INVENTORY_DIGEST, _InventoryRows


class TopologyIterator(_InventoryRows):
    """Iterating selected inventory values from a resident OpenMM topology.

    Read the selected attributes once through MolSysMT getters. Apply the
    traversal window to the selected positions, including repetitions.
    Later changes to the provider leave returned values unchanged.
    """

    _elements = _InventoryRows._elements | {"component"}

    @arg_digest(form="openmm.Topology", **_INVENTORY_DIGEST)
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

        from functools import partial

        from molsysmt._private.smonitor import NotImplementedIteratorError
        from molsysmt.basic import get

        if any(enabled and name.startswith("box") for name, enabled in kwargs.items()):
            # A static cell is independent of all topology membership axes.
            raise NotImplementedIteratorError(form="openmm.Topology")

        self._prepare(
            "openmm.Topology",
            partial(get, molecular_system),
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
