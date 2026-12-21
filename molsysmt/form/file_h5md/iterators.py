from molsysmt._private.argdigest import arg_digest
from molsysmt.form._mdtraj_trajectory import _TrajectoryIterator
from molsysmt.native.h5md_file_handler import H5mdFileHandler


class StructuresIterator(_TrajectoryIterator):
    _owns_reader = True
    _atom_fields = {"coordinates", "velocities"}

    @arg_digest(form="file:h5md")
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
        """Iterating over the H5MD position axis in bounded chunks."""
        reader = H5mdFileHandler(molecular_system)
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
                format_name="h5md",
            )
        except BaseException:
            reader.close()
            raise

    def _read_structures(self, atom_indices, structure_indices):
        return self.molecular_system.read_structures(atom_indices, structure_indices)
