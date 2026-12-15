#######################################################################################
########### THE FOLLOWING LINES NEED TO BE CUSTOMIZED FOR EVERY CLASS  ################
#######################################################################################

import types

from molsysmt._private.argdigest import arg_digest

form = "openmm.Context"


## From atom


@arg_digest(form=form)
def get_atom_index_from_atom(item, indices="all", skip_digestion=False):
    """
    Reading particle indices from an OpenMM Context.

    Parameters
    ----------
    item : molecular system
        Live OpenMM Context with a single current structure.
    indices : int, list, tuple, or numpy.ndarray, default='all'
        Keep selected particles in the requested order, including repeats.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    list of int
        Zero-based particle positions in the selected order.

    .. versionadded:: 1.0.0
    """
    from molsysmt._private.variables import is_all

    if indices is None:
        return None
    if is_all(indices):
        return list(range(item.getSystem().getNumParticles()))
    return list(indices)


## From group

## From component

## From molecule

## From chain

## From entity

## From system


@arg_digest(form=form)
def get_n_atoms_from_atom(item, indices="all", skip_digestion=False):
    """Counting selected particles in an OpenMM Context.

    Parameters
    ----------
    item : molecular system
        OpenMM Context supplying the particle axis.
    indices : int, list, tuple, or numpy.ndarray, default='all'
        Source particle positions. Repeated entries count separately.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    int
        Number of selected positions. The System supplies the complete particle count.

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
    Reading the particle count from an OpenMM Context.

    Parameters
    ----------
    item : molecular system
        Live OpenMM Context with a single current structure.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    int
        Number of particles in the System.

    .. versionadded:: 1.0.0
    """
    return item.getSystem().getNumParticles()


## From bond


# List of functions to be imported

__all__ = [
    name
    for name, obj in globals().items()
    if isinstance(obj, types.FunctionType) and name.startswith("get_")
]
