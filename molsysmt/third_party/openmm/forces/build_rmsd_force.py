"""Construct an OpenMM RMSD collective variable on explicit source and target axes."""

import numpy as np
from depdigest import dep_digest

from molsysmt._private.argdigest import arg_digest


@arg_digest()
@dep_digest("openmm")
def build_rmsd_force(
    reference_molecular_system,
    n_particles,
    reference_selection="all",
    particle_indices=None,
    reference_structure_index=0,
    syntax="MolSysMT",
    return_report=False,
    skip_digestion=False,
):
    """Building a detached OpenMM RMSD collective-variable force.

    Parameters
    ----------
    reference_molecular_system : molecular system
        Reference in any supported form with length-bearing coordinates.
    n_particles : int
        Total number of particles of the intended OpenMM System.
    reference_selection : str or array-like, default='all'
        Reference atoms used for both alignment and RMSD. Explicit index
        sequences preserve their order.
    particle_indices : array-like or None, default=None
        Target particles corresponding row for row to the reference selection.
        None uses identical positional axes and requires equal full sizes.
    reference_structure_index : int, default=0
        Positional index of the single reference structure.
    syntax : str, default='MolSysMT'
        Syntax for text selections.
    return_report : bool, default=False
        Return a dictionary containing the force and a construction report.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    openmm.RMSDForce or dict
        Detached force. The optional dictionary contains 'force' and 'report'.
        The report gives both ordered index lists, the reference structure and
        associated chemical state when available, units and engine version.

    Notes
    -----
    OpenMM evaluates the unweighted, optimally superposed RMSD in nanometers
    and provides its derivatives. Reconstruct periodic images before using this
    Cartesian collective variable. Add the result to a CustomCVForce with
    addCollectiveVariable and put your bias energy in the outer force. OpenMM
    owns the RMSD force once it has been installed in that outer force.

    .. versionadded:: 1.0.0
    """
    from openmm import RMSDForce, unit, version
    from pandas import isna

    from molsysmt import __version__
    from molsysmt import pyunitwizard as puw
    from molsysmt._private.scientific_attribution import credit_executed_software
    from molsysmt._private.smonitor import ArgumentError
    from molsysmt.basic import get, has_attribute, select

    caller = "molsysmt.third_party.openmm.forces.build_rmsd_force"
    ref = reference_molecular_system
    n_reference_atoms = get(ref, n_atoms=True)
    n_structures = get(ref, n_structures=True)
    if (
        isinstance(reference_structure_index, (bool, np.bool_))
        or n_structures is None
        or not 0 <= reference_structure_index < n_structures
    ):
        raise ArgumentError(
            "reference_structure_index", value=reference_structure_index, caller=caller
        )

    if isinstance(reference_selection, str):
        selected = select(
            ref,
            selection=reference_selection,
            structure_indices=reference_structure_index,
            syntax=syntax,
        )
    else:
        selected = reference_selection
    source = np.asarray(selected)
    if (
        source.ndim != 1
        or not source.size
        or source.dtype.kind not in "iu"
        or np.any(source < 0)
        or np.any(source >= n_reference_atoms)
        or np.unique(source).size != source.size
    ):
        raise ArgumentError(
            "reference_selection", value=reference_selection, caller=caller
        )
    if particle_indices is None and n_particles != n_reference_atoms:
        raise ArgumentError(
            "particle_indices",
            caller=caller,
            message="Provide an explicit particle map for an unequal atom axis.",
        )
    target = source if particle_indices is None else np.asarray(particle_indices)
    if (
        target.shape != source.shape
        or target.dtype.kind not in "iu"
        or np.any(target < 0)
        or np.any(target >= n_particles)
        or np.unique(target).size != target.size
    ):
        raise ArgumentError("particle_indices", value=particle_indices, caller=caller)

    # Read canonical atom order through the form, then restore explicit mapping order.
    order = np.argsort(source)
    data = get(
        ref,
        selection=source[order],
        structure_indices=reference_structure_index,
        coordinates=True,
    )
    if data is None:
        raise ArgumentError(
            "reference_molecular_system",
            caller=caller,
            message="Provide reference coordinates.",
        )
    values = np.asarray(puw.get_value(data, to_unit="nm"))
    if values.shape != (1, source.size, 3) or not np.isfinite(values).all():
        raise ArgumentError(
            "reference_molecular_system",
            caller=caller,
            message="Provide finite reference coordinates.",
        )
    reference_positions = np.zeros((n_particles, 3))
    reference_positions[target[order]] = values[0]
    force = RMSDForce(reference_positions * unit.nanometer, target.tolist())
    credit_executed_software("openmm", version.version, caller, method="RMSDForce")

    if not return_report:
        return force
    associated_state = None
    if has_attribute(ref, "structure_chemical_state_index"):
        associated = get(
            ref,
            structure_indices=reference_structure_index,
            structure_chemical_state_index=True,
        )[0]
        if not isna(associated):
            associated_state = int(associated)
    return {
        "force": force,
        "report": {
            "schema": "molsysmt.openmm_rmsd_force@1",
            "method": "OpenMM RMSDForce",
            "reference_structure_index": int(reference_structure_index),
            "reference_chemical_state_index": associated_state,
            "reference_atom_indices": source.astype(np.int64, copy=True),
            "particle_indices": target.astype(np.int64, copy=True),
            "n_particles": n_particles,
            "length_unit": "nm",
            "software": {"molsysmt": __version__, "openmm": version.version},
        },
    }
