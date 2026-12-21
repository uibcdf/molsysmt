"""Import an explicit portable particle table from the compiled TPX topology."""

from hashlib import file_digest
from pathlib import Path

import numpy as np

from molsysmt import pyunitwizard as puw
from molsysmt._private.argdigest import arg_digest
from molsysmt._private.atom_maps import map_sha256
from molsysmt._private.smonitor import ArgumentError, StructuralInconsistencyError
from molsysmt._recorda import record_execution, record_selection, recorded_call
from molsysmt.native import _particle_parameters
from molsysmt.native._bonded_terms import FAMILIES
from molsysmt.native.tpr_file_handler import (
    TprFileHandler,
    _native_molsys,
    source_stamp,
)

_CALLER = "molsysmt.third_party.gromacs.import_tpr_parameters"


def _columns(data, units):
    return {
        name: puw.quantity(data[:, column], unit)
        for column, (name, unit) in enumerate(units.items())
    }


def _particle_table(compiled, indices):
    table = {
        "atom_to_particle": indices,
        **_columns(
            compiled["particles"],
            dict(mass="Da", charge="elementary_charge", sigma="nm", epsilon="kJ/mol"),
        ),
        "combining_rule": "lorentz-berthelot",
        "distance_constraints": {
            "particle_indices": compiled["constraints"]["indices"],
            "distance": puw.quantity(compiled["constraints"]["values"][:, 0], "nm"),
        },
        "virtual_sites": [],
    }
    exclusions = compiled["exceptions"]
    table["exceptions"] = {
        "particle_pairs": exclusions["indices"],
        **_columns(
            exclusions["values"],
            dict(charge_product="elementary_charge**2", sigma="nm", epsilon="kJ/mol"),
        ),
    }
    for name, key in (
        ("harmonic_bonds", "bonds"),
        ("harmonic_angles", "angles"),
        ("periodic_torsions", "torsions"),
    ):
        terms = compiled[key]
        table[name] = {
            "particle_indices": terms["indices"],
            "pbc": False,
            **_columns(terms["values"], FAMILIES[name][1]),
        }
    table["periodic_torsions"].update(
        periodicity=compiled["periodicity"],
        kind=np.where(compiled["improper"], "improper", "proper"),
    )
    return table


def _rejection(error):
    if isinstance(error, NotImplementedError):
        return {"reason": "unsupported_compiled_profile"}
    if isinstance(error, OSError):
        return {"reason": "tpr_read_failed"}
    if isinstance(error, ArgumentError):
        return {"reason": "invalid_input", "argument": error.extra.get("argument")}


@recorded_call(_CALLER, "molecular_mechanics", rejection=_rejection)
@arg_digest()
def import_tpr_parameters(filename, *, return_recorda=False, skip_digestion=False):
    """Importing a compiled GROMACS particle table into a native MolSys.

    Parameters
    ----------
    filename : str or pathlib.Path
        A release-tagged TPR in a supported TPX version.
    return_recorda : bool, default=False
        Return the result together with its Recorda operation view.
    skip_digestion : bool, default=False
        Skip argument digestion for already validated arguments.

    Returns
    -------
    dict or tuple
        A result containing molecular_system, the bidirectional atom_map and
        a report. The molecular system carries the compiled particle table as
        working parameters. With return_recorda, the second item is the
        operation view.

    Raises
    ------
    NotImplementedError
        If the compiled terms extend outside the supported profile.
    OSError
        If the file is missing, malformed or uses an unrecognized TPX version.

    Notes
    -----
    This experimental operation reads one massive atom per particle in the
    compiled molecule occurrence order. It imports harmonic bonds and angles, ordered
    periodic proper and improper torsions, verified Lorentz-Berthelot 12-6
    coefficients and explicit nonbonded exceptions. Exclusions describe the
    ordinary nonbonded calculation. Active listed pairs replace its terms.
    Each SETTLE term becomes the two O–H targets and the H–H target.
    The GROMACS type matrix determines only the potential. Zero Lennard-Jones
    coefficients use zero sigma and epsilon. Keep the original TPR for its
    full simulation input record including the electrostatic algorithm,
    cutoffs and coupling settings.

    Examples
    --------
    >>> from molsysmt.third_party.gromacs import import_tpr_parameters
    >>> import_tpr_parameters("model.top")  # doctest: +IGNORE_EXCEPTION_DETAIL
    Traceback (most recent call last):
    ...
    molsysmt._private.smonitor.exceptions.ArgumentError: ...
    """
    path = Path(filename)
    if path.suffix.lower() != ".tpr":
        raise ArgumentError(
            "filename", value=filename, caller=_CALLER, message="Supply a .tpr file."
        )
    before = source_stamp(path)
    data = TprFileHandler(path).read_structure(include_parameters=True)
    with path.open("rb") as stream:
        digest = file_digest(stream, "sha256").hexdigest()
    if before != source_stamp(path):
        raise StructuralInconsistencyError(
            reason="The TPR changed during import.", caller=_CALLER
        )

    compiled = data["parameters"]
    molsys = _native_molsys(data)
    n_atoms = molsys.topology.n_atoms
    indices = np.arange(n_atoms, dtype=np.int64)
    molsys.molecular_mechanics.set_parameters(
        particle_parameters=_particle_table(compiled, indices)
    )
    atom_map = {
        "schema": "molsysmt.atom_map@1",
        "n_source_atoms": n_atoms,
        "n_output_atoms": n_atoms,
        "source_to_output_atom_indices": indices,
        "output_to_source_atom_indices": indices.copy(),
    }
    header = data["header"]
    report = {
        "schema": "molsysmt.gromacs_compiled_parameters@1",
        "engine": "molsysmt.rust",
        "tpr_sha256": digest,
        "tpr_version": header["version"],
        "tpr_generation": header["generation"],
        "tpr_precision_bytes": header["precision_bytes"],
        "atom_map_sha256": map_sha256(atom_map),
        "chemical_state_index": 0,
        "pbc_code": compiled["pbc_code"],
        "input_record_scope": "periodic_molecules_check",
        "n_ordinary_exclusions": len(compiled["exceptions"]["indices"]),
        "n_active_pair_terms": compiled["active_pairs"],
        "n_zero_lj_particles": compiled["zero_lj_particles"],
        "n_molecule_types": compiled["n_molecule_types"],
        "n_molecule_occurrences": molsys.topology.n_molecules,
        "n_settle_terms": compiled["n_settle_terms"],
        **_particle_parameters.evidence(
            molsys.molecular_mechanics._particle_parameters, n_atoms
        ),
    }
    record_selection("tpr_parameter_atoms", output_to_source_atom_indices="all")
    record_execution("gromacs_tpr_parameters", **report)
    return {"molecular_system": molsys, "atom_map": atom_map, "report": report}
