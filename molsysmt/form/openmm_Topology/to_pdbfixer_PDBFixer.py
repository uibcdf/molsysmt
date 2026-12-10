from depdigest import dep_digest

from molsysmt._private.argdigest import arg_digest
from molsysmt._private.smonitor import ArgumentError
from molsysmt._private.variables import is_all


@arg_digest(form="openmm.Topology")
@dep_digest("pdbfixer")
def to_pdbfixer_PDBFixer(
    item, atom_indices="all", coordinates=None, skip_digestion=False
):
    """Building a PDBFixer object from an OpenMM topology and supplied positions.

    Parameters
    ----------
    item : openmm.Topology
        Source of atom labels, formal charges, bonds and periodic box vectors.
    atom_indices : int or array_like or str, default='all'
        Atoms to retain once each in source order.
    coordinates : quantity, default=None
        Required length quantity with one row per source atom or per retained
        atom in ascending source order. Supply one pose or a series of poses.
        A series with multiple structures uses the first and emits a warning.
    skip_digestion : bool, default=False
        Whether to skip argument digestion for a trusted internal call.

    Returns
    -------
    pdbfixer.PDBFixer
        Independent selected topology and positions in nanometers, initialized
        with PDBFixer's standard repair templates.

    Examples
    --------
    >>> import numpy as np
    >>> from openmm import app, unit
    >>> topology = app.Topology()
    >>> group = topology.addResidue('GLY', topology.addChain('A'))
    >>> atom = topology.addAtom('CA', app.element.carbon, group, id='site-42')
    >>> pose = np.array([[0.123456789, 0., 0.]]) * unit.nanometer
    >>> fixer = to_pdbfixer_PDBFixer(topology, coordinates=pose)
    >>> next(fixer.topology.atoms()).id
    'site-42'
    >>> fixer.positions.value_in_unit(unit.nanometer).tolist()
    [[0.123456789, 0.0, 0.0]]

    .. admonition:: User guide

       See :ref:`Tutorial_Form_openmm_Topology` and :ref:`Tutorial_Form_pdbfixer_PDBFixer`.

    .. versionadded:: 1.0.0
    """
    from smonitor.integrations import context_extra, emit_from_catalog

    from molsysmt._private.smonitor import CATALOG
    from molsysmt.form.pdbfixer_PDBFixer._from_openmm import from_selected_openmm
    from molsysmt.form.pdbfixer_PDBFixer._selection import retained_atoms

    caller = to_pdbfixer_PDBFixer
    retained = retained_atoms(item, atom_indices, caller)
    if coordinates is None or coordinates.shape[0] == 0:
        raise ArgumentError(
            "coordinates",
            caller=caller,
            message="Supply at least one coordinate structure.",
        )
    if coordinates.shape[0] > 1:
        emit_from_catalog(
            CATALOG["warnings"]["AmbiguousStructureWarning"],
            extra=context_extra(
                caller=__name__,
                operation="convert",
                extra={"count": coordinates.shape[0]},
            ),
        )

    positions = coordinates[0]
    if len(positions) == item.getNumAtoms():
        if not is_all(retained):
            positions = positions[retained]
    elif is_all(retained) or len(positions) != len(retained):
        raise ArgumentError(
            "coordinates",
            caller=caller,
            message="Supply one position per source atom or per retained atom in source order.",
        )
    return from_selected_openmm(item, retained, positions, caller)
