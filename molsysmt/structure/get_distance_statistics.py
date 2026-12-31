"""Distance moments on explicit source axes."""

from smonitor import signal

from molsysmt._private.argdigest import arg_digest
from molsysmt._recorda import recorded_call

from ._ensemble_moments import measure

_CALLER = "molsysmt.structure.get_distance_statistics"


@signal(tags=["api", "structure"])
@recorded_call(_CALLER, "structure")
@arg_digest()
def get_distance_statistics(
    molecular_system,
    selection="all",
    selection_2=None,
    structure_indices="all",
    *,
    pairs=False,
    pbc=True,
    chunk=64,
    syntax="MolSysMT",
    return_recorda=False,
    skip_digestion=False,
):
    """Reducing mapped distances to population moments in bounded blocks.

    Parameters
    ----------
    molecular_system : molecular system
        Coordinate source with ordered structures and a shared atom inventory.
    selection : str, list, tuple or numpy.ndarray, default='all'
        First atom axis or explicit (first, second) pairs when pairs is true.
    selection_2 : str, list, tuple, numpy.ndarray or None, default=None
        Second atom axis. In Cartesian mode omission uses the first axis again.
    structure_indices : int, list, tuple, numpy.ndarray or str, default='all'
        Source structures in observation order. A repeated index contributes again.
    pairs : bool, default=False
        Pair the two axes positionally. False forms the Cartesian product in row-major order.
    pbc : bool, default=True
        Apply minimum images when the system supplies periodic boxes.
    chunk : int, default=64
        Maximum number of structures per numerical block.
    syntax : str, default='MolSysMT'
        Selection language used for the atom axes.
    return_recorda : bool, default=False
        Return the report and its Recorda operation view.
    skip_digestion : bool, default=False
        Skip argument digestion for already validated inputs.

    Returns
    -------
    dict
        Source atom_pairs, structure_indices, effective pbc and per-pair counts.
        mean and variance are length and squared-length quantities in the
        configured units. Zero counts give NaN and singleton variance is zero.

    Notes
    -----
    Nonfinite endpoints are omitted pair by pair. Each variance divides
    the centered sum of squares by that pair's finite count (ddof=0).

    See Also
    --------
    molsysmt.structure.get_vectors
        Inspecting the individual directed observations.

    Examples
    --------
    >>> import molsysmt as msm
    >>> source = msm.systems["alanine dipeptide"]["alanine_dipeptide.h5msm"]
    >>> report = msm.structure.get_distance_statistics(source, [[0, 1]], pairs=True, pbc=False)
    >>> report["counts"].tolist()
    [1]

    .. admonition:: Tutorial with more examples

       See :ref:`Tutorial_Ensemble_Geometry` for source maps and support.

    .. versionadded:: 1.0.0
    """
    return measure(
        molecular_system,
        selection,
        selection_2,
        structure_indices,
        pairs,
        pbc,
        chunk,
        syntax,
        _CALLER,
    )
