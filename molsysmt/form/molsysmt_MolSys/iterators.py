from molsysmt._private.argdigest import arg_digest

from .._inventory_iterator import _INVENTORY_DIGEST, _InventoryRows
from ..molsysmt_Structures.iterators import (
    StructuresIterator as StructuresIterator_molsysmt_Structures,
)


class StructuresIterator(StructuresIterator_molsysmt_Structures):
    @arg_digest(form="molsysmt.MolSys")
    def __init__(
        self,
        molecular_system,
        atom_indices="all",
        start=0,
        step=1,
        stop=None,
        chunk=1,
        structure_indices=None,
        output_type="values",
        skip_digestion=False,
        **kwargs,
    ):

        # Iteration reads the existing domain; conversion would copy the trajectory.
        molecular_system = molecular_system.structures
        if molecular_system is None:
            raise ValueError("This MolSys has no structures domain to iterate.")

        super().__init__(
            molecular_system,
            atom_indices=atom_indices,
            start=start,
            step=step,
            stop=stop,
            chunk=chunk,
            structure_indices=structure_indices,
            output_type=output_type,
            skip_digestion=True,
            **kwargs,
        )


class TopologyIterator(_InventoryRows):
    """Snapshot inventory rows with access to the reference chemical state."""

    _elements = _InventoryRows._elements | {"bond", "component"}

    @arg_digest(form="molsysmt.MolSys", **_INVENTORY_DIGEST)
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

        self._prepare_inventory(
            "molsysmt.MolSys",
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
