from molsysmt._private.argdigest import arg_digest
from molsysmt._private.smonitor import ArgumentError
from molsysmt.form._inventory_iterator import _INVENTORY_DIGEST, _InventoryRows
from molsysmt.form.openmm_Context.iterators import _SnapshotRows as _Structures

_FORM = "pdbfixer.PDBFixer"


class StructuresIterator(_Structures):
    """Iterating selected copies of the PDBFixer pose at cursor creation."""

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
        if interval != 1 and step != 1 and interval != step:
            raise ArgumentError(
                "step",
                caller="StructuresIterator",
                message="Use a stride consistent with interval.",
            )
        if step == 1:
            step = interval
        self._capture(
            molecular_system,
            atom_indices,
            structure_indices,
            start,
            stop,
            step,
            chunk,
            output_type,
            kwargs,
        )


class TopologyIterator(_InventoryRows):
    """Traverse selected source inventory rows without reusing returned blocks."""

    _elements = _InventoryRows._elements | {"component"}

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
