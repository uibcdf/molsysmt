from molsysmt._private.argdigest import arg_digest
from molsysmt._private.query_readers import with_query_readers
from molsysmt.form._coordinate_iterator import CoordinateIterator

from ..parmed_Structure.iterators import TopologyIterator as TopologyIterator


class StructuresIterator(CoordinateIterator):
    """Reading attached ParmEd structures in bounded, independent blocks."""

    @with_query_readers
    @arg_digest(form="parmed.GromacsTopologyFile")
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
            "parmed.GromacsTopologyFile",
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
