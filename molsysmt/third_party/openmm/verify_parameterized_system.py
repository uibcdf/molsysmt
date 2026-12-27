"""Check a mapped parameterization against its construction evidence."""

from depdigest import dep_digest

from molsysmt._private.argdigest import arg_digest
from molsysmt._private.smonitor import ArgumentError
from molsysmt._recorda import record_execution, recorded_call

from ._parameterized_identity import compare_parameterization

_CALLER = "molsysmt.third_party.openmm.verify_parameterized_system"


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
        SHA-256 digests, and changed fields. Only 'verified' establishes agreement
        for the model inputs and export. The separate 'stored_parameters'
        comparison gives the construction and current digests of unused native
        atom and particle data and a 'changed' flag, or None without evidence.
        With return_recorda, the second tuple item is the operation view.

    Raises
    ------
    ArgumentError
        If the source is not a native MolSys or the model is not a dictionary.

    Notes
    -----
    Chemistry covers the prepared inventory, selected state assignments and
    bonds independently of geometry. Changes to stored working parameters
    alone leave a model constructed from force-field templates valid. A
    change to a chemical formal charge or to the System itself fails the
    construction check. Coordinate digests use little-endian float64 nm in
    source and particle order. Comparison
    is exact after unit conversion. The complete immediate map, exported topology,
    selected scope, recipe and serialized System have separate digests.
    For a CHARMM force switch, editing the recorded interval changes the
    recipe digest. Editing either force expression changes the System digest.
    The optional upstream source_atom_map lies outside this verification.
    get_particle_parameters checks its correspondence separately when
    supplied with a reference_molecular_system.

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
    report = compare_parameterization(molecular_system, prepared_model)
    record_execution("parameterization_verification", **report)
    return report
