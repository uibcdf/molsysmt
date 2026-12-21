from molsysmt._private.argdigest import arg_digest
from molsysmt.form._mdtraj_trajectory import _TrajectoryIterator
from molsysmt.native.xtc_file_handler import XtcFileHandler


class StructuresIterator(_TrajectoryIterator):
    _owns_reader = True

    @arg_digest(form="file:xtc")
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
        """Iterating over XTC structures and closing the private reader on exit."""
        reader = XtcFileHandler(molecular_system)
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
                format_name="xtc",
            )
        except BaseException:
            reader.close()
            raise
