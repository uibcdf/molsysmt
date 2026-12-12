"""Check the projection before acquiring a file or decoded text buffer."""

from molsysmt._private.smonitor import NotImplementedMethodError
from molsysmt._private.variables import is_all


def require_whole_reader(atom_indices, structure_indices, *, method):
    if not (is_all(atom_indices) and is_all(structure_indices)):
        raise NotImplementedMethodError(
            method=method,
            message=(
                "The reader opens the complete source. "
                "Convert to molsysmt.Structures for a selection."
            ),
        )


def borrow_reader(item, atom_indices, structure_indices, copy_if_all, *, method):
    """Return a caller-owned reader only under explicit sharing."""
    require_whole_reader(atom_indices, structure_indices, method=method)
    if copy_if_all:
        raise NotImplementedMethodError(
            method=method,
            message=(
                "An open reader cannot be cloned. Open the source again for an "
                "independent reader or use copy_if_all=False to share this one."
            ),
        )
    return item
