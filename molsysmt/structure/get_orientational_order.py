"""Orientational dispersion of mapped directions on a common axis."""

from smonitor import signal

from molsysmt._private.argdigest import arg_digest
from molsysmt._private.smonitor import ArgumentError
from molsysmt._recorda import recorded_call

from ._ensemble_moments import measure

_CALLER = "molsysmt.structure.get_orientational_order"


@signal(tags=["api", "structure"])
@recorded_call(_CALLER, "structure")
@arg_digest()
def get_orientational_order(
    molecular_system,
    selection,
    selection_2=None,
    structure_indices="all",
    *,
    aligned,
    pbc,
    weights=None,
    pairs=True,
    chunk=64,
    syntax="MolSysMT",
    return_recorda=False,
    skip_digestion=False,
):
    """Measuring second-rank order of atom-pair directions across aligned structures.

    Parameters
    ----------
    molecular_system : molecular system
        Coordinate source with ordered structures and a shared atom inventory.
    selection : str, list, tuple or numpy.ndarray
        First atom axis or explicit (first, second) pairs when pairs is true.
    selection_2 : str, list, tuple, numpy.ndarray or None, default=None
        Second atom axis. In Cartesian mode omission uses the first axis again.
    structure_indices : int, list, tuple, numpy.ndarray or str, default='all'
        Source structures in observation order. A repeated index contributes again.
    aligned : bool
        Pass True to confirm a common coordinate reference. No fit is performed.
    pbc : bool
        Apply minimum images using each structure's box. True requires boxes.
    weights : list, tuple, numpy.ndarray or None, default=None
        Finite nonnegative weights in requested structure order. None uses ones.
    pairs : bool, default=True
        Pair the two axes positionally. False forms the Cartesian product in row-major order.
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
        second_moment has shape (n_pairs, 3, 3). order and weight_sums have
        one value per pair. Unsupported sites have NaN tensor and order.

    Notes
    -----
    For unit directions u, Q is the weighted mean of u u^T. The statistic
    is 1.5 times the squared Frobenius norm of Q minus 0.5. Zero length,
    nonfinite endpoints and zero weights are omitted per pair. This static
    statistic supplies no timescale or experimental relaxation estimate.

    See Also
    --------
    molsysmt.structure.get_vectors
        Inspecting the individual directed observations.

    Examples
    --------
    >>> import molsysmt as msm
    >>> source = msm.systems["alanine dipeptide"]["alanine_dipeptide.h5msm"]
    >>> report = msm.structure.get_orientational_order(source, [[0, 1]], aligned=True, pbc=False)
    >>> report["counts"].tolist()
    [1]

    .. admonition:: Tutorial with more examples

       See :ref:`Tutorial_Ensemble_Geometry` for source maps and support.

    .. versionadded:: 1.0.0
    """
    if aligned is not True:
        raise ArgumentError(
            "aligned",
            caller=_CALLER,
            message="Align the structures first and confirm the common reference.",
        )
    from molsysmt import _ackredit
    from molsysmt._private.scientific_citations import ARTICLES

    result = measure(
        molecular_system,
        selection,
        selection_2,
        structure_indices,
        pairs,
        pbc,
        chunk,
        syntax,
        _CALLER,
        orient=True,
        weights=weights,
    )

    item = dict(
        type="article",
        id="doi:10.1021/ja00381a009",
        url="https://doi.org/10.1021/ja00381a009",
        **ARTICLES["lipari_szabo_1982"],
    )
    if result["counts"].any():
        with _ackredit.scope(_CALLER) as provider:
            _ackredit.credit(provider, [item], _CALLER)
    result["reference_doi"] = item["doi"]
    return result
