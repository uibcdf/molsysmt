from molsysmt._private.argdigest import arg_digest
from molsysmt.form._coordinate_iterator import CoordinateIterator
from molsysmt.form._inventory_iterator import _INVENTORY_DIGEST, _InventoryRows


class StructuresIterator(CoordinateIterator):
    """Reading ordered selections of the single coordinate structure."""

    @arg_digest(form="openmm.CharmmCrdFile")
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

        self._prepare(
            "openmm.CharmmCrdFile",
            molecular_system,
            atom_indices,
            start,
            stop,
            1,
            step,
            chunk,
            structure_indices,
            output_type,
            kwargs,
        )


class TopologyIterator(_InventoryRows):
    """Iterating selected CHARMM atom and group fields in inventory order."""

    @arg_digest(form="openmm.CharmmCrdFile", **_INVENTORY_DIGEST)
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

        from functools import partial

        from molsysmt.basic import get

        self._prepare(
            "openmm.CharmmCrdFile",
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
