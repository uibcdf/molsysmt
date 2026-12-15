"""Reading a local full-chain prediction bundle."""

from collections import Counter

from smonitor import signal

from molsysmt._private.argdigest import arg_digest
from molsysmt._private.smonitor import FormatError
from molsysmt._recorda import captures_outputs, record_execution, recorded_call

_CALLER = "molsysmt.build.load_structure_prediction"


@recorded_call(_CALLER, "molecular_preparation")
@signal(tags=["api", "build", "read"])
@arg_digest()
def load_structure_prediction(
    manifest,
    *,
    manifest_sha256=None,
    return_report=False,
    return_recorda=False,
    skip_digestion=False,
):
    """Reopening and checking an archived single-chain structure prediction.

    Parameters
    ----------
    manifest : str or pathlib.Path
        Local path to a molsysmt.structure_prediction@1 manifest.
    manifest_sha256 : str or None, default=None
        Independently retained SHA-256 of the exact manifest bytes. Without
        this digest the reader checks internal agreement only.
    return_report : bool, default=False
        Include all requested slots, including failed and unusable predictions.
    return_recorda : bool, default=False
        Return the result together with its Recorda operation record.
    skip_digestion : bool, default=False
        Skip argument digestion for already validated inputs.

    Returns
    -------
    dict or tuple
        Manifest path and digest, valid native candidates and their matching
        confidence records. Use the report's output_index to address both
        collections. A requested Recorda record is returned as the second item.

    Raises
    ------
    FormatError
        If evidence is corrupt, or no valid candidate exists and no report
        was requested.

    Notes
    -----
    This experimental reader supports archived Boltz-2 single proteins.
    Token pLDDT and model pTM use the unit interval. PAE is in angstroms,
    with alignment tokens on rows and evaluated tokens on columns.
    No inference, coordinate repair or network acquisition is performed.

    See Also
    --------
    molsysmt.build.get_residue_chemical_coverage : Check native atom coverage.

    Examples
    --------
    An independently stored digest protects the exact manifest bytes. This
    example substitutes an empty object and checks that the reader rejects it
    before trying to open any candidate.

    >>> from pathlib import Path
    >>> from tempfile import TemporaryDirectory
    >>> from smonitor.integrations.diagnostic import FormatError
    >>> import molsysmt as msm
    >>> with TemporaryDirectory() as folder:
    ...     path = Path(folder) / "manifest.json"
    ...     _ = path.write_bytes(b"{}")
    ...     try:
    ...         msm.build.load_structure_prediction(path, manifest_sha256="0" * 64)
    ...     except FormatError as error:
    ...         print("manifest_sha256_mismatch" in str(error))
    True

    .. admonition:: User guide

       See :ref:`Tutorial_Load_structure_prediction` for the archive procedure.

    .. versionadded:: 1.0.0
    """
    from ._prediction_archive import _ERROR_TYPES, reopen

    try:
        result = reopen(manifest, manifest_sha256)
    except _ERROR_TYPES as exc:
        raise FormatError(
            reason=f"Cannot verify prediction archive: {exc}", caller=_CALLER
        ) from exc
    report = result["report"]
    rows = report["candidates"]
    if captures_outputs():
        record_execution(
            "structure_prediction",
            mode="offline_read",
            engine=report["engine"],
            schema=report["schema"],
            manifest_sha256=result["manifest_sha256"],
            externally_pinned=manifest_sha256 is not None,
            sequence_sha256=report["sequence_sha256"],
            n_requested=len(rows),
            counts=dict(Counter(row["status"] for row in rows)),
            reasons=dict(
                Counter(
                    reason for row in rows for reason in row["reasons"]
                ).most_common(16)
            ),
        )
    if not return_report:
        if not result["candidates"]:
            raise FormatError(
                reason=f"No valid prediction in {manifest}. Request return_report=True.",
                caller=_CALLER,
            )
        del result["report"]
    return result
