from molsysmt._private.argdigest import arg_digest


@arg_digest(form="pdbfixer.PDBFixer")
def to_molsysmt_Structures(
    item, atom_indices="all", structure_indices="all", skip_digestion=False
):
    """
    Converting from pdbfixer.PDBFixer to molsysmt.Structures.


    Parameters
    ----------
    item : molecular system
        PDBFixer source supplying one structure and an optional periodic box.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Source atoms to gather in the requested order, including repetitions.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Positions on the single-structure axis. Repeated zeros repeat the pose
        and its box. An empty list retains the selected atom dimension.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    molsysmt.Structures
        Independent coordinates and periodic box vectors in nanometers.


    Examples
    --------
    >>> import molsysmt as msm
    >>> from pdbfixer import PDBFixer
    >>> molsys = PDBFixer(filename=str(msm.systems["Trp-Cage"]["1l2y.pdb"]))
    >>> result = msm.convert(molsys, to_form="molsysmt.Structures",
    ...                      selection=[3, 1, 3], structure_indices=[0, 0])
    >>> result.coordinates.shape
    (2, 3, 3)

    .. versionadded:: 1.0.0
    """

    from molsysmt.form.openmm_Topology.get_structural_attributes import _box_quantity
    from molsysmt.native.structures import Structures

    from .get_structural_attributes import _coordinates, _selected_structure_indices

    structure_indices = _selected_structure_indices(item, structure_indices)
    return Structures(
        coordinates=_coordinates(item, atom_indices, structure_indices),
        box=_box_quantity(item.topology, structure_indices),
        skip_digestion=True,
    )
