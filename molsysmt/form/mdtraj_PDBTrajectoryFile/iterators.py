from molsysmt._private.argdigest import arg_digest
from molsysmt.form._coordinate_iterator import CoordinateIterator
from molsysmt.form._inventory_iterator import _INVENTORY_DIGEST, _InventoryRows

from .get_topological_attributes import _topology


class StructuresIterator(CoordinateIterator):
    """Traverse the selected structures without consuming the caller's reader."""

    _form = "mdtraj.PDBTrajectoryFile"
    __init__ = arg_digest(form=_form)(CoordinateIterator.__init__)


class TopologyIterator(_InventoryRows):
    """Iterating over selected rows from the shared MDTraj inventory."""

    _elements = {"atom", "group", "chain", "bond"}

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
        self._prepare_inventory(
            "mdtraj.PDBTrajectoryFile",
            _topology(molecular_system),
            element,
            indices,
            start,
            stop,
            step,
            chunk,
            output_type,
            kwargs,
        )
