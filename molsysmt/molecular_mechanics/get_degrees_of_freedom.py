from depdigest import dep_digest

from molsysmt._private.argdigest import arg_digest
from molsysmt._private.smonitor import StructuralInconsistencyError


@arg_digest()
@dep_digest("openmm")
def get_degrees_of_freedom(
    molecular_system,
    forcefield="AMBER14",
    water_model=None,
    implicit_solvent=None,
    skip_digestion=False,
    *,
    definition="mechanical",
):
    """Counting degrees of freedom of a parameterized molecular system.

    Parameters
    ----------
    molecular_system : molecular system
        An OpenMM System, Context or Simulation, or any supported form
        convertible to a parameterized OpenMM System.
    forcefield : str, default='AMBER14'
        Force field used when constructing a model.
    water_model : str or None, default=None
        Water model used when constructing a model.
    implicit_solvent : str or None, default=None
        Implicit solvent model used when constructing a model.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.
    definition : {'mechanical', 'kinetic_temperature'}, default='mechanical'
        Count independent mobile Cartesian coordinates minus the declared
        independent distance constraints. 'kinetic_temperature' also subtracts
        three dimensions when OpenMM removes center-of-mass momentum.

    Returns
    -------
    int
        Number of degrees of freedom under the requested definition.

    Raises
    ------
    StructuralInconsistencyError
        If the declared constraints give an invalid degree-of-freedom count.

    Notes
    -----
    Fixed particles of mass zero and dependent virtual sites contribute zero
    independent coordinates. Constraints among fixed particles contribute zero
    to the count. The calculation uses the declared constraints of a valid
    OpenMM model and assumes that its mobile distance constraints are independent.
    The kinetic convention matches the OpenMM temperature reporter for valid
    models with mobile particles. An entirely fixed system gives zero under
    either convention.

    See Also
    --------
    molsysmt.molecular_mechanics.get_model_recipe
        Inspect the physical controls of the parameterized model.

    Examples
    --------
    >>> import openmm
    >>> import molsysmt as msm
    >>> system = openmm.System()
    >>> _ = system.addParticle(12.0)
    >>> _ = system.addParticle(12.0)
    >>> _ = system.addParticle(0.0)
    >>> system.setVirtualSite(2, openmm.TwoParticleAverageSite(0, 1, 0.5, 0.5))
    >>> msm.molecular_mechanics.get_degrees_of_freedom(system)
    6
    >>> _ = system.addForce(openmm.CMMotionRemover())
    >>> msm.molecular_mechanics.get_degrees_of_freedom(system, definition='kinetic_temperature')
    3

    .. admonition:: Tutorial

       See :ref:`Tutorial_Get_degrees_of_freedom`.

    .. versionadded:: 1.0.0
    """
    from openmm import CMMotionRemover, unit

    from molsysmt.basic import convert, get_form

    form = get_form(molecular_system)
    if form == "openmm.System":
        system = molecular_system
    elif form == "openmm.Context":
        system = molecular_system.getSystem()
    elif form == "openmm.Simulation":
        system = molecular_system.context.getSystem()
    else:
        model_options = {
            name: value
            for name, value in (
                ("forcefield", forcefield),
                ("water_model", water_model),
                ("implicit_solvent", implicit_solvent),
            )
            if value is not None
        }
        system = convert(molecular_system, to_form="openmm.System", **model_options)

    mobile = [
        not system.isVirtualSite(index)
        and system.getParticleMass(index).value_in_unit(unit.dalton) > 0
        for index in range(system.getNumParticles())
    ]
    n_mobile = sum(mobile)
    count = 3 * n_mobile
    for number in range(system.getNumConstraints()):
        first, second, _ = system.getConstraintParameters(number)
        if mobile[first] or mobile[second]:
            count -= 1

    if (
        definition == "kinetic_temperature"
        and n_mobile
        and any(isinstance(force, CMMotionRemover) for force in system.getForces())
    ):
        count -= 3
    if count < 0:
        raise StructuralInconsistencyError(
            reason="The declared constraints and momentum removal give a negative degree-of-freedom count.",
            caller="molsysmt.molecular_mechanics.get_degrees_of_freedom",
        )
    return count
