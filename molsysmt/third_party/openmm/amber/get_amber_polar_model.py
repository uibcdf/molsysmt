"""Isolate the polar contribution of an imported OBC2/ACE model."""

from copy import deepcopy

from depdigest import dep_digest

from molsysmt._private.argdigest import arg_digest
from molsysmt._private.argdigest.amber_inheritance import DIGEST_OPTIONS
from molsysmt._private.smonitor import ArgumentError
from molsysmt._recorda import captures_outputs, record_execution, recorded_call

_CALLER = "molsysmt.molecular_mechanics.get_amber_polar_model"


@recorded_call(_CALLER, "molecular_mechanics")
@arg_digest(**DIGEST_OPTIONS)
@dep_digest("openmm")
@dep_digest("parmed")
def get_amber_polar_model(
    reference_model, *, skip_digestion=False, return_recorda=False
):
    """Isolating polar OBC2 in an independent mapped AMBER model.

    Parameters
    ----------
    reference_model : dict
        OBC2/ACE result of import_amber_model for a complex or a partner.
        Keep the original .prmtop file available for verification.
    skip_digestion : bool, default=False
        Whether to skip argument digestion.
    return_recorda : bool, default=False
        Whether to return the Recorda operation view alongside the model.

    Returns
    -------
    dict or tuple
        Independent OpenMM ``system``, ``atom_map``, ``source_filename`` and
        ``report`` under molsysmt.amber_obc2_polar_model@1. The report gives
        the original and polar System digests and the unchanged GB force
        group. With return_recorda, also return the operation view.

    Raises
    ------
    ArgumentError
        If the reference is outside the supported OBC2/ACE profile.
    StructuralInconsistencyError
        If the file, System, map or effective parameters changed.

    Notes
    -----
    Only the surface coefficient is set to zero in kJ/(mol nm²). The
    reported ``gbsa_group`` then gives polar GB. Subtract its energy from
    the original GBSA group at the same mapped coordinates to obtain ACE.
    The total potential still includes the molecular mechanics terms.

    See Also
    --------
    import_amber_model, compare_amber_parameter_inheritance

    Examples
    --------
    >>> import molsysmt as msm
    >>> try:
    ...     msm.third_party.openmm.amber.get_amber_polar_model({})
    ... except msm.ArgumentError:
    ...     print('Supply a mapped OBC2/ACE model.')
    Supply a mapped OBC2/ACE model.

    .. admonition:: User guide

       See :ref:`Tutorial_Import_Amber_Model` for the force groups.

    .. versionadded:: Unreleased
    """
    import openmm
    from openmm import unit

    from molsysmt.third_party.openmm._system_identity import system_sha256

    from ._amber_parameter_inheritance import (
        POLAR_PROFILE,
        PROFILE,
        _validate_solvent,
        read_model,
    )

    source, report, _, _ = read_model(reference_model, "reference_model")
    if report["schema"] != PROFILE:
        raise ArgumentError(
            "reference_model",
            caller=_CALLER,
            message="Supply the original OBC2/ACE model.",
        )
    polar = openmm.XmlSerializer.clone(source)
    gb = polar.getForce(report["gbsa_group"])
    gb.setSurfaceAreaEnergy(0 * unit.kilojoule_per_mole / unit.nanometer**2)
    result = deepcopy(report)
    result.update(
        schema=POLAR_PROFILE,
        source_system_sha256=report["system_sha256"],
        system_sha256=system_sha256(polar),
    )
    result["effective"].update(
        surface_model=None, surface_area_energy_kj_per_mol_nm2=0.0
    )
    _validate_solvent(polar, result)
    if captures_outputs():
        record_execution(
            "amber_polar_model",
            method="OpenMM GBSAOBCForce",
            surface_model=None,
            surface_area_energy_kj_per_mol_nm2=0.0,
            **{
                key: result[key]
                for key in (
                    "schema",
                    "software",
                    "carrier_sha256",
                    "topology_sha256",
                    "source_system_sha256",
                    "system_sha256",
                    "atom_map_sha256",
                    "chemical_state_index",
                    "structure_indices",
                    "gbsa_group",
                )
            },
        )
    return dict(
        system=polar,
        atom_map=deepcopy(reference_model["atom_map"]),
        source_filename=reference_model["source_filename"],
        report=result,
    )
