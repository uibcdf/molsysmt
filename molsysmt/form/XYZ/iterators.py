from molsysmt._private.argdigest import arg_digest
from molsysmt._private.query_readers import with_query_readers
from molsysmt._private.smonitor import NotImplementedIteratorError
from molsysmt.form._coordinate_iterator import CoordinateIterator


class StructuresIterator(CoordinateIterator):
    @with_query_readers
    @arg_digest(form="XYZ")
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
            "XYZ",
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


class TopologyIterator:
    def __init__(self, molecular_system):
        pass

    def __iter__(self):
        return self

    def __next__(self):
        raise NotImplementedIteratorError(form="XYZ")
