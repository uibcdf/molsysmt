from molsysmt._private.argdigest import arg_digest
from molsysmt.form._mdtraj_trajectory import _TrajectoryIterator


class StructuresIterator(_TrajectoryIterator):
    @arg_digest(form="mdtraj.DCDTrajectoryFile")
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
        """Iterating over DCD structures with one borrowed reader per query.

        Selections preserve order and repeats within and between chunks.
        Each chunk restores the caller's cursor, including on read failure.
        """
        self._initialize(
            molecular_system,
            atom_indices,
            structure_indices,
            start,
            stop,
            step,
            chunk,
            output_type,
            kwargs,
            format_name="dcd",
        )
