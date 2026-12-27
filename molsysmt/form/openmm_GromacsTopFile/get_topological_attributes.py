"""Count the inventory without building the native hierarchy."""

from molsysmt._private.argdigest import arg_digest

__all__ = [
    "get_n_atoms_from_system",
    "get_bond_type_from_bond",
    "get_bond_order_from_bond",
    "get_bond_is_aromatic_from_bond",
    "get_bond_index_from_bond",
    "get_n_bonds_from_bond",
    "get_bonded_atom_pairs_from_bond",
    "get_bonded_atoms_from_bond",
]


@arg_digest(form="openmm.GromacsTopFile")
def get_n_atoms_from_system(item, skip_digestion=False):
    """Counting atoms across all parsed molecule copies.

    Parameters
    ----------
    item : openmm.GromacsTopFile
        Parsed GROMACS topology.
    skip_digestion : bool, default=False
        Skip validation for a checked provider instance.

    Returns
    -------
    int
        Number of atoms in the expanded inventory.

    .. versionadded:: 1.0.0
    """
    return item.topology.getNumAtoms()


@arg_digest(form="openmm.GromacsTopFile")
def get_bond_type_from_bond(item, indices="all", skip_digestion=False):
    """Reading the OpenMM bond labels before native connectivity interpretation.

    Parameters
    ----------
    item : openmm.GromacsTopFile
        Parsed GROMACS topology.
    indices : array-like of int or str, default='all'
        Bond positions in query order.
    skip_digestion : bool, default=False
        Skip validation for a checked provider instance.

    Returns
    -------
    list
        Provider labels or None at positions without a label.

    .. versionadded:: 1.0.0
    """
    from molsysmt.form.openmm_Topology.get_topological_attributes import (
        get_bond_type_from_bond as read,
    )

    return read(item.topology, indices=indices, skip_digestion=True)


@arg_digest(form="openmm.GromacsTopFile")
def get_bond_order_from_bond(item, indices="all", skip_digestion=False):
    """Reading stored OpenMM bond orders in query order.

    Parameters
    ----------
    item : openmm.GromacsTopFile
        Parsed GROMACS topology.
    indices : array-like of int or str, default='all'
        Bond positions in query order.
    skip_digestion : bool, default=False
        Skip validation for a checked provider instance.

    Returns
    -------
    list
        Explicit orders or None at positions without an order.

    .. versionadded:: 1.0.0
    """
    from molsysmt.form.openmm_Topology.get_topological_attributes import (
        get_bond_order_from_bond as read,
    )

    return read(item.topology, indices=indices, skip_digestion=True)


@arg_digest(form="openmm.GromacsTopFile")
def get_bond_is_aromatic_from_bond(item, indices="all", skip_digestion=False):
    """Checking aromaticity using the supplied OpenMM labels.

    Parameters
    ----------
    item : openmm.GromacsTopFile
        Parsed GROMACS topology.
    indices : array-like of int or str, default='all'
        Bond positions in query order.
    skip_digestion : bool, default=False
        Skip validation for a checked provider instance.

    Returns
    -------
    list
        A flag for each labeled bond and None where the label is missing.

    .. versionadded:: 1.0.0
    """
    from molsysmt.form.openmm_Topology.get_topological_attributes import (
        get_bond_is_aromatic_from_bond as read,
    )

    return read(item.topology, indices=indices, skip_digestion=True)


@arg_digest(form="openmm.GromacsTopFile")
def get_bond_index_from_bond(item, indices="all", skip_digestion=False):
    """Reading positions on the parsed bond axis.

    Parameters
    ----------
    item : openmm.GromacsTopFile
        Parsed GROMACS topology.
    indices : array-like of int or str, default='all'
        Bond positions in query order.
    skip_digestion : bool, default=False
        Skip validation for a checked provider instance.

    Returns
    -------
    list
        Selected zero-based bond positions, with repetitions.

    .. versionadded:: 1.0.0
    """
    from molsysmt.form.openmm_Topology.get_topological_attributes import (
        get_bond_index_from_bond as read,
    )

    return read(item.topology, indices=indices, skip_digestion=True)


@arg_digest(form="openmm.GromacsTopFile")
def get_n_bonds_from_bond(item, indices="all", skip_digestion=False):
    """Counting the queried positions on the parsed bond axis.

    Parameters
    ----------
    item : openmm.GromacsTopFile
        Parsed GROMACS topology.
    indices : array-like of int or str, default='all'
        Bond positions in query order.
    skip_digestion : bool, default=False
        Skip validation for a checked provider instance.

    Returns
    -------
    int
        Number of selected bonds, including repeated positions.

    .. versionadded:: 1.0.0
    """
    from molsysmt.form.openmm_Topology.get_topological_attributes import (
        get_n_bonds_from_bond as read,
    )

    return read(item.topology, indices=indices, skip_digestion=True)


@arg_digest(form="openmm.GromacsTopFile")
def get_bonded_atom_pairs_from_bond(item, indices="all", skip_digestion=False):
    """Reading the endpoints of each queried OpenMM bond.

    Parameters
    ----------
    item : openmm.GromacsTopFile
        Parsed GROMACS topology.
    indices : array-like of int or str, default='all'
        Bond positions in query order.
    skip_digestion : bool, default=False
        Skip validation for a checked provider instance.

    Returns
    -------
    list
        Sorted atom index pairs in bond query order.

    .. versionadded:: 1.0.0
    """
    from molsysmt.form.openmm_Topology.get_topological_attributes import (
        get_bonded_atom_pairs_from_bond as read,
    )

    return read(item.topology, indices=indices, skip_digestion=True)


@arg_digest(form="openmm.GromacsTopFile")
def get_bonded_atoms_from_bond(item, indices="all", skip_digestion=False):
    """Finding atoms participating in the queried bonds.

    Parameters
    ----------
    item : openmm.GromacsTopFile
        Parsed GROMACS topology.
    indices : array-like of int or str, default='all'
        Bond positions in query order.
    skip_digestion : bool, default=False
        Skip validation for a checked provider instance.

    Returns
    -------
    list
        Sorted unique atom positions incident to the selected bonds.

    .. versionadded:: 1.0.0
    """
    from molsysmt.form.openmm_Topology.get_topological_attributes import (
        get_bonded_atoms_from_bond as read,
    )

    return read(item.topology, indices=indices, skip_digestion=True)
