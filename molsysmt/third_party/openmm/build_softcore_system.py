"""Construct a verified direct-space cross-selection control for OpenMM."""

from copy import deepcopy

import numpy as np
from depdigest import dep_digest

from molsysmt._private.argdigest import arg_digest
from molsysmt._private.smonitor import ArgumentError
from molsysmt._recorda import (
    captures_outputs,
    record_execution,
    record_selection,
    recorded_call,
)

from ._softcore import BUILDER, CHARGE, STERIC, transformed_system
from ._system_identity import system_sha256


@recorded_call(BUILDER, "molecular_mechanics")
@arg_digest()
@dep_digest("openmm")
def build_softcore_system(
    molecular_system,
    prepared_model,
    selection,
    selection_2,
    *,
    syntax="MolSysMT",
    return_recorda=False,
    skip_digestion=False,
):
    """Building a mapped OpenMM copy with live cross-selection coupling.

    Parameters
    ----------
    molecular_system : molsysmt.MolSys
        Native source used to construct the prepared model.
    prepared_model : dict
        Complete verified result of build_parameterized_system.
    selection : str, list, tuple or numpy.ndarray
        First nonempty set of distinct atom indices on the prepared source.
    selection_2 : str, list, tuple or numpy.ndarray
        Second distinct atom set disjoint from the first. Other atoms stay coupled.
    syntax : str, default='MolSysMT'
        Selection language for the source axes.
    return_recorda : bool, default=False
        Return the ordinary result and its Recorda operation view.
    skip_digestion : bool, default=False
        Skip argument digestion for already validated inputs.

    Returns
    -------
    dict
        Independent system, particle-order coordinates and a report with
        the source and particle maps, System hashes and effective controls.

    Notes
    -----
    Experimental direct-space profile for one unswitched NonbondedForce.
    NoCutoff and both cutoff methods are supported. Reaction-field
    electrostatics and the periodic dispersion tail follow the original
    method at full coupling. All exceptions, including 1–4 interactions,
    retain full strength throughout. Reciprocal terms, custom pair forces,
    parameter offsets, implicit solvent and switching require another profile.

    Both parameters start at one. The steric path adds half the squared
    decoupled fraction times the mixed sigma to the sixth power to r^6.
    The electrostatic path adds 0.01 nm² times the squared decoupled
    fraction to r² in the inverse distance and shifts it at the cutoff.
    Both pair terms scale linearly by their respective coupling parameters.
    Exact overlaps and physical convergence are outside this contract.

    See Also
    --------
    molsysmt.third_party.openmm.set_softcore_coupling
        Updating both parameters on a live context.

    Examples
    --------
    >>> import molsysmt as msm
    >>> api = msm.third_party.openmm
    >>> m = msm.build.build_peptide("AceAlaNme", engine="MolSysMT")
    >>> model = api.build_parameterized_system(m, {})
    >>> coupled = api.build_softcore_system(m, model, [0], [10])
    >>> coupled["report"]["n_cross_pairs"]
    1

    .. admonition:: Tutorial

       See :ref:`Tutorial_OpenMM_Softcore` for endpoints and limitations.

    .. versionadded:: 1.0.0
    """
    from openmm import version

    from molsysmt._private.scientific_attribution import credit_executed_software
    from molsysmt.basic import select

    from .forces._particle_axes import project_atoms, selected_atoms
    from .verify_parameterized_system import verify_parameterized_system

    check = verify_parameterized_system(molecular_system, prepared_model)
    if check["status"] != "verified":
        raise ArgumentError(
            "prepared_model",
            caller=BUILDER,
            message=f"Model verification failed ({check['reason']}).",
        )
    origin = prepared_model["report"]
    source = prepared_model["system"]
    n = source.getNumParticles()
    n_atoms = len(molecular_system.topology.atoms)
    mapping = origin["atom_map"]
    forward = np.asarray(mapping["source_to_output_atom_indices"])
    if (
        n != n_atoms
        or not np.array_equal(np.sort(forward), np.arange(n))
        or (
            origin["omitted_atom_indices"] is not None
            and len(origin["omitted_atom_indices"])
        )
    ):
        raise ArgumentError(
            "prepared_model",
            caller=BUILDER,
            message="The profile requires one mapped atom per particle.",
        )
    labels = np.zeros(n, dtype=np.int8)
    axes = {}
    for role, sel, arg, tag in [
        (1, selection, "selection", "a"),
        (2, selection_2, "selection_2", "b"),
    ]:
        if isinstance(sel, str):
            sel = select(
                molecular_system,
                selection=sel,
                structure_indices=[origin["structure_index"]],
                chemical_state=origin["chemical_state_index"],
                syntax=syntax,
            )
        indices = selected_atoms(
            molecular_system,
            sel,
            n_atoms=n_atoms,
            syntax=syntax,
            structure_indices=[origin["structure_index"]],
            caller=BUILDER,
            selection_argument=arg,
        )
        particles = project_atoms(indices, n_atoms, n, forward, BUILDER)
        if labels[particles].any():
            raise ArgumentError(
                arg, caller=BUILDER, message="The two selections must be disjoint."
            )
        labels[particles] = role
        axes[f"atom_indices_{tag}"] = indices.tolist()
        axes[f"particle_indices_{tag}"] = particles.tolist()
    system, profile = transformed_system(source, labels)
    n_pairs = len(axes["atom_indices_a"]) * len(axes["atom_indices_b"])
    facts = dict(
        schema="molsysmt.openmm_softcore@1",
        method="direct_softcore",
        source_system_sha256=origin["identity"]["system_sha256"],
        system_sha256=system_sha256(system),
        atom_map_sha256=origin["identity"]["atom_map_sha256"],
        chemistry_sha256=origin["identity"]["chemistry_sha256"],
        coordinates_nm_sha256=origin["identity"]["coordinates_nm_sha256"],
        recipe_sha256=origin["identity"]["recipe_sha256"],
        n_particles=n,
        structure_index=origin["structure_index"],
        chemical_state_index=origin["chemical_state_index"],
        sterics_parameter=STERIC,
        electrostatics_parameter=CHARGE,
        sterics=1.0,
        electrostatics=1.0,
        n_cross_pairs=n_pairs,
        n_coupled_pairs=n_pairs - profile["n_cross_exceptions"],
        openmm_version=version.version,
        **profile,
    )
    credit_executed_software("openmm", version.version, BUILDER, method=facts["method"])
    if captures_outputs():
        record_selection("coupling_axes", **axes)
        record_execution("softcore_system", **facts)
    return dict(
        system=system,
        coordinates=deepcopy(prepared_model["coordinates"]),
        report=dict(**facts, **axes, atom_map=deepcopy(mapping)),
    )
