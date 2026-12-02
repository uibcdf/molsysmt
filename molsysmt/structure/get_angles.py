from smonitor import signal

from molsysmt._private.argdigest import arg_digest
from molsysmt.configure import with_configure_overrides


@signal(tags=["api", "structure"])
@arg_digest()
@with_configure_overrides
def get_angles(
    molecular_system,
    triplets,
    structure_indices="all",
    pbc=False,
    use_gpu=None,
    gpu_backend=None,
    skip_digestion=False,
):
    """Computing geometric angles for ordered atom-index triplets.

    Parameters
    ----------
    molecular_system : molecular system
        Any supported form supplying coordinates for the requested atoms.
    triplets : list, tuple or numpy.ndarray
        Source atom indices with shape (n_triplets, 3), or one length-three
        triplet. The middle atom is the vertex. Order and repetitions remain.
    structure_indices : int, list, tuple or numpy.ndarray, default='all'
        Source structure indices, preserving their requested order/repetitions.
    pbc : bool, default=False
        Use minimum-image vectors from the vertex when a box is available.
        Without a stored box, the native calculation is nonperiodic.
    use_gpu : bool or None, default=None
        Override configured GPU dispatch. CPU execution uses the Rust backend.
    gpu_backend : str or None, default=None
        Optional GPU backend selector, or None for the configured backend.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    quantity
        Shape (n_structures, n_triplets) in the active PyUnitWizard angular
        standard. The initial MolSysMT default is radians; an existing
        application policy or enclosing context can choose degrees instead.

    Raises
    ------
    ArgumentError
        If triplets or structure positions contain invalid source indices.
    MemoryBudgetExceededError
        If the numerical budget cannot hold the dense output and a work block.

    Notes
    -----
    These are geometric observations; connectivity or chemical angle assignments
    are not inferred. Zero-length legs can produce undefined native values,
    which are not replaced with zero. The output is resident. Native and H5MSM coordinate
    providers can stream the participating atoms in structure blocks. Set
    ``configure.context(heavy_mode="force", chunk_size=...)`` to bound each
    block. Automatic mode considers both dense output and coordinate workspace.

    Convert explicitly at numerical boundaries, for example
    puw.get_value(angles, to_unit='degrees'). Conversion for display does not
    change the native returned quantity or the application's unit policy.

    See Also
    --------
    get_dihedral_angles
        Compute signed angular observations for ordered atom quartets.
    get_vectors
        Compute directed vectors between endpoints.

    Examples
    --------
    >>> import molsysmt as msm
    >>> from molsysmt import pyunitwizard as puw
    >>> from molsysmt.native import Structures
    >>> molsys = Structures(coordinates=puw.quantity(
    ...     [[[1, 0, 0], [0, 0, 0], [0, 1, 0]]], 'nm'))
    >>> with puw.context(standard_units=['nm', 'ps', 'degrees']):
    ...     angles = msm.structure.get_angles(molsys, [[0, 1, 2]], use_gpu=False)
    ...     puw.get_unit(angles) == puw.unit('degrees')
    True
    >>> round(float(puw.get_value(angles, to_unit='degrees')[0, 0]), 6)
    90.0

    .. admonition:: User guide

       See :ref:`Tutorial_Get_angles` for triplets and structural ensembles.

    .. versionadded:: 1.0.0
    """

    from ._angular_geometry import angular_geometry

    return angular_geometry(
        molecular_system, triplets, structure_indices, pbc, use_gpu, width=3
    )
