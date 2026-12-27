from molsysmt._private.argdigest import arg_digest
from molsysmt.form._coordinate_iterator import CoordinateIterator
from molsysmt.form._inventory_iterator import _INVENTORY_DIGEST, _InventoryRows


class StructuresIterator(CoordinateIterator):
    """Reading selected RDKit conformers in bounded, independent blocks."""

    @arg_digest(form="rdkit.Mol")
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
            "rdkit.Mol",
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
    """Iterating selected inventory values from a resident rdkit.Mol.

    Read the selected attributes once through MolSysMT getters. Apply the
    traversal window to the selected positions, including repetitions.
    Later changes to the provider leave returned values unchanged.
    """

    @arg_digest(form="rdkit.Mol", **_INVENTORY_DIGEST)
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

        from molsysmt.basic import get

        self._prepare(
            "rdkit.Mol",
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
