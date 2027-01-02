from molsysmt._private.argdigest import arg_digest
from molsysmt.form._coordinate_iterator import CoordinateIterator


class StructuresIterator(CoordinateIterator):
    """Traverse the selected structures without consuming the caller's reader."""

    _form = "mdtraj.PDBTrajectoryFile"
    __init__ = arg_digest(form=_form)(CoordinateIterator.__init__)
