from molsysmt._private.argdigest import arg_digest
from molsysmt._private.smonitor import NotImplementedIteratorError
from molsysmt.form._inventory_iterator import _INVENTORY_DIGEST, _InventoryRows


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
        raise NotImplementedIteratorError(form="mdtraj.Topology")


class TopologyIterator(_InventoryRows):
    """Read selected inventory and retained graph rows once."""

    _elements = _InventoryRows._elements | {"bond", "component"}

    @arg_digest(**_INVENTORY_DIGEST)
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
        from molsysmt.basic import get_form

        self._prepare_inventory(
            get_form(molecular_system),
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
