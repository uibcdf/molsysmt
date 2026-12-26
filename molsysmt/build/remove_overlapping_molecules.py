import numpy as np

from molsysmt._private.argdigest import arg_digest
from molsysmt._private.atom_indices import complementary_atom_indices


@arg_digest()
def remove_overlapping_molecules(
    molecular_system,
    selection,
    selection_2=None,
    structure_index=0,
    threshold="3 angstroms",
    pbc=True,
    syntax="MolSysMT",
):
    """
    Removing molecules that overlap a reference selection within a distance threshold.

    A contact with the reference removes the entire molecule containing the
    selected atom. The calculation uses one structure to choose which molecules
    to remove from the system.


    Parameters
    ----------
    molecular_system : molecular system
        Molecular system in any supported MolSysMT format.
    selection : str, list, tuple, or numpy.ndarray
        Atoms whose parent molecules may be removed.
    selection_2 : str, list, tuple, or numpy.ndarray, default=None
        Reference atoms. By default, use the complement of ``selection``.
    structure_index : int, default=0
        Zero-based index of the structure used for distance measurements.
    threshold : float or quantity, default='3 angstroms'
        Distance cutoff threshold quantity.
    pbc : bool, default=True
        Whether to take periodic boundary conditions into account.
    syntax : str, default='MolSysMT'
        Selection syntax used to evaluate `selection` (e.g., 'MolSysMT', 'MDTraj').

    Returns
    -------
    molecular system
        System with overlapping molecules removed. With no overlaps the
        original object is returned.

    Examples
    --------
    >>> import molsysmt as msm
    >>> molsys = msm.convert(msm.systems["caffeine"]["caffeine.sdf"])
    >>> duplicates = msm.merge([molsys, molsys])
    >>> result = msm.build.remove_overlapping_molecules(
    ...     duplicates, selection="molecule_index == 1", pbc=False)
    >>> msm.get(result, n_molecules=True)
    1
    """

    from molsysmt import get, remove, select
    from molsysmt.pbc import has_pbc
    from molsysmt.structure import get_contacts

    if pbc:
        pbc = has_pbc(molecular_system)

    atom_indices = select(molecular_system, selection=selection, syntax=syntax)

    if selection_2 is None:
        atom_indices_2 = complementary_atom_indices(molecular_system, atom_indices)
    else:
        atom_indices_2 = select(molecular_system, selection=selection_2, syntax=syntax)

    contact_map = get_contacts(
        molecular_system,
        selection=atom_indices,
        selection_2=atom_indices_2,
        structure_indices=structure_index,
        threshold=threshold,
        pbc=pbc,
        output_type="numpy.ndarray",
    )

    mask = np.any(contact_map[0], axis=1)
    atoms_to_be_removed = np.array(atom_indices)[mask].tolist()
    molecules_to_be_removed = get(
        molecular_system,
        element="atom",
        selection=atoms_to_be_removed,
        molecule_index=True,
    )
    molecules_to_be_removed = np.unique(molecules_to_be_removed)
    atoms_to_be_removed = select(
        molecular_system, selection="molecule_index==@molecules_to_be_removed"
    )
    if len(atoms_to_be_removed):
        output = remove(molecular_system, selection=atoms_to_be_removed)
    else:
        output = molecular_system

    return output
