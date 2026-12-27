"""Query the OpenMM particle axis without constructing a molecular hierarchy."""

from molsysmt._private.argdigest import arg_digest
from molsysmt._private.variables import is_all

form = "openmm.System"
__all__ = [
    "get_atom_index_from_atom",
    "get_atom_index_from_system",
    "get_n_atoms_from_atom",
    "get_n_atoms_from_system",
]


@arg_digest(form=form)
def get_atom_index_from_atom(item, indices="all", skip_digestion=False):
    """Getting OpenMM particle indices in request order.

    Parameters
    ----------
    item : openmm.System
        Engine particle and force model.
    indices : list, tuple or numpy.ndarray, default='all'
        Selected particle positions, including repeats.
    skip_digestion : bool, default=False
        Skip validation for a normalized request.

    Returns
    -------
    list of int
        Zero-based particle positions.

    .. versionadded:: 1.0.0
    """
    return list(range(item.getNumParticles())) if is_all(indices) else list(indices)


@arg_digest(form=form)
def get_atom_index_from_system(item, skip_digestion=False):
    """Listing particle positions for the entire OpenMM System.

    Parameters
    ----------
    item : openmm.System
        Engine particle and force model.
    skip_digestion : bool, default=False
        Skip validation for a normalized request.

    Returns
    -------
    list of int
        All particle indices in OpenMM order.

    .. versionadded:: 1.0.0
    """
    return get_atom_index_from_atom(item, skip_digestion=True)


@arg_digest(form=form)
def get_n_atoms_from_atom(item, indices="all", skip_digestion=False):
    """Counting selected particle positions.

    Parameters
    ----------
    item : openmm.System
        Engine particle and force model.
    indices : list, tuple or numpy.ndarray, default='all'
        Selected particle positions, including repeats.
    skip_digestion : bool, default=False
        Skip validation for a normalized request.

    Returns
    -------
    int
        Number of requested particle positions.

    .. versionadded:: 1.0.0
    """
    return item.getNumParticles() if is_all(indices) else len(indices)


@arg_digest(form=form)
def get_n_atoms_from_system(item, skip_digestion=False):
    """Counting all particles in an OpenMM System.

    Parameters
    ----------
    item : openmm.System
        Engine particle and force model.
    skip_digestion : bool, default=False
        Skip validation for a normalized request.

    Returns
    -------
    int
        Particle count, including any virtual sites.

    .. versionadded:: 1.0.0
    """
    return item.getNumParticles()
