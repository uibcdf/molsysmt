"""Check a mapped parameterization against its construction evidence."""

from re import fullmatch

from depdigest import dep_digest

from molsysmt._private.argdigest import arg_digest
from molsysmt._private.smonitor import ArgumentError, StructuralInconsistencyError
from molsysmt._recorda import record_execution, recorded_call

from ._parameterized_identity import DIGESTS, SCHEMA, fingerprint

_CALLER = "molsysmt.third_party.openmm.verify_parameterized_system"


def _finish(report, status, reason=None):
    report.update(status=status, reason=reason)
    record_execution("parameterization_verification", **report)
    return report


@recorded_call(_CALLER, "molecular_mechanics")
@arg_digest()
@dep_digest("openmm")
def verify_parameterized_system(
    molecular_system, prepared_model, *, return_recorda=False, skip_digestion=False
):
    """Verifying a mapped OpenMM model against its prepared source and construction digests.

    Parameters
    ----------
    molecular_system : molsysmt.MolSys
        Native source on the exact prepared atom axis supplied to the builder.
    prepared_model : dict
        Complete result of build_parameterized_system with construction evidence.
    return_recorda : bool, default=False
        Return the ordinary report and its Recorda operation view.
    skip_digestion : bool, default=False
        Skip argument digestion only for inputs already satisfying this contract.

    Returns
    -------
    dict or tuple
        JSON-compatible report with status 'verified', 'mismatch' or 'unevaluated',
        reason, selected structure and chemical state, expected and observed
        SHA-256 digests, and changed fields. Only 'verified' establishes agreement.
        With return_recorda, the second tuple item is the operation view.

    Raises
    ------
    ArgumentError
        If the source is not a native MolSys or the model is not a dictionary.

    Notes
    -----
    Chemistry covers the prepared inventory, selected assignments, bonds and
    stored per-atom force-field columns independently of geometry. Coordinate
    digests use little-endian float64 nm in source and particle order. Comparison
    is exact after unit conversion. The complete immediate map, exported topology,
    selected scope, recipe and serialized System have separate digests.
    The optional upstream source_atom_map lies outside this verification.

    The construction record must come from a trusted builder. These checks detect
    changes against that record. They cannot authenticate a replaced record or
    certify force-field suitability. Verification creates no Context.

    See Also
    --------
    molsysmt.third_party.openmm.build_parameterized_system
    molsysmt.molecular_mechanics.get_non_bonded_partition_energies

    Examples
    --------
    >>> import molsysmt as msm
    >>> source = msm.build.build_peptide("AceAlaNme")
    >>> model = msm.third_party.openmm.build_parameterized_system(source, {})
    >>> msm.third_party.openmm.verify_parameterized_system(source, model)["status"]
    'verified'

    .. admonition:: User guide

       See :ref:`Tutorial_Verify_parameterized_system` for replica checks.

    .. versionadded:: Unreleased
    """
    from molsysmt.native import MolSys

    if not isinstance(molecular_system, MolSys):
        raise ArgumentError("molecular_system", caller=_CALLER)
    if not isinstance(prepared_model, dict):
        raise ArgumentError("prepared_model", caller=_CALLER)
    report = dict(
        schema="molsysmt.openmm_parameterization_verification@1",
        structure_index=None,
        chemical_state_index=None,
        expected=None,
        observed=None,
        changed_fields=[],
    )
    metadata = prepared_model.get("report")
    if not isinstance(metadata, dict):
        return _finish(report, "unevaluated", "missing_report")
    for field in ("structure_index", "chemical_state_index"):
        if type(metadata.get(field)) is int and metadata[field] >= 0:
            report[field] = metadata[field]
    identity = metadata.get("identity")
    if identity is None:
        return _finish(report, "unevaluated", "missing_identity")
    if (
        not isinstance(identity, dict)
        or type(identity.get("schema")) is not str
        or identity["schema"] != SCHEMA
        or any(
            type(identity.get(k)) is not str
            or fullmatch("[0-9a-f]{64}", identity[k]) is None
            for k in DIGESTS
        )
    ):
        return _finish(report, "unevaluated", "invalid_identity")
    report["expected"] = {k: identity[k] for k in DIGESTS}
    try:
        observed = fingerprint(molecular_system, prepared_model)
    except (
        ArgumentError,
        StructuralInconsistencyError,
        IndexError,
        KeyError,
        TypeError,
        ValueError,
        AttributeError,
        OverflowError,
    ):
        return _finish(report, "unevaluated", "invalid_source_or_model")
    report["observed"] = observed
    changed = [k for k in DIGESTS if identity[k] != observed[k]]
    report["changed_fields"] = changed
    if changed:
        return _finish(
            report, "mismatch", "changed_" + changed[0].removesuffix("_sha256")
        )
    return _finish(report, "verified")
