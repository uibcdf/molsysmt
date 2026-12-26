import numpy as np
from smonitor import signal

from molsysmt._private.argdigest import arg_digest


@signal(tags=["api", "structure"])
@arg_digest()
def get_dihedral_angles(
    molecular_system,
    selection="all",
    dihedral_quartets=None,
    structure_indices="all",
    syntax="MolSysMT",
    pbc=False,
    use_gpu=None,
    **kwargs,
):
    """
    Computing dihedral angles for atom quartets over one or more structures.

    Two usage modes are available:

    * **Explicit quartets** — provide ``dihedral_quartets`` as an array of shape
      ``(n_quartets, 4)`` containing the atom indices that define each dihedral.
    * **Named backbone/side-chain dihedrals** — omit ``dihedral_quartets`` and pass
      keyword arguments such as ``phi=True``, ``psi=True``, ``omega=True``,
      ``chi1=True``, etc.  The required quartets are then obtained from
      ``molsysmt.chemical_states.get_dihedral_quartets`` for the atoms in ``selection``.
      When more than one named type is requested the function returns a list of
      arrays, one per type.

    Angles are computed in the minimum-image convention when ``pbc=True`` and the
    system has a periodic box. Results follow the active PyUnitWizard standard-angle
    policy, including any enclosing ``puw.context``. They are not fixed to degrees.


    Parameters
    ----------
    molecular_system : molecular system
        Molecular system in any supported MolSysMT format.
    selection : str, list, tuple, or numpy.ndarray, default='all'
        Selection string or boolean/integer array specifying elements.
    dihedral_quartets : list, tuple, numpy.ndarray, or None, default=None
        Zero-based atom-index quartets defining the dihedral angles.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Structure indices (0-based) to include or process.
    syntax : str, default='MolSysMT'
        Selection syntax used to evaluate `selection` (e.g., 'MolSysMT', 'MDTraj').
    pbc : bool, default=False
        Whether to take periodic boundary conditions into account.
    use_gpu : bool, default=None
        Whether to perform computation using GPU acceleration.

    Returns
    -------
    quantity or list of quantity
        PyUnitWizard angle quantity of shape ``(n_structures, n_quartets)`` in the
        active PyUnitWizard standard-angle unit. When more than one named dihedral type is
        requested, a list of such quantities is returned — one per type, in the
        order the kwargs were provided.


    Notes
    -----
    Explicit quartets can stream native and H5MSM coordinates in structure
    blocks with ``configure.context(heavy_mode="force", chunk_size=...)``.
    The dense output and the coordinate workspace share the numerical budget.
    Named requests first resolve quartets using topology and chemical states.

    MolSysMT's initial angle policy is radians, but an existing application or
    user policy takes precedence. For a numerical consumer requiring a specific
    unit, extract values explicitly, for example
    ``puw.get_value(angles, to_unit="radians")``. Use ``puw.convert`` instead
    when the converted result should retain its physical units.

    Examples
    --------
    >>> import numpy as np
    >>> import molsysmt as msm
    >>> from molsysmt import pyunitwizard as puw
    >>> molsys = msm.convert(msm.systems['Met-enkephalin']['met_enkephalin.h5msm'])
    >>> with puw.context(standard_units=['nm', 'ps', 'radians']):
    ...     angles = msm.structure.get_dihedral_angles(molsys, phi=True, use_gpu=False)
    ...     puw.get_unit(angles) == puw.unit('radians')
    True
    >>> with puw.context(standard_units=['pm', 'fs', 'degrees']):
    ...     angles = msm.structure.get_dihedral_angles(molsys, phi=True, use_gpu=False)
    ...     puw.get_unit(angles) == puw.unit('degrees')
    True
    >>> np.allclose(np.abs(puw.get_value(angles, to_unit='radians')), np.pi)
    True

    .. admonition:: Tutorial

       See :ref:`Tutorial_Get_dihedral_angles` for explicit quartets, named
       dihedrals and ensemble plots with explicitly converted angular units.

    .. versionadded:: 1.0.0
    """

    # phi, psi, omega, chi1, chi2, chi3, chi4, chi5

    angles_split = None

    if dihedral_quartets is None:
        from molsysmt.chemical_states import get_dihedral_quartets

        dihedral_quartets = []
        angles_split = []
        for key in kwargs.keys():
            if kwargs[key]:
                aux_dihedral_quartets = get_dihedral_quartets(
                    molecular_system, selection=selection, syntax=syntax, **{key: True}
                )
                dihedral_quartets.append(aux_dihedral_quartets)
                angles_split.append(len(aux_dihedral_quartets))
        dihedral_quartets = np.concatenate(dihedral_quartets)

    from ._angular_geometry import angular_geometry

    angles = angular_geometry(
        molecular_system, dihedral_quartets, structure_indices, pbc, use_gpu, width=4
    )

    if angles_split is None:
        output = angles
    elif len(angles_split) == 1:
        output = angles
    else:
        output = []
        ii = 0
        for jj in angles_split:
            output.append(angles[:, ii : ii + jj])
            ii += jj

    del angles

    return output
