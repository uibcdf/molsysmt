"""Build an explicit periodic model from a verified dry AMBER import."""

from depdigest import dep_digest
from smonitor import signal

from molsysmt._private.argdigest import arg_digest
from molsysmt._private.argdigest.amber_solvation import DIGEST_OPTIONS
from molsysmt._private.smonitor import ArgumentError, StructuralInconsistencyError
from molsysmt._recorda import captures_outputs, record_execution, recorded_call

from ._amber_parameter_identity import amber_rejection
from ._amber_solvation import length_nm, materialize, place, pose

_CALLER = "molsysmt.molecular_mechanics.build_solvated_amber_model"


@recorded_call(_CALLER, "molecular_mechanics", rejection=amber_rejection)
@signal(tags=["api", "molecular_mechanics"])
@arg_digest(**DIGEST_OPTIONS)
@dep_digest("openmm")
def build_solvated_amber_model(
    molecular_system,
    prepared_model,
    *,
    random_seed,
    structure_index=0,
    clearance="1.2 nm",
    n_anions="neutralize",
    cutoff_distance="1 nm",
    skip_digestion=False,
    return_recorda=False,
):
    """Building a periodic PME model from a complete dry AMBER complex.

    Parameters
    ----------
    molecular_system : molsysmt.MolSys
        Dry carrier in its original order with one chemical state and no ions.
    prepared_model : dict
        Complete result of import_amber_model with a readable source topology.
    random_seed : int
        Nonnegative seed for the native water replacement operation.
    structure_index : int, default=0
        Zero-based carrier structure within the imported scope.
    clearance : quantity, default='1.2 nm'
        Positive margin on each side of the largest solute extent.
    n_anions : int or str, default='neutralize'
        Chloride count. The default uses the compiled solute charge.
        The final absolute charge must be at most 3e-6 elementary charges.
    cutoff_distance : quantity, default='1 nm'
        Real-space PME cutoff strictly below half the cubic box length.
    skip_digestion : bool, default=False
        Skip argument validation for previously validated inputs.
    return_recorda : bool, default=False
        Also return the operation record with construction evidence.

    Returns
    -------
    dict or tuple
        New molecular_system in particle order, its coordinates in nm with
        shape (1, n_particles, 3), an OpenMM system, carrier-to-particle
        atom_map and JSON report. Generated particles map back to -1.
        With return_recorda, also return the Recorda operation view.

    Raises
    ------
    ArgumentError
        For incompatible models, unsupported parameters or invalid options.
    StructuralInconsistencyError
        If identity, geometry, force terms or effective composition disagree.

    Notes
    -----
    This experimental profile uses rigid TIP3P, Joung–Cheatham chloride,
    HBonds and no extra salt. No integrator, barostat or Context is created.
    A fresh dry import checks the ordinary Lennard-Jones coefficients.
    Custom tables are unsupported. The original topology must remain
    readable and unchanged through the second read for constrained solute
    compilation.
    Subtract report['translation_nm'] from the mapped solute to restore
    source positions. Check the initial model before changing its coordinates.

    See Also
    --------
    import_amber_model, verify_solvated_amber_model

    Examples
    --------
    >>> import molsysmt as msm
    >>> molsys = msm.systems['alanine dipeptide']['alanine_dipeptide.h5msm']
    >>> try:
    ...     msm.third_party.openmm.amber.build_solvated_amber_model(molsys, {}, random_seed=0)
    ... except msm.ArgumentError:
    ...     print("A complete dry import is required.")
    A complete dry import is required.

    .. admonition:: User guide

       See :ref:`Tutorial_Build_Solvated_Amber_Model` for the mapping contract.

    .. versionadded:: Unreleased
    """
    from molsysmt._private.scientific_attribution import credit_executed_software

    if isinstance(structure_index, bool):
        raise ArgumentError("structure_index", caller=_CALLER)
    index = int(structure_index)
    margin = length_nm(clearance, "clearance", _CALLER)
    cutoff = length_nm(cutoff_distance, "cutoff_distance", _CALLER)
    request = dict(
        structure_index=index,
        clearance_nm=margin,
        cutoff_nm=cutoff,
        n_anions=n_anions,
        random_seed=random_seed,
        engine="MolSysMT",
        box_shape="cubic",
    )
    record_execution("solvation_request", **request)
    try:
        initial = pose(
            molecular_system, prepared_model, index, margin, cutoff, n_anions, _CALLER
        )
        wet = place(
            molecular_system, initial[0], index, margin, initial[2], random_seed
        )
        result = materialize(molecular_system, wet, initial, request, _CALLER)
    except (ArgumentError, StructuralInconsistencyError) as error:
        # A failed call publishes only its rejection, never pending success outputs.
        if captures_outputs() and (facts := amber_rejection(error)) is not None:
            error.extra["amber_rejection"] = dict(facts, request=request)
        raise
    report = result["report"]
    credit_executed_software(
        "openmm",
        report["software"]["openmm"],
        _CALLER,
        parameter_file_sha256=report["effective"]["parameter_file_sha256"],
    )
    record_execution("solvated_amber_model", **report)
    return result
