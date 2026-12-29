import types

from molsysmt._private.argdigest import arg_digest
from molsysmt._private.variables import is_all

form = "networkx.Graph"


@arg_digest(form=form)
def get_atom_index_from_atom(item, indices="all", skip_digestion=False):
    """
    Getting atom index from atom in form networkx.Graph.


    Parameters
    ----------
    item : molecular system
        Argument item.
    indices : object, default='all'
        Argument indices.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    object
        Resulting object in object form.


    .. versionadded:: 1.0.0
    """
    if indices is None:
        return None
    if is_all(indices):
        return list(range(item.number_of_nodes()))
    return list(indices)


@arg_digest(form=form)
def get_bond_index_from_atom(item, indices="all", skip_digestion=False):
    """
    Getting bond index from atom in form networkx.Graph.


    Parameters
    ----------
    item : molecular system
        Argument item.
    indices : object, default='all'
        Argument indices.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    object
        Resulting object in object form.


    .. versionadded:: 1.0.0
    """
    if indices is None:
        return None
    nodes = list(item.nodes)
    incident = {node: [] for node in nodes}
    for index, (a, b) in enumerate(item.edges()):
        incident[a].append(index)
        if a != b:
            incident[b].append(index)
    selected = nodes if is_all(indices) else (nodes[i] for i in indices)
    return [incident[node].copy() for node in selected]


@arg_digest(form=form)
def get_bonded_atoms_from_atom(item, indices="all", skip_digestion=False):
    """
    Getting bonded atoms from atom in form networkx.Graph.


    Parameters
    ----------
    item : molecular system
        Argument item.
    indices : object, default='all'
        Argument indices.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    object
        Resulting object in object form.


    .. versionadded:: 1.0.0
    """
    if indices is None:
        return None
    nodes = list(item.nodes)
    positions = {node: i for i, node in enumerate(nodes)}
    selected = nodes if is_all(indices) else (nodes[i] for i in indices)
    return [[positions[other] for other in item.neighbors(node)] for node in selected]


@arg_digest(form=form)
def get_bond_index_from_bond(item, indices="all", skip_digestion=False):
    """
    Getting bond index from bond in form networkx.Graph.


    Parameters
    ----------
    item : molecular system
        Argument item.
    indices : object, default='all'
        Argument indices.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    object
        Resulting object in object form.


    .. versionadded:: 1.0.0
    """
    if indices is None:
        return None
    if is_all(indices):
        return list(range(item.number_of_edges()))
    return list(indices)


@arg_digest(form=form)
def get_bonded_atoms_from_bond(item, indices="all", skip_digestion=False):
    """
    Getting bonded atoms from bond in form networkx.Graph.


    Parameters
    ----------
    item : molecular system
        Argument item.
    indices : object, default='all'
        Argument indices.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    object
        Resulting object in object form.


    .. versionadded:: 1.0.0
    """
    if indices is None:
        return None
    edges = get_bonded_atom_pairs_from_bond(item, skip_digestion=True)
    if not is_all(indices):
        edges = [edges[index] for index in indices]
    return sorted({atom_index for edge in edges for atom_index in edge})


@arg_digest(form=form)
def get_bond_index_from_system(item, skip_digestion=False):
    """
    Getting bond index from system in form networkx.Graph.


    Parameters
    ----------
    item : molecular system
        Argument item.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    object
        Resulting object in object form.


    .. versionadded:: 1.0.0
    """
    return get_bond_index_from_bond(item, skip_digestion=True)


@arg_digest(form=form)
def get_bonded_atoms_from_system(item, skip_digestion=False):
    """
    Getting bonded atoms from system in form networkx.Graph.


    Parameters
    ----------
    item : molecular system
        Argument item.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    object
        Resulting object in object form.


    .. versionadded:: 1.0.0
    """
    return get_bonded_atoms_from_bond(item, skip_digestion=True)


@arg_digest(form=form)
def get_bonded_atom_pairs_from_bond(item, indices="all", skip_digestion=False):
    """Getting edge endpoints as atom positions in node iteration order.

    Parameters
    ----------
    item : networkx.Graph
        Graph whose node keys identify the endpoints internally.
    indices : int, list, tuple or numpy.ndarray, default='all'
        Edge positions in request order.
    skip_digestion : bool, default=False
        Skip validation for previously checked arguments.

    Returns
    -------
    list
        One pair of zero-based atom positions per selected edge.

    .. versionadded:: 1.0.0
    """
    if indices is None:
        return None
    positions = {node: i for i, node in enumerate(item.nodes)}
    pairs = [[positions[a], positions[b]] for a, b in item.edges()]
    return pairs if is_all(indices) else [pairs[i] for i in indices]


