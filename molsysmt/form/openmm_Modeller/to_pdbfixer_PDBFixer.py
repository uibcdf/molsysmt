from depdigest import dep_digest

from molsysmt._private.argdigest import arg_digest
from molsysmt._private.smonitor import NotImplementedMethodError
from molsysmt._private.variables import is_all


@arg_digest(form="openmm.Modeller")
@dep_digest("pdbfixer")
def to_pdbfixer_PDBFixer(
    item, atom_indices="all", structure_indices="all", skip_digestion=False
):
    """Building a PDBFixer object from an OpenMM Modeller's topology and pose.

    Parameters
    ----------
    item : openmm.Modeller
        Source of the OpenMM inventory, declared chemistry, box and positions.
    atom_indices : int or array_like or str, default='all'
        Atoms to retain once each in source order.
    structure_indices : int or array_like or str, default='all'
        The single pose, selected with 'all' or [0].
    skip_digestion : bool, default=False
        Whether to skip argument digestion for a trusted internal call.

    Returns
    -------
    pdbfixer.PDBFixer
        Independent topology, selected positions in nanometers and fresh repair
        templates. Source labels and declared bond types and orders are copied.

    Examples
    --------
    >>> import numpy as np
    >>> from openmm import app, unit
    >>> topology = app.Topology()
    >>> group = topology.addResidue('GLY', topology.addChain('A'))
    >>> atom = topology.addAtom('CA', app.element.carbon, group, id='site-42')
    >>> modeller = app.Modeller(topology, np.zeros((1, 3)) * unit.nanometer)
    >>> fixer = to_pdbfixer_PDBFixer(modeller)
    >>> next(fixer.topology.atoms()).id
    'site-42'

    .. admonition:: User guide

       See :ref:`Tutorial_Form_openmm_Modeller` and :ref:`Tutorial_Form_pdbfixer_PDBFixer`.

    .. versionadded:: 1.0.0
    """
    from molsysmt.basic._index_validation import validate_structure_indices
    from molsysmt.form.pdbfixer_PDBFixer._from_openmm import from_selected_openmm
    from molsysmt.form.pdbfixer_PDBFixer._selection import (
        retained_atoms,
        selected_coordinates,
    )

    caller = to_pdbfixer_PDBFixer
    structures = validate_structure_indices(
        item, structure_indices, caller, count_getter=lambda _: 1
    )
    if not is_all(structures) and structures != [0]:
        raise NotImplementedMethodError(
            method="representing zero or multiple structures in a PDBFixer object",
            caller=caller,
        )
    retained = retained_atoms(item, atom_indices, caller)
    coordinates = selected_coordinates(item, retained, caller)
    return from_selected_openmm(item.topology, retained, coordinates[0], caller)
