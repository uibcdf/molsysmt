import types

from molsysmt._private.argdigest import arg_digest
from molsysmt._private.variables import is_all

form = "string:amino_acids_3"


@arg_digest(form="string:amino_acids_3")
def get_n_groups_from_system(item, skip_digestion=False):
    """Counting group positions in a sequence.

    Parameters
    ----------
    item : string:amino_acids_3
        Source sequence on its original positional axis.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    int
        Number of complete three-letter groups, including terminal caps.

    .. versionadded:: 1.0.0
    """
    from molsysmt._private.smonitor import ArgumentError

    count, remainder = divmod(len(item.removeprefix("amino_acids_3:")), 3)
    if remainder:
        raise ArgumentError(
            "item",
            caller=__name__,
            message="Sequence text must contain complete group codes.",
        )
    return count


@arg_digest(form=form)
def get_group_index_from_group(item, indices="all", skip_digestion=False):
    """
    Getting group index from group in form string:amino_acids_3.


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
    output = range(get_n_groups_from_system(item, skip_digestion=True))
    if indices is None:
        return None
    return list(output) if is_all(indices) else [output[ii] for ii in indices]


@arg_digest(form=form)
def get_group_name_from_group(item, indices="all", skip_digestion=False):
    """
    Getting group name from group in form string:amino_acids_3.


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
    sequence = item.removeprefix("amino_acids_3:")
    positions = get_group_index_from_group(item, indices=indices, skip_digestion=True)
    return [sequence[i * 3 : (i + 1) * 3].upper() for i in positions]


__all__ = [
    name
    for name, obj in globals().items()
    if isinstance(obj, types.FunctionType) and name.startswith("get_")
]
