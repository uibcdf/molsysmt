from molsysmt._private.argdigest import arg_digest


@arg_digest(form="mdtraj.Topology")
def to_string_amino_acids_1(item, atom_indices="all", skip_digestion=False):
    """
    Converting from mdtraj.Topology to string:amino_acids_1.


    Parameters
    ----------
    item : molecular system
        Source topology. Water and other non-protein groups are omitted.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Selected atoms contribute groups once in source order.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    string:amino_acids_1
        Resulting object in string:amino_acids_1 form.


    .. versionadded:: 1.0.0
    """

    from itertools import repeat

    from molsysmt._private.name_resolution import project_sequence

    from ._sequence import selected_groups

    names, kinds, positions = selected_groups(item, atom_indices)
    letters, _ = project_sequence(
        names, kinds, positions, repeat(None, len(names)), caller=__name__
    )
    return letters or "amino_acids_1:"
