from molsysmt._private.argdigest import arg_digest
from molsysmt.form._coordinate_iterator import CoordinateIterator
from molsysmt.form._inventory_iterator import _INVENTORY_DIGEST, _InventoryRows
from molsysmt.form.iterators import BaseStructuresIterator

_FORM = "openmm.PDBFile"


class StructuresIterator(CoordinateIterator, BaseStructuresIterator):
    """Iterating selected models in blocks on the reader's atom axis."""

    @arg_digest(form=_FORM)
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
        *,
        step=1,
        output_type="values",
        **kwargs,
    ):
        self._prepare(
            _FORM,
            molecular_system,
            atom_indices,
            start,
            stop,
            interval,
            step,
            chunk,
            structure_indices,
            output_type,
            kwargs,
        )


class TopologyIterator(_InventoryRows):
    """Traverse selected source inventory rows without reusing returned blocks."""

    @arg_digest(form=_FORM, **_INVENTORY_DIGEST)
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
            _FORM,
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
