"""Edit stored node labels without changing graph keys or connectivity."""

from molsysmt._private.argdigest import arg_digest
from molsysmt.form._resident_edits import atom_labels

form = "networkx.Graph"
__all__ = ["set_atom_id_to_atom", "set_atom_name_to_atom"]


def _assign(item, indices, value, field):
    nodes = list(item.nodes)
    for index, label in atom_labels(indices, len(nodes), value, field):
        item.nodes[nodes[index]][field] = label


@arg_digest(form=form)
def set_atom_id_to_atom(item, indices="all", value=None, skip_digestion=False):
    """Setting atom ID labels on graph nodes without relabelling their keys.

    Parameters
    ----------
    item : networkx.Graph
        Graph whose atom metadata will change in place.
    indices : int, list, tuple or numpy.ndarray, default='all'
        Distinct positions in node iteration order.
    value : str, int or list, default=None
        One ID or one per selected node, stored as text.
    skip_digestion : bool, default=False
        Skip validation for previously checked arguments.

    .. versionadded:: 1.0.0
    """
    _assign(item, indices, value, "atom_id")


@arg_digest(form=form)
def set_atom_name_to_atom(item, indices="all", value=None, skip_digestion=False):
    """Setting atom names on graph nodes in selection order.

    Parameters
    ----------
    item : networkx.Graph
        Graph whose atom metadata will change in place.
    indices : int, list, tuple or numpy.ndarray, default='all'
        Distinct positions in node iteration order.
    value : str or list of str, default=None
        One name or one per selected node.
    skip_digestion : bool, default=False
        Skip validation for previously checked arguments.

    .. versionadded:: 1.0.0
    """
    _assign(item, indices, value, "atom_name")
