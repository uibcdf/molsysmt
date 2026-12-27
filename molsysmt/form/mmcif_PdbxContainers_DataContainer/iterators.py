from functools import partial

from molsysmt._private.argdigest import arg_digest
from molsysmt.form._inventory_iterator import _INVENTORY_DIGEST, _InventoryRows
from molsysmt.form.molsysmt_Structures.iterators import (
    StructuresIterator as _NativeStructuresIterator,
)

_FORM = "mmcif.PdbxContainers.DataContainer"


class StructuresIterator(_NativeStructuresIterator):
    """Traverse a single resident snapshot of the aligned mmCIF models."""

    @arg_digest(form=_FORM)
    def __init__(
        self,
        molecular_system,
        atom_indices="all",
        start=0,
        stop=None,
        step=1,
        chunk=1,
        structure_indices=None,
        output_type="values",
        skip_digestion=False,
        **kwargs,
    ):

        from .to_molsysmt_Structures import to_molsysmt_Structures

        series = to_molsysmt_Structures(molecular_system, skip_digestion=True)
        super().__init__(
            series,
            atom_indices=atom_indices,
            start=start,
            stop=stop,
            step=step,
            chunk=chunk,
            structure_indices=structure_indices,
            output_type=output_type,
            skip_digestion=True,
            **(kwargs or {"coordinates": True}),
        )


class TopologyIterator(_InventoryRows):
    """Traverse selected mmCIF inventory rows without reusing returned blocks."""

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

        from molsysmt.basic import get

        self._prepare(
            _FORM,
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
