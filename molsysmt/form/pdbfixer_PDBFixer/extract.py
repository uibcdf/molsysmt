from depdigest import dep_digest

from molsysmt._private.argdigest import arg_digest
from molsysmt._private.variables import is_all


@arg_digest(form="pdbfixer.PDBFixer")
@dep_digest("pdbfixer")
def extract(
    item,
    atom_indices="all",
    structure_indices="all",
    copy_if_all=True,
    skip_digestion=False,
):
    """
    Extracting a subset of elements or structures from form pdbfixer.PDBFixer.


    Parameters
    ----------
    item : molecular system
        Source PDBFixer object and its repair state.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Source atoms to retain once each, in source order.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        The sole structure, selected with all or [0].
    copy_if_all : bool, default=True
        Whether to copy an unrestricted source. False permits reusing it.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    pdbfixer.PDBFixer
        Independent copied/selected object with atom inventory and coordinates
        in the same canonical source order. Unrestricted explicit reuse returns
        the original object.


    Notes
    -----
    A complete copy retains registered templates and repair decisions. An atom
    subset copies the selected OpenMM topology and positions directly. It
    clears deposited sequence records and repair decisions tied to the old
    inventory. The OpenMM platform is shared by reference.

    .. versionadded:: 1.0.0
    """

    from copy import copy as shallow_copy
    from copy import deepcopy

    from molsysmt import pyunitwizard as puw
    from molsysmt._private.smonitor import NotImplementedMethodError
    from molsysmt.form.openmm_Topology.extract import extract as extract_topology

    from ._selection import retained_atoms, selected_coordinates
    from .copy import copy
    from .get_structural_attributes import _selected_structure_indices

    structures = _selected_structure_indices(item, structure_indices)
    if not is_all(structures) and structures != [0]:
        raise NotImplementedMethodError(
            method="representing zero or multiple structures in a PDBFixer object",
            caller=extract,
        )
    retained = retained_atoms(item, atom_indices, extract)
    if is_all(retained) and is_all(structures) and not copy_if_all:
        return item
    if is_all(retained) or len(retained) == item.topology.getNumAtoms():
        return copy(item, skip_digestion=True)

    topology = extract_topology(
        item.topology, atom_indices=retained, skip_digestion=True
    )
    selected = selected_coordinates(item, retained, extract)
    positions = puw.convert(selected[0], to_unit="nm", to_form="openmm.unit")
    subset = shallow_copy(item)
    subset.source = None
    subset.sequences = []
    subset.modifiedResidues = []
    for name in (
        "missingResidues",
        "nonstandardResidues",
        "missingAtoms",
        "missingTerminals",
    ):
        vars(subset).pop(name, None)
    return deepcopy(
        subset,
        {
            id(item.topology): topology,
            id(item.positions): positions,
            id(item.platform): item.platform,
        },
    )
