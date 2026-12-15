import types

from molsysmt._private.argdigest import arg_digest
from molsysmt._private.variables import is_all

from ._snapshot import particle_count as _get_n_atoms

form = "openmm.State"


@arg_digest(form=form)
def get_atom_index_from_atom(item, indices="all", skip_digestion=False):
    """
    Reading particle indices from an OpenMM State.

    Parameters
    ----------
    item : molecular system
        OpenMM State with the fields requested at capture time.
    indices : int, list, tuple, or numpy.ndarray, default='all'
        Keep selected particles in the requested order, including repeats.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    list of int or None
        Zero-based particle positions in the selected order.
        Missing particle data leaves the field unavailable.

    .. versionadded:: 1.0.0
    """
    if indices is None:
        return None
    if is_all(indices):
        count = _get_n_atoms(item)
        return None if count is None else list(range(count))
    return list(indices)


@arg_digest(form=form)
def get_n_atoms_from_atom(item, indices="all", skip_digestion=False):
    """Counting selected particles in an OpenMM State.

    Parameters
    ----------
    item : molecular system
        OpenMM State supplying the particle axis.
    indices : int, list, tuple, or numpy.ndarray, default='all'
        Source particle positions. Repeated entries count separately.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    int or None
        Number of selected positions. Missing particle data leaves the field unavailable.

    .. versionadded:: 1.0.0
    """
    from molsysmt._private.variables import is_all

    count = get_n_atoms_from_system(item, skip_digestion=True)
    if count is None or indices is None:
        return None
    return count if is_all(indices) else len(indices)


@arg_digest(form=form)
def get_n_atoms_from_system(item, skip_digestion=False):
    """
    Reading the particle count from an OpenMM State.

    Parameters
    ----------
    item : molecular system
        OpenMM State with the fields requested at capture time.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    int or None
        Particle count inferred from positions, velocities or forces.
        Missing particle data leaves the field unavailable.

    .. versionadded:: 1.0.0
    """
    return _get_n_atoms(item)


__all__ = [
    name
    for name, obj in globals().items()
    if isinstance(obj, types.FunctionType) and name.startswith("get_")
]
