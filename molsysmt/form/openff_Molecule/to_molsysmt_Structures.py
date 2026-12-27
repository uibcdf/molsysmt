import numpy as np

from molsysmt._private.argdigest import arg_digest


@arg_digest(form="openff.Molecule")
def to_molsysmt_Structures(
    item, atom_indices="all", structure_indices="all", skip_digestion=False
):
    """
    Converting from openff.Molecule to molsysmt.Structures.


    Parameters
    ----------
    item : molecular system
        Argument item.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Atom indices (0-based) to include.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Conformer positions to retain in request order. None omits coordinates.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    molsysmt.Structures
        Resulting object in molsysmt.Structures form.


    .. versionadded:: 1.0.0
    """

    from molsysmt import pyunitwizard as puw
    from molsysmt._private.variables import is_all
    from molsysmt.native import Structures

    tmp_item = Structures()
    if structure_indices is None:
        return tmp_item
    conformers = item.conformers
    if conformers is None:
        return tmp_item

    if is_all(structure_indices):
        structure_indices = range(len(conformers))
    selected = [conformers[index] for index in structure_indices]
    coordinates = np.asarray(
        [conformer.m_as("angstrom") for conformer in selected], dtype=np.float64
    ).reshape((len(selected), item.n_atoms, 3))
    if not is_all(atom_indices):
        coordinates = coordinates[:, atom_indices, :]
    coordinates = puw.standardize(puw.quantity(coordinates, "angstrom"))
    tmp_item.append(
        structure_id=np.asarray(list(structure_indices), dtype=np.int64),
        coordinates=coordinates,
        skip_digestion=True,
    )
    return tmp_item
