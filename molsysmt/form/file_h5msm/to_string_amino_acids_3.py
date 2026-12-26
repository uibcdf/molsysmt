from molsysmt._private.argdigest import arg_digest


@arg_digest(form="file:h5msm")
def to_string_amino_acids_3(item, group_indices="all", skip_digestion=False):
    """
    Converting from file:h5msm to string:amino_acids_3.


    Parameters
    ----------
    item : molecular system
        Legacy H5MSM source. The projection reads group names and types.
    group_indices : int, list, tuple, or numpy.ndarray, default='all'
        Original group positions in requested order, including repeats.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    string:amino_acids_3
        Resulting object in string:amino_acids_3 form.


    .. versionadded:: 1.0.0
    """

    from molsysmt._private.name_resolution import three_letter_sequence

    from ._sequence import selected_groups

    names, kinds, _ = selected_groups(item, group_indices)
    return three_letter_sequence(names, kinds)
