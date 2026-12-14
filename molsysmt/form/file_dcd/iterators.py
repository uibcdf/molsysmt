from molsysmt._private.argdigest import arg_digest

from ..mdtraj_DCDTrajectoryFile.iterators import (
    StructuresIterator as StructuresIterator_DCDTrajectoryFile,
)
from .to_mdtraj_DCDTrajectoryFile import to_mdtraj_DCDTrajectoryFile


class StructuresIterator(StructuresIterator_DCDTrajectoryFile):
    _owns_reader = True

    @arg_digest(form="file:dcd")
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
        """Iterating over DCD structures and closing the private reader on exit."""
        reader = to_mdtraj_DCDTrajectoryFile(molecular_system)
        try:
            super().__init__(
                reader,
                atom_indices=atom_indices,
                start=start,
                step=step,
                stop=stop,
                chunk=chunk,
                structure_indices=structure_indices,
                output_type=output_type,
                skip_digestion=True,
                **kwargs,
            )
        except BaseException:
            reader.close()
            raise
