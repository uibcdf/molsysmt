"""Verify a periodic initial model against the original dry AMBER inputs."""

from json import dumps

import numpy as np
from depdigest import dep_digest
from smonitor import signal

from molsysmt import pyunitwizard as puw
from molsysmt._private.argdigest import arg_digest
from molsysmt._private.argdigest.amber_solvation import DIGEST_OPTIONS
from molsysmt._private.atom_maps import map_sha256
from molsysmt._private.smonitor import ArgumentError, StructuralInconsistencyError
from molsysmt._recorda import record_execution, recorded_call

from ._amber_parameter_identity import amber_rejection
from ._amber_solvation import SCHEMA, materialize, pose

_CALLER = "molsysmt.molecular_mechanics.verify_solvated_amber_model"


def _finish(status, reason, **facts):
    result = dict(
        schema="molsysmt.solvated_amber_verification@1",
        status=status,
        reason=reason,
        **facts,
    )
    record_execution("solvated_amber_verification", **result)
    return result


@recorded_call(_CALLER, "molecular_mechanics")
@signal(tags=["api", "molecular_mechanics"])
@arg_digest(**DIGEST_OPTIONS)
@dep_digest("openmm")
def verify_solvated_amber_model(
    molecular_system,
    prepared_model,
    solvated_model,
    *,
    skip_digestion=False,
    return_recorda=False,
):
    """Verifying a solvated initial configuration against the dry AMBER import.

    Parameters
    ----------
    molecular_system : molsysmt.MolSys
        Original dry carrier with the coordinates supplied at construction.
    prepared_model : dict
        Complete dry import with its original AMBER file available.
    solvated_model : dict
        Unmodified result of build_solvated_amber_model.
    skip_digestion : bool, default=False
        Skip argument validation for previously validated inputs.
    return_recorda : bool, default=False
        Also return the Recorda operation view.

    Returns
    -------
    dict or tuple
        JSON report with status 'verified', 'mismatch' or 'unevaluated',
        reason and the verified identities when available. With return_recorda,
        also return the operation view.

    Raises
    ------
    ArgumentError
        If the supplied arguments do not meet the public input contract.

    Notes
    -----
    Verifies an initial configuration against a trusted construction record.
    Recompiles the expected forces without running dynamics or repeating
    solvent placement. The original record must be protected separately.
    A mismatch can identify lost AMBER coefficients, an unsupported
    tabulated potential or a changed or unavailable topology. Inspect
    the reported reason and available topology digests.

    See Also
    --------
    build_solvated_amber_model, import_amber_model

    Examples
    --------
    >>> import molsysmt as msm
    >>> molsys = msm.systems['alanine dipeptide']['alanine_dipeptide.h5msm']
    >>> try:
    ...     msm.third_party.openmm.amber.verify_solvated_amber_model(molsys, {}, {})
    ... except msm.ArgumentError:
    ...     print("A complete dry import is required.")
    A complete dry import is required.

    .. admonition:: User guide

       See :ref:`Tutorial_Verify_Solvated_Amber_Model` for the verification example.

    .. versionadded:: Unreleased
    """
    from openmm import System

    from molsysmt.element.atom import compose_atom_maps
    from molsysmt.third_party.openmm._system_identity import system_sha256

    report = solvated_model.get("report")
    if not isinstance(report, dict) or report.get("schema") != SCHEMA:
        return _finish("unevaluated", "missing_report")
    try:
        req = report["request"]
        index = req["structure_index"]
        if (
            type(index) is not int
            or type(req["random_seed"]) is not int
            or req["random_seed"] < 0
            or req["box_shape"] != "cubic"
            or req["engine"] != "MolSysMT"
            or any(
                type(req[k]) is not float or not np.isfinite(req[k]) or req[k] <= 0
                for k in ("clearance_nm", "cutoff_nm")
            )
            or (
                req["n_anions"] != "neutralize"
                and (type(req["n_anions"]) is not int or req["n_anions"] < 0)
            )
        ):
            return _finish("mismatch", "invalid_request")
        initial = pose(
            molecular_system,
            prepared_model,
            index,
            req["clearance_nm"],
            req["cutoff_nm"],
            req["n_anions"],
            _CALLER,
        )
        wet = solvated_model["molecular_system"]
        supplied = solvated_model["atom_map"]
        mapping = compose_atom_maps([supplied])
        if map_sha256(mapping) != report["atom_map_sha256"] or any(
            not np.array_equal(supplied.get(key), mapping[key])
            for key in (
                "source_to_output_atom_indices",
                "output_to_source_atom_indices",
                "generated_output_atom_indices",
                "source_atom_status",
            )
        ):
            return _finish("mismatch", "changed_atom_map")
        system = solvated_model["system"]
        if (
            not isinstance(system, System)
            or system_sha256(system) != report["system_sha256"]
        ):
            return _finish("mismatch", "changed_system")
        if wet.structures.box is None:
            return _finish("mismatch", "missing_box")
        if (
            solvated_model.get("coordinates") is None
            or wet.structures.coordinates is None
        ):
            return _finish("mismatch", "missing_coordinates")
        if not np.array_equal(
            puw.get_value(solvated_model["coordinates"], to_unit="nm"),
            puw.get_value(wet.structures.coordinates, to_unit="nm"),
        ):
            return _finish("mismatch", "changed_coordinates")
        expected = materialize(molecular_system, wet, initial, req, _CALLER)["report"]
        changes = sorted(
            k
            for k in set(expected) | set(report)
            if k not in expected
            or k not in report
            or dumps(expected[k], sort_keys=True, allow_nan=False)
            != dumps(report[k], sort_keys=True, allow_nan=False)
        )
        if changes:
            return _finish("mismatch", "changed_evidence", changed_fields=changes)
    except (
        ArgumentError,
        StructuralInconsistencyError,
        IndexError,
        KeyError,
        TypeError,
        ValueError,
        AttributeError,
        OSError,
        OverflowError,
    ) as error:
        rejection = amber_rejection(error)
        if rejection is not None:
            return _finish("mismatch", **rejection)
        return _finish("mismatch", "invalid_model", detail=str(error)[:512])
    return _finish(
        "verified", None, **{k: v for k, v in expected.items() if k != "schema"}
    )
