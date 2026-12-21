from molsysmt._private.argdigest import arg_digest
from molsysmt.form._mdtraj_trajectory import _TrajectoryIterator
from molsysmt.native.trr_file_handler import TrrFileHandler


class StructuresIterator(_TrajectoryIterator):
    _owns_reader = True
    _atom_fields = {"coordinates", "velocities"}

    @arg_digest(form="file:trr")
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
        """Iterating over selected TRR data with a private indexed reader."""
        reader = TrrFileHandler(molecular_system)
        try:
            self._initialize(
                reader,
                atom_indices,
                structure_indices,
                start,
                stop,
                step,
                chunk,
                output_type,
                kwargs,
                format_name="trr",
            )
        except BaseException:
            reader.close()
            raise

    def _read_structures(self, atom_indices, structure_indices):
        return self.molecular_system.read_structures(atom_indices, structure_indices)