@arg_digest(form=form)
def get_bonded_atom_pairs_from_atom(item, indices="all", skip_digestion=False):
    """Getting graph edges with at least one selected endpoint.

    Parameters
    ----------
    item : networkx.Graph
        Graph supplying the node and edge order.
    indices : int, list, tuple or numpy.ndarray, default='all'
        Positions of atoms incident to the requested edges.
    skip_digestion : bool, default=False
        Skip validation for previously checked arguments.

    Returns
    -------
    list
        One pair per incident edge in graph iteration order.

    .. versionadded:: 1.0.0
    """
    if indices is None:
        return None
    pairs = get_bonded_atom_pairs_from_bond(item, skip_digestion=True)
    if is_all(indices):
        return pairs
    selected = set(indices)
    return [pair for pair in pairs if pair[0] in selected or pair[1] in selected]


@arg_digest(form=form)
def get_bonded_atom_pairs_from_system(item, skip_digestion=False):
    """Getting all graph edges as pairs of zero-based atom positions.

    Parameters
    ----------
    item : networkx.Graph
        Graph supplying the node and edge order.
    skip_digestion : bool, default=False
        Skip validation for previously checked arguments.

    Returns
    -------
    list
        Atom positions of each edge in graph iteration order.

    .. versionadded:: 1.0.0
    """
    return get_bonded_atom_pairs_from_bond(item, skip_digestion=True)


def _stored_values(item, indices, attribute, values):
    if values and all(value is None for value in values):
        from .has_attribute import has_attribute

        # An assigned field may be unknown on every selected row.
        if is_all(indices) or not has_attribute(item, attribute, skip_digestion=True):
            return None
    if attribute in {"atom_id", "bond_id"}:
        return [None if value is None else str(value) for value in values]
    return values


def _node_values(item, indices, attribute):
    if indices is None:
        return None
    nodes = list(item.nodes)
    selected = nodes if is_all(indices) else (nodes[i] for i in indices)
    values = [item.nodes[index].get(attribute) for index in selected]
    return _stored_values(item, indices, attribute, values)


def _edge_values(item, indices, attribute):
    if indices is None:
        return None
    edges = list(item.edges(data=True))
    if not is_all(indices):
        edges = [edges[index] for index in indices]
    values = [data.get(attribute) for _, _, data in edges]
    return _stored_values(item, indices, attribute, values)


def _make_node_getter(attribute):
    @arg_digest(form=form)
    def getter(item, indices="all", skip_digestion=False):
        """
        Performing getter on form networkx.Graph.

        Parameters
        ----------
        item : networkx.Graph
            Source item in networkx.Graph form.
        indices : str, list, tuple, or numpy.ndarray, default='all'
            0-based element indices to extract.
        skip_digestion : bool, default=False
            Whether to skip MolSysMT's internal argument digestion mechanism.

        Returns
        -------
        object
            Resulting object in object form.

        .. versionadded:: 1.0.0
        """
        return _node_values(item, indices, attribute)

    getter.__name__ = f"get_{attribute}_from_atom"
    return getter


def _make_edge_getter(attribute):
    @arg_digest(form=form)
    def getter(item, indices="all", skip_digestion=False):
        """
        Performing getter on form networkx.Graph.

        Parameters
        ----------
        item : networkx.Graph
            Source item in networkx.Graph form.
        indices : str, list, tuple, or numpy.ndarray, default='all'
            0-based element indices to extract.
        skip_digestion : bool, default=False
            Whether to skip MolSysMT's internal argument digestion mechanism.

        Returns
        -------
        object
            Resulting object in object form.

        .. versionadded:: 1.0.0
        """
        return _edge_values(item, indices, attribute)

    getter.__name__ = f"get_{attribute}_from_bond"
    return getter


