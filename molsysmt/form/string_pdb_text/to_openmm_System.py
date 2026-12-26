from depdigest import dep_digest

from molsysmt._private.argdigest import arg_digest


@arg_digest(form="string:pdb_text")
@dep_digest("openmm")
def to_openmm_System(
    item,
    atom_indices="all",
    structure_indices="all",
    skip_digestion=False,
    *,
    forcefield=None,
    non_bonded_method="no_cutoff",
    non_bonded_cutoff="1.0 nm",
    constraints=None,
    rigid_water=True,
    remove_cm_motion=True,
    hydrogen_mass=None,
    switch_distance=None,
    flexible_constraints=False,
    water_model=None,
    implicit_solvent=None,
    dispersion_correction=None,
    ewald_error_tolerance=None,
):
    """
    Converting from string:pdb_text to openmm.System.


    Parameters
    ----------
    item : molecular system
        PDB path. The OpenMM reader supplies bonds and the periodic cell.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Atoms to retain once in source order. The selected groups must
        match the force field templates.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        The first requested model supplies the Modeller pose. The System
        itself contains no positions.
    forcefield : str, default=None
        Force field identifier. None selects AMBER14.
    non_bonded_method : object, default='no_cutoff'
        OpenMM nonbonded treatment. The default uses no cutoff.
    non_bonded_cutoff : object, default='1.0 nm'
        Positive length for a cutoff method. Ignored for NoCutoff.
    constraints : object, default=None
        Bond constraint policy. None applies no additional bond constraints.
    rigid_water : object, default=True
        Whether to constrain the water geometry.
    remove_cm_motion : object, default=True
        Whether to add an OpenMM center-of-mass motion remover.
    hydrogen_mass : object, default=None
        Positive mass for hydrogen mass repartitioning, or None to retain
        force field masses.
    switch_distance : object, default=None
        Optional length at which the switching function starts.
    flexible_constraints : object, default=False
        Whether to retain force terms for constrained degrees of freedom.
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

    from molsysmt.form.openmm_Modeller.to_openmm_System import (
        to_openmm_System as openmm_Modeller_to_openmm_System,
    )

    from .to_openmm_Modeller import to_openmm_Modeller

    tmp_item = to_openmm_Modeller(
        item,
        atom_indices=atom_indices,
        structure_indices=structure_indices,
        skip_digestion=True,
    )
    tmp_item = openmm_Modeller_to_openmm_System(
        tmp_item,
        forcefield=forcefield,
        water_model=water_model,
        implicit_solvent=implicit_solvent,
        dispersion_correction=dispersion_correction,
        ewald_error_tolerance=ewald_error_tolerance,
        non_bonded_method=non_bonded_method,
        non_bonded_cutoff=non_bonded_cutoff,
        constraints=constraints,
        rigid_water=rigid_water,
        remove_cm_motion=remove_cm_motion,
        hydrogen_mass=hydrogen_mass,
        switch_distance=switch_distance,
        flexible_constraints=flexible_constraints,
        skip_digestion=True,
    )

    return tmp_item
