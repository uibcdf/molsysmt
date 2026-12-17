"""Read a verified OpenMM potential into a detached native particle table."""

from depdigest import dep_digest

from molsysmt._private.argdigest import arg_digest
from molsysmt._private.smonitor import ArgumentError
from molsysmt._recorda import recorded_call

from . import _particle_transfer as transfer


@recorded_call(transfer.READ, "molecular_mechanics", rejection=transfer.rejection)
@arg_digest()
@dep_digest("openmm")
def get_particle_parameters(
    molecular_system,
    prepared_model,
    *,
    reference_molecular_system=None,
    return_recorda=False,
    skip_digestion=False,
):
    """Reading effective particle parameters from a verified OpenMM model.

    Parameters
    ----------
    molecular_system : molsysmt.MolSys
        Original prepared system on the atom and structure axes used at construction.
    prepared_model : dict
        Result of build_parameterized_system for that system. Use no cutoff
        and remove_cm_motion=False. Distance constraints are supported.
    reference_molecular_system : molsysmt.MolSys or None, default=None
        Original atom inventory before virtual-site preparation. Supply the
        preparation maps to build_parameterized_system and one chemical state
        in each system. By default the table maps the prepared atoms.
    return_recorda : bool, default=False
        Return the ordinary result together with its Recorda operation view.
    skip_digestion : bool, default=False
        Skip argument digestion only for validated inputs.

    Returns
    -------
    dict or tuple
        Detached particle_parameters dictionary in particle order, with maps
        to and from the requested atoms. Unmapped virtual sites have -1 in
        particle_to_atom. With return_recorda, the second item
        is the operation view.

    Raises
    ------
    ArgumentError
        If the inputs have the wrong form or parameter values are invalid.
    StructuralInconsistencyError
        If the construction check fails or the potential exceeds the supported scope.

    Notes
    -----
    This experimental operation checks the original construction, including
    its pose. It leaves the MolSys and the OpenMM System unchanged. Reuse
    the table at other poses with the same chemistry and atom correspondence.
    The table contains masses, charges, Lennard-Jones parameters, all explicit
    exceptions and ordered harmonic bonds, harmonic angles and periodic torsions.
    The compiled force does not label proper and improper torsions. Their kind
    is unknown. The distance_constraints table contains the actual particle
    pairs and target lengths in nm, in System order. This includes distances
    from rigid water even with constraints='none'. Mapped virtual sites
    retain ordered parents and weighted-average, out-of-plane or local
    frame rules. Cross weights use inverse nm and local positions use nm.

    When a reference is supplied, the composed map must retain every
    reference atom with its chemistry and bonds. Only unbonded, elementless
    virtual sites may be added. The reference coordinates can change.
    Use atom_to_particle to place atoms and read their forces in reference
    order. Recompute virtual sites after each position update.

    Supply one standard nonbonded force and at most one force per supported
    bonded family, all nonperiodic in group zero. A separate OpenMM XML
    12-6 table requires matching exclusions and Lorentz-Berthelot mixing
    for every type pair. Zero-energy types retain the standard force sigma.
    Empty custom and CMAP torsion forces without globals contribute no terms.
    This transfers potential parameters, leaving execution settings, force
    names, coordinates and the construction recipe with the original model.

    See Also
    --------
    molsysmt.third_party.openmm.build_parameterized_system
    molsysmt.third_party.openmm.build_system_from_particle_parameters

    Examples
    --------
    >>> import molsysmt as msm
    >>> bridge = msm.third_party.openmm
    >>> source = msm.build.build_peptide("AceAlaNme")
    >>> model = bridge.build_parameterized_system(
    ...     source, {}, constraints="hbonds", remove_cm_motion=False)
    >>> table = bridge.get_particle_parameters(source, model)
    >>> len(table["mass"]), len(table["exceptions"]["particle_pairs"])
    (22, 98)
    >>> len(table["harmonic_bonds"]["length"]), len(table["distance_constraints"]["distance"])
    (9, 12)

    .. admonition:: User guide

       See :ref:`Tutorial_OpenMM_particle_transfer` for the supported potential.

    .. versionadded:: Unreleased
    """
    from molsysmt.native import MolSys, _particle_parameters

    from ._parameterized_identity import MODEL_SCHEMA, compare_parameterization

    if not isinstance(molecular_system, MolSys):
        raise ArgumentError("molecular_system", caller=transfer.READ)
    if not isinstance(prepared_model, dict):
        raise ArgumentError("prepared_model", caller=transfer.READ)
    check = compare_parameterization(molecular_system, prepared_model)
    if check["status"] != "verified":
        transfer.decline(
            transfer.READ,
            "unverified_model",
            f"Cannot verify the original OpenMM construction ({check['reason']}).",
        )
    report = prepared_model["report"]
    if report["schema"] != MODEL_SCHEMA:
        transfer.decline(
            transfer.READ, "unsupported_model", "Supply a mapped XML model."
        )
    system = prepared_model["system"]
    mapping = report["atom_map"]["source_to_output_atom_indices"]
    table, source = transfer.read_table(system, mapping)
    target = molecular_system
    if reference_molecular_system is not None:
        target = reference_molecular_system
        table["atom_to_particle"], facts = transfer.reference_axis(
            molecular_system, report, target
        )
        source.update(facts)
    block = _particle_parameters.normalize(table, target.get_n_atoms(), transfer.READ)
    transfer.check_particle_coverage(block, transfer.READ)
    transfer.completed(transfer.READ, block, system, check=check, source=source)
    return _particle_parameters.public_values(block)
