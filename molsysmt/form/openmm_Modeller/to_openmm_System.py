from depdigest import dep_digest

from molsysmt._private.argdigest import arg_digest


@arg_digest(form="openmm.Modeller")
@dep_digest("openmm")
def to_openmm_System(
    item,
    atom_indices="all",
    structure_indices="all",
    forcefield=None,
    non_bonded_method="no_cutoff",
    non_bonded_cutoff="1.0 nm",
    constraints=None,
    rigid_water=True,
    remove_cm_motion=True,
    hydrogen_mass=None,
    switch_distance=None,
    flexible_constraints=False,
    skip_digestion=False,
    *,
    water_model=None,
    implicit_solvent=None,
    dispersion_correction=None,
    ewald_error_tolerance=None,
):
    """
    Converting from openmm.Modeller to openmm.System.


    Parameters
    ----------
    item : molecular system
        Argument item.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Atom indices (0-based) to include.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Structure indices (0-based) to include or process.
    forcefield : str, default=None
        Force field parameter identifier or name.
    non_bonded_method : object, default='no_cutoff'
        OpenMM nonbonded method or its supported name.
    non_bonded_cutoff : object, default='1.0 nm'
        Positive distance used by cutoff-based methods.
    constraints : object, default=None
        Bond constraint policy for the selected topology.
    rigid_water : object, default=True
        Constrain water geometry during parameterization.
    remove_cm_motion : object, default=True
        Include a center-of-mass motion remover.
    hydrogen_mass : object, default=None
        Optional positive target mass for hydrogen mass repartitioning.
    switch_distance : object, default=None
        Optional distance at which nonbonded switching starts.
    flexible_constraints : object, default=False
        Retain force terms for constrained bonds and angles.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.
    water_model : str or None, default=None
        Explicit water model for the force field, for example 'TIP3P'.
    implicit_solvent : str or None, default=None
        Implicit solvent model. Supply one solvent family at a time.
    dispersion_correction : bool or None, default=None
        Whether to apply the long-range dispersion correction.
    ewald_error_tolerance : float or None, default=None
        Requested relative tolerance for Ewald-based methods.

    Returns
    -------
    openmm.System
        Resulting object in openmm.System form.


    .. versionadded:: 1.0.0
    """

    import numpy as np
    from openmm import app, unit

    from molsysmt import pyunitwizard as puw
    from molsysmt._private.smonitor import ArgumentError
    from molsysmt.form.openmm_Topology.to_openmm_System import _parameterize_topology

    from .to_openmm_Topology import to_openmm_Topology

    def positive_scalar(value, units, argument):
        try:
            if isinstance(value, str):
                value = puw.parse.parse(value)
            raw = np.asarray(puw.get_value(value, to_unit=units))
            if (
                raw.ndim == 0
                and raw.dtype.kind in "iuf"
                and np.isfinite(raw)
                and raw > 0
            ):
                return float(raw)
        except Exception as error:
            raise ArgumentError(
                argument, caller=to_openmm_System, cause=error
            ) from error
        raise ArgumentError(argument, caller=to_openmm_System)

    for key, value in (
        ("rigid_water", rigid_water),
        ("remove_cm_motion", remove_cm_motion),
        ("flexible_constraints", flexible_constraints),
    ):
        if not isinstance(value, bool):
            raise ArgumentError(key, caller=to_openmm_System)
    topology = to_openmm_Topology(
        item,
        atom_indices=atom_indices,
        structure_indices=structure_indices,
        skip_digestion=True,
    )
    if non_bonded_method in ("no cutoff", "no_cutoff", "NoCutoff"):
        non_bonded_method = app.NoCutoff
    cutoff = positive_scalar(non_bonded_cutoff, "nm", "non_bonded_cutoff")
    if hydrogen_mass is not None:
        hydrogen_mass = (
            positive_scalar(hydrogen_mass, "Da", "hydrogen_mass") * unit.dalton
        )
    return _parameterize_topology(
        topology,
        forcefield="AMBER14" if forcefield is None else forcefield,
        water_model=water_model,
        implicit_solvent=implicit_solvent,
        dispersion_correction=dispersion_correction,
        ewald_error_tolerance=ewald_error_tolerance,
        non_bonded_method=non_bonded_method,
        cutoff_distance=None
        if non_bonded_method == app.NoCutoff
        else puw.quantity(cutoff, "nm"),
        constraints=constraints,
        rigid_water=rigid_water,
        remove_cm_motion=remove_cm_motion,
        hydrogen_mass=hydrogen_mass,
        switch_distance=switch_distance,
        flexible_constraints=flexible_constraints,
    )
