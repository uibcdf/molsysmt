from molsysmt._private.argdigest import arg_digest
from molsysmt.form._coordinate_iterator import CoordinateIterator

from .get_structural_attributes import _structural_block


class StructuresIterator(CoordinateIterator):
    """Traverse the selected structures without consuming the caller's reader."""

    _form = "mdtraj.GroTrajectoryFile"
    __init__ = arg_digest(form=_form)(CoordinateIterator.__init__)

    def _read_block(self, rows):
        return _structural_block(self._source, self._atoms, rows, self._getters)
