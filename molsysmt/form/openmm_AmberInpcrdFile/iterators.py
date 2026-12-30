from molsysmt._private.argdigest import arg_digest
from molsysmt._private.query_readers import with_query_readers
from molsysmt.form._coordinate_iterator import CoordinateIterator


class StructuresIterator(CoordinateIterator):
    """Reading selected occurrences of a single AMBER restart record."""

    @with_query_readers
    @arg_digest(form="openmm.AmberInpcrdFile")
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
            "openmm.AmberInpcrdFile",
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
