from molsysmt._private.argdigest import arg_digest
from molsysmt.form._mdtraj_trajectory import _TrajectoryIterator


class StructuresIterator(_TrajectoryIterator):
    """Reading the selected records in bounded blocks without a shared cursor."""

    @arg_digest(form="molsysmt.MDCRDFileHandler")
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
        self._initialize(
            molecular_system,
            atom_indices,
            structure_indices,
            start,
            stop,
            step,
            chunk,
            output_type,
            kwargs or {"coordinates": True},
            format_name="mdcrd",
        )

    def _read_structures(self, atom_indices, structure_indices):
        return self.molecular_system._read(atom_indices, structure_indices)

    def __next__(self):
        data = super().__next__()
        return data.copy() if self._output_type == "dictionary" else data
