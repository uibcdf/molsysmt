from smonitor import signal

from molsysmt import pyunitwizard as puw
from molsysmt._private.argdigest import arg_digest
from molsysmt._private.smonitor import NotImplementedMethodError


@signal(tags=["api", "structure"])
@arg_digest()
def shift_dihedral_angles(
    molecular_system,
    dihedral_quartets=None,
    shifts=None,
    blocks=None,
    structure_indices="all",
    pbc=True,
    in_place=False,
    engine="MolSysMT",
    skip_digestion=False,
    *,
    chemical_state="structure",
):
    """
    Shifting torsions by finite increments within selected atom blocks.

    Reads the current dihedral angles with ``get_dihedral_angles``, adds the
    requested shifts, and writes the result back with ``set_dihedral_angles``.
    All covalent-block detection and PBC handling are delegated to
    ``set_dihedral_angles``.


    Parameters
    ----------
    molecular_system : molecular system
        System with readable and writable coordinates. Convert an input with
        read-only coordinates to a native MolSys before editing.
    dihedral_quartets : list, tuple, numpy.ndarray, or None, default=None
        Nonempty zero-based atom-index quartets with shape ``(n_quartets, 4)``.
        A single quartet can be given as a vector. Each quartet contains four
        distinct, in-range integer atom indices.
    shifts : PyUnitWizard quantity or None, default=None
        Finite real angular increments, as a quantity or unit-bearing string.
        Scalars broadcast over structures and quartets; vectors specify one
        increment per quartet. A matrix has shape ``(n_structures, n_quartets)``;
        either axis may have size one for broadcasting.
    blocks : list, tuple, numpy.ndarray, or None, default=None
        Pool of nonempty one-dimensional integer atom-index lists. For each
        quartet, the union of all blocks containing its fourth atom is rotated.
        Every fourth atom must belong to a block. Indices must be in range.
        None computes the moving block separately for each central bond.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Structure indices (0-based) to include or process.
    pbc : bool, default=True
        Whether to take periodic boundary conditions into account.
    in_place : bool, default=False
        Whether to modify the input molecular system in place.
    engine : str, default='MolSysMT'
        Backend used to perform the calculation.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.
    chemical_state : str, int or None, default='structure'
        Graph for automatic blocks. The selected structures must resolve to
        one state by default. Use 'reference' or None for the reference state,
        or pass a state index. Explicit blocks supply their own moving atoms.

    Returns
    -------
    molecular system or None
        A new molecular system with the shifted dihedral angles when
        ``in_place=False``; ``None`` when ``in_place=True``.


    Raises
    ------
    ArgumentError
        If increments or blocks are invalid, a central bond is absent, or the
        terminal atoms are incompatible with the moving side.
    ArgumentLengthError
        If angular dimensions cannot broadcast to the selected structures/quartets.
    StructuralInconsistencyError
        If an automatic axis lies on a cycle, the assigned state is unresolved
        or mixed, or the rotation produces nonfinite moving coordinates.
    NotImplementedMethodError
        If an unsupported engine is requested.


    Notes
    -----
    All validation and rotation finish before coordinates are published. Rejection
    preserves the input coordinates, box, topology and named interaction coverage.
    A successful edit invalidates interactions on edited structures, including
    previously evaluated empty structures. Explicit blocks bypass the graph
    check. Automatic blocks use stored connectivity and require a central
    bond whose removal disconnects its endpoints. A sole chemical state
    resolves implicitly when the system has no assignment map. For systems
    with multiple assigned states, edit each state's structures in a separate
    call. Selecting a graph for an edit preserves all structure assignments.

    Examples
    --------
    >>> import numpy as np
    >>> import molsysmt as msm
    >>> molsys = msm.convert(msm.systems['Met-enkephalin']['met_enkephalin.h5msm'])
    >>> quartet = msm.chemical_states.get_dihedral_quartets(molsys, phi=True)[2]
    >>> before = msm.structure.get_dihedral_angles(molsys, dihedral_quartets=quartet)
    >>> changed = msm.structure.shift_dihedral_angles(molsys, dihedral_quartets=quartet,
    ...                                shifts='.2 radians', pbc=False)
    >>> after = msm.structure.get_dihedral_angles(changed, dihedral_quartets=quartet)
    >>> delta = msm.pyunitwizard.get_value(after - before, to_unit='radians')
    >>> bool(np.allclose(np.arctan2(np.sin(delta), np.cos(delta)), .2))
    True

    .. admonition:: Tutorial

       See :ref:`Tutorial_Shift_dihedral_angles`.

    .. versionchanged:: 0.24.0
       Automatic blocks use the assigned chemical state and reject cyclic axes.

    .. versionadded:: 0.6.0b0
    """

    from molsysmt.basic import get

    from . import get_dihedral_angles, set_dihedral_angles
    from ._dihedral_edits import angular_values, check_angle_shape, quartet_indices

    if engine != "MolSysMT":
        raise NotImplementedMethodError()
    caller = "molsysmt.structure.shift_dihedral_angles"
    shifts_value = angular_values(shifts, "shifts", caller)
    n_atoms, n_structures = get(
        molecular_system,
        structure_indices=structure_indices,
        n_atoms=True,
        n_structures=True,
    )
    dihedral_quartets = quartet_indices(dihedral_quartets, n_atoms, caller)
    check_angle_shape(
        shifts_value, n_structures, len(dihedral_quartets), "shifts", caller
    )
    shifts = puw.quantity(shifts_value, "radians")

    angles = get_dihedral_angles(
        molecular_system,
        dihedral_quartets=dihedral_quartets,
        structure_indices=structure_indices,
        pbc=pbc,
    )
    angles = angles + shifts

    return set_dihedral_angles(
        molecular_system,
        dihedral_quartets=dihedral_quartets,
        angles=angles,
        blocks=blocks,
        structure_indices=structure_indices,
        pbc=pbc,
        in_place=in_place,
        engine=engine,
        chemical_state=chemical_state,
    )