for _attribute in (
    "atom_id",
    "atom_name",
    "atom_type",
    "isotope",
    "group_index",
    "chain_index",
    "component_index",
    "formal_charge",
    "atom_is_aromatic",
    "n_unpaired_electrons",
    "n_implicit_hydrogens",
    "n_explicit_hydrogens",
    "allows_implicit_hydrogens",
    "atom_stereochemistry",
):
    globals()[f"get_{_attribute}_from_atom"] = _make_node_getter(_attribute)

for _attribute in (
    "bond_id",
    "bond_order",
    "fractional_bond_order",
    "bond_type",
    "bond_is_aromatic",
    "bond_is_conjugated",
    "bond_stereochemistry",
    "bond_stereo_atom_indices",
    "bond_donor_atom_index",
    "bond_acceptor_atom_index",
    "bond_joins_components",
    "bond_evidence",
):
    globals()[f"get_{_attribute}_from_bond"] = _make_edge_getter(_attribute)


@arg_digest(form=form)
def get_formal_charge_from_system(item, skip_digestion=False):
    """Reading formal charges in node order.

    Parameters
    ----------
    item : networkx.Graph
        Graph with optional integer formal charges in elementary-charge units.
    skip_digestion : bool, default=False
        Skip digestion only for already validated arguments.

    Returns
    -------
    list of int or None, or None
        One charge per atom, with None for unassigned rows. A missing
        field on the entire graph returns None.

    .. versionadded:: 1.0.0
    """
    return _node_values(item, "all", "formal_charge")


@arg_digest(form=form)
def get_n_atoms_from_atom(item, indices="all", skip_digestion=False):
    """Counting selected node positions including repetitions.

    Parameters
    ----------
    item : networkx.Graph
        Graph supplying the atom inventory.
    indices : str or list of int, default='all'
        Zero-based positions in node iteration order.
    skip_digestion : bool, default=False
        Skip digestion only for already validated arguments.

    Returns
    -------
    int or None
        Length of the selection, or the graph's node count for 'all'.

    .. versionadded:: 1.0.0
    """
    if indices is None:
        return None
    return item.number_of_nodes() if is_all(indices) else len(indices)


@arg_digest(form=form)
def get_n_bonds_from_atom(item, indices="all", skip_digestion=False):
    """Counting incident edges for each selected atom.

    Parameters
    ----------
    item : networkx.Graph
        Graph supplying the explicit edges.
    indices : str or list of int, default='all'
        Zero-based positions in node iteration order.
    skip_digestion : bool, default=False
        Skip digestion only for already validated arguments.

    Returns
    -------
    list of int or None
        One count per selected position. Parallel edges count separately
        and a loop contributes one bond to its atom.

    .. versionadded:: 1.0.0
    """
    rows = get_bond_index_from_atom(item, indices=indices, skip_digestion=True)
    return None if rows is None else [len(row) for row in rows]


@arg_digest(form=form)
def get_n_atoms_from_system(item, skip_digestion=False):
    """
    Getting n atoms from system in form networkx.Graph.


    Parameters
    ----------
    item : molecular system
        Argument item.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    object
        Resulting object in object form.


    .. versionadded:: 1.0.0
    """
    return item.number_of_nodes()


@arg_digest(form=form)
def get_n_bonds_from_system(item, skip_digestion=False):
    """
    Getting n bonds from system in form networkx.Graph.


    Parameters
    ----------
    item : molecular system
        Argument item.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    object
        Resulting object in object form.


    .. versionadded:: 1.0.0
    """
    return item.number_of_edges()


def _make_graph_getter(attribute):
    @arg_digest(form=form)
    def getter(item, skip_digestion=False):
        """
        Performing getter on form networkx.Graph.

        Parameters
        ----------
        item : networkx.Graph
            Source item in networkx.Graph form.
        skip_digestion : bool, default=False
            Whether to skip MolSysMT's internal argument digestion mechanism.

        Returns
        -------
        object
            Resulting object in object form.

        .. versionadded:: 1.0.0
        """
        return item.graph.get(attribute)

    getter.__name__ = f"get_{attribute}_from_system"
    return getter


for _attribute in (
    "connectivity_completeness",
    "component_completeness",
    "component_evidence",
):
    globals()[f"get_{_attribute}_from_system"] = _make_graph_getter(_attribute)


__all__ = [
    name
    for name, obj in globals().items()
    if isinstance(obj, types.FunctionType) and name.startswith("get_")
]
