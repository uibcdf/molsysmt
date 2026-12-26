"""Export one independently decoded AMBER pose on a verified particle axis."""

from hashlib import file_digest
from pathlib import Path

import numpy as np
from depdigest import dep_digest
from smonitor import signal

from molsysmt import pyunitwizard as puw
from molsysmt._private.argdigest import arg_digest
from molsysmt._private.files_and_directories import atomic_new_file
from molsysmt._private.mechanical_identity import coordinates_nm_sha256
from molsysmt._private.smonitor import ArgumentError, StructuralInconsistencyError
from molsysmt._recorda import (
    captures_outputs,
    record_execution,
    record_selection,
    recorded_call,
)

_CALLER = "molsysmt.molecular_mechanics.export_amber_coordinates"
_TOLERANCE_NM = 5.1e-9


def _write_ascii(path, positions):
    if not 1 <= len(positions) <= 999999:
        raise ArgumentError(
            "prepared_model",
            caller=_CALLER,
            message="The particle count must fit the AMBER I6 field.",
        )
    with path.open("w", encoding="ascii", newline="\n") as stream:
        stream.write(f"MolSysMT mapped AMBER coordinates\n{len(positions):6d}\n")
        angstroms = puw.get_value(
            puw.quantity(positions, "nm"), to_unit="angstrom"
        ).ravel()
        for start in range(0, len(angstroms), 6):
            fields = [f"{x:12.7f}" for x in angstroms[start : start + 6]]
            if any(len(field) != 12 for field in fields):
                raise StructuralInconsistencyError(
                    "A coordinate exceeds the AMBER F12.7 field.", caller=_CALLER
                )
            stream.write("".join(fields) + "\n")


@recorded_call(_CALLER, "molecular_mechanics")
@signal(tags=["api", "molecular_mechanics"])
@arg_digest()
@dep_digest("openmm")
def export_amber_coordinates(
    molecular_system,
    prepared_model,
    output_filename,
    *,
    structure_index=0,
    skip_digestion=False,
    return_recorda=False,
):
    """Writing and verifying one AMBER coordinate file in model particle order.

    Parameters
    ----------
    molecular_system : molecular system
        Native MolSys containing the complete nonperiodic carrier and current
        coordinates. Keep the carrier axis even for a partner model.
    prepared_model : dict
        Result of :func:`import_amber_model` for the complex or a partner.
        Its original AMBER topology must remain readable.
    output_filename : str or pathlib.Path
        New .inpcrd file in an existing directory. Existing paths are refused.
    structure_index : int, default=0
        Zero-based position in the carrier within the model's imported scope.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's argument digestion.
    return_recorda : bool, default=False
        Whether to include the Recorda operation view alongside the result.

    Returns
    -------
    dict or tuple
        The output_filename, detached atom_map, independently decoded coordinates
        in nm with shape (1, n_particles, 3) and a JSON report including the
        particle-to-carrier axis, structure, state, digests and maximum absolute
        Cartesian error in nm. With return_recorda, also return the operation view.

    Raises
    ------
    ArgumentError
        If the file, model or structure is outside the supported profile.
    StructuralInconsistencyError
        If the model or its carrier changed, the pose cannot be represented,
        or the readback exceeds 5.1e-9 nm in any coordinate.
    FileExistsError
        If the requested destination already exists.

    Notes
    -----
    AMBER ASCII coordinates use six F12.7 fields per line in angstroms.
    No time, velocities or box are written. MolSysMT reads the staged file
    using OpenMM before publishing it. Use the decoded coordinates for
    comparisons between engines. Coordinate hashes use little-endian float64
    triples in particle order in nm.

    See Also
    --------
    import_amber_model, derive_amber_partner_models

    Examples
    --------
    >>> import molsysmt as msm
    >>> carrier = msm.convert(msm.systems["alanine dipeptide"]["alanine_dipeptide.h5msm"])
    >>> try:
    ...     msm.third_party.openmm.amber.export_amber_coordinates(carrier, {}, "pose.pdb")
    ... except msm.ArgumentError:
    ...     print("An AMBER coordinate destination is required.")
    An AMBER coordinate destination is required.

    .. admonition:: User guide

       See :ref:`Tutorial_Import_Amber_Model` for a mapped export.

    .. versionadded:: Unreleased
    """
    from molsysmt.basic import convert

    from ._amber_parameter_identity import verified_amber_frame

    if not output_filename or Path(output_filename).suffix != ".inpcrd":
        raise ArgumentError(
            "output_filename", caller=_CALLER, message="Supply a new .inpcrd file."
        )
    path = Path(output_filename).absolute()
    model, positions = verified_amber_frame(
        molecular_system, prepared_model, structure_index, caller=_CALLER
    )
    mapping = model["atom_map"]
    source = model["report"]
    axis = mapping["output_to_source_atom_indices"]
    with atomic_new_file(path, suffix=".inpcrd") as stage:
        _write_ascii(stage, positions)
        decoded = convert(stage, to_form="molsysmt.Structures")
        xyz = np.asarray(puw.get_value(decoded.coordinates, to_unit="nm"))
        if (
            xyz.shape != (1, len(axis), 3)
            or not np.isfinite(xyz).all()
            or decoded.velocities is not None
            or decoded.box is not None
        ):
            raise StructuralInconsistencyError(
                "Invalid AMBER coordinate readback.", caller=_CALLER
            )
        error = float(np.max(np.abs(xyz[0] - positions)))
        if error > _TOLERANCE_NM:
            raise StructuralInconsistencyError(
                "AMBER coordinate readback exceeds rounding tolerance.", caller=_CALLER
            )
        with stage.open("rb") as handle:
            digest = file_digest(handle, "sha256").hexdigest()
    report = dict(
        schema="molsysmt.amber_coordinates@1",
        structure_index=int(structure_index),
        chemical_state_index=source["chemical_state_index"],
        n_particles=len(axis),
        format="AMBER ASCII 6F12.7",
        file_unit="angstrom",
        coordinates_unit="nm",
        readback="openmm.AmberInpcrdFile",
        topology_sha256=source["topology_sha256"],
        system_sha256=source["system_sha256"],
        carrier_sha256=source["carrier_sha256"],
        atom_map_sha256=source["atom_map_sha256"],
        input_coordinates_nm_sha256=coordinates_nm_sha256(positions),
        coordinates_nm_sha256=coordinates_nm_sha256(xyz),
        file_sha256=digest,
        max_abs_error_nm=error,
        tolerance_nm=_TOLERANCE_NM,
    )
    if captures_outputs():
        record_selection(
            "amber_coordinates",
            structure_indices=[int(structure_index)],
            atom_indices=axis,
        )
        record_execution("amber_export", **report)
    report["output_to_source_atom_indices"] = axis.tolist()
    return dict(
        output_filename=str(path),
        atom_map=mapping,
        coordinates=puw.quantity(xyz.copy(), "nm"),
        report=report,
    )
