from molsysmt._private.argdigest import arg_digest


@arg_digest(form="MDAnalysis.Universe")
def to_molsysmt_MolSys(
    item, atom_indices="all", structure_indices="all", skip_digestion=False
):
    """
    Converting from MDAnalysis.Universe to molsysmt.MolSys.


    Parameters
    ----------
    item : molecular system
        Argument item.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Atom indices (0-based) to include.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Structure indices (0-based) to include or process.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    molsysmt.MolSys
        Selected inventory and structures. An explicit bond table supplies
        partial connectivity. Formal charges alone preserve a state with
        unavailable connectivity. With neither, the chemical domain is absent.


    .. versionadded:: 1.0.0
    """

    from molsysmt._private.resident_inventory import retained_atoms
    from molsysmt.form.MDAnalysis_Topology._read_native import read_native

    from .to_molsysmt_Structures import to_molsysmt_Structures

    atom_indices = retained_atoms(
        item._topology, atom_indices, to_molsysmt_MolSys, provider="mdanalysis"
    )

    tmp_item = read_native(
        item._topology, atom_indices=atom_indices, skip_digestion=True
    )
    tmp_item.structures = to_molsysmt_Structures(
        item,
        atom_indices=atom_indices,
        structure_indices=structure_indices,
        skip_digestion=True,
    )

    return tmp_item
