import numpy as np

from molsysmt import pyunitwizard as puw
from molsysmt._private.argdigest import arg_digest
from molsysmt._private.smonitor import ArgumentChoiceError, NotImplementedMethodError
from molsysmt.physchem.groups._lookup import group_table_value


@arg_digest()
def get_charge(
    molecular_system,
    element="group",
    selection="all",
    definition="physical_pH7",
    forcefield="AMBER14",
    water_model=None,
    syntax="MolSysMT",
    skip_digestion=False,
):
    """
    Getting reference charge scales or mechanical partial charges.

    Returns the selected definition at the requested hierarchical level.
    Definitions have different scientific meanings:

    * ``'physical_pH7'`` — fixed amino-acid group reference charges at neutral
      pH, summed across the groups within the requested element. These are
      reference values, not a new formal-charge or protonation assignment.
    * ``'collantes'`` — retained electronic charge index (ECI) QSAR scores.
      Their legacy electric-charge wrapper and higher-level sums remain for
      compatibility; physical dimension and justified additivity are unverified.
    * ``'OpenMM'`` — reads partial charges from an ``openmm.System`` or
      ``openmm.Simulation`` object's ``NonbondedForce``.  If a different form
      is provided, the system is first converted to ``openmm.System`` using
      the specified ``forcefield``.


    Parameters
    ----------
    molecular_system : molecular system
        Molecular system in any supported MolSysMT format.
    element : str, default='group'
        Structural element level to query ('atom', 'group', 'component', 'molecule', 'chain', 'entity').
    selection : str, list, tuple, or numpy.ndarray, default='all'
        Selection string or boolean/integer array specifying elements.
    definition : str, default='physical_pH7'
        Reference dataset used to assign the requested physical property.
    forcefield : str, default='AMBER14'
        Force field parameter identifier or name.
    water_model : str, default=None
        Water model parameter identifier (e.g., 'TIP3P').
    syntax : str, default='MolSysMT'
        Selection syntax used to evaluate `selection` (e.g., 'MolSysMT', 'MDTraj').
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    quantity
        Selected values as a PyUnitWizard quantity, standardized to the active
        policy. Physical_pH7/OpenMM use electric-charge units; Collantes retains
        its legacy elementary-charge wrapper without physical certification.
        Shape is ``(n_elements,)`` for atom/group/component/
        molecule/chain/entity elements, or a scalar for ``element='system'``.


    Raises
    ------
    NotImplementedMethodError
        If an unsupported ``definition`` is requested.
    ArgumentChoiceError
        If ``element='atom'`` is combined with a residue-based definition, or
        if a mid-hierarchy element is combined with the ``openmm.System`` form.


    Notes
    -----
    Selection strings are resolved with the supplied syntax for the requested
    supported element. Tabulated amino-acid group charges are fixed reference
    scores, distinct from stored formal charges or a calculated partial-charge
    assignment. This function does not validate chemistry or change a state.
    The original Collantes work names its descriptor electronic charge index
    (ECI). Its physical dimension and additive electric-charge interpretation
    require primary-reference verification in uibcdf/molsysmt#475. The legacy
    quantity wrapper and sums are retained; they do not certify ECI as a net
    charge or force-field parameter. This qualification does not affect the
    physical_pH7 or OpenMM definitions. Scientific evidence for those bounded
    reference/parameter-preservation cases does not validate Collantes ECI;
    the combined API is classified as partial in the scientific evidence matrix.

    Published application tables assign the ASN and GLN ECI values in the
    reverse order to this lookup. Their LEU entries also differ. See
    :ref:`Collantes table assignments <collantes-reference-tables>` for the
    affected values and sources.

    Values are rounded to 4 decimal places for the ``'OpenMM'`` definition
    to avoid floating-point noise from unit conversions.


    Examples
    --------
    >>> import molsysmt as msm
    >>> molsys = msm.convert(msm.systems['pentalanine']['traj_pentalanine.h5msm'],
    ...     structure_indices=[0])
    >>> result = msm.physchem.get_charge(molsys, element='group', selection=[3, 1, 3])
    >>> len(result)
    3

    .. admonition:: Tutorial

       See :ref:`Tutorial_Get_charge` for selection, supported scope and reference definitions.

    .. versionadded:: 0.8.2
    """

    from molsysmt.basic import get

    if element not in {
        "atom",
        "group",
        "component",
        "molecule",
        "chain",
        "entity",
        "system",
    }:
        raise ArgumentChoiceError(
            argument="element",
            value=element,
            choices=[
                "atom",
                "group",
                "component",
                "molecule",
                "chain",
                "entity",
                "system",
            ],
            caller="molsysmt.physchem.get_charge",
        )

    if definition in ["physical_pH7", "collantes"]:
        if definition == "physical_pH7":
            from molsysmt.physchem.groups.charge import physical_pH7 as values
            from molsysmt.physchem.groups.charge import units
        elif definition == "collantes":
            from molsysmt.physchem.groups.charge import collantes as values
            from molsysmt.physchem.groups.charge import units
        else:
            raise NotImplementedMethodError()

        output = []

        if element == "atom":
            raise ArgumentChoiceError(
                argument="element",
                value=element,
                choices=["group", "component", "molecule", "chain", "entity", "system"],
                caller="molsysmt.physchem.get_charge",
                message='Only elements bigger than, or equal to, groups are allowed when definition is "physical_pH7" or "collantes"',
            )

        elif element == "group":
            group_names = get(
                molecular_system,
                element=element,
                selection=selection,
                group_name=True,
                syntax=syntax,
            )
            for ii in group_names:
                output.append(
                    group_table_value(
                        values,
                        ii,
                        table="charge",
                        caller="molsysmt.physchem.get_charge",
                    )
                )
            output = puw.quantity(np.array(output), units)

        elif element in ["component", "molecule", "chain", "entity"]:
            group_names = get(
                molecular_system,
                element=element,
                selection=selection,
                group_name=True,
                syntax=syntax,
            )
            for aux in group_names:
                output.append(
                    np.sum(
                        [
                            group_table_value(
                                values,
                                ii,
                                table="charge",
                                caller="molsysmt.physchem.get_charge",
                            )
                            for ii in aux
                        ]
                    )
                )
            output = puw.quantity(np.array(output), units)

        elif element == "system":
            group_names = get(
                molecular_system,
                element="group",
                selection="all",
                group_names=True,
                syntax=syntax,
            )
            output = puw.quantity(
                np.sum(
                    [
                        group_table_value(
                            values,
                            ii,
                            table="charge",
                            caller="molsysmt.physchem.get_charge",
                        )
                        for ii in group_names
                    ]
                ),
                units,
            )

    elif definition == "OpenMM":
        from openmm import NonbondedForce

        from molsysmt.basic import convert, get_form

        form_in = get_form(molecular_system)

        if form_in == "openmm.System":
            if element == "atom":
                atom_indices = get(
                    molecular_system,
                    element=element,
                    selection=selection,
                    atom_index=True,
                    syntax=syntax,
                )

                output = []

                for force_index in range(molecular_system.getNumForces()):
                    force = molecular_system.getForce(force_index)
                    if isinstance(force, NonbondedForce):
                        for index in atom_indices:
                            output.append(
                                force.getParticleParameters(int(index))[0]._value
                            )

                output = np.array(output, dtype=float).round(4) * puw.unit("e")

            elif element in ["group", "component", "chain", "molecule", "entity"]:
                raise ArgumentChoiceError(
                    argument="element",
                    value=element,
                    choices=["atom", "system"],
                    caller="molsysmt.physchem.get_charge",
                    message='openmm.System only allows element in ["atom", "system"]',
                )

            elif element == "system":
                var_aux = 0.0
                for force_index in range(molecular_system.getNumForces()):
                    force = molecular_system.getForce(force_index)
                    if isinstance(force, NonbondedForce):
                        for index in range(molecular_system.getNumParticles()):
                            var_aux += force.getParticleParameters(int(index))[0]._value

                output = np.round(var_aux, 4) * puw.unit("e")

        elif form_in == "openmm.Simulation":
            if element == "atom":
                atom_indices = get(
                    molecular_system,
                    element=element,
                    selection=selection,
                    atom_index=True,
                    syntax=syntax,
                )

                output = []

                for force_index in range(molecular_system.system.getNumForces()):
                    force = molecular_system.system.getForce(force_index)
                    if isinstance(force, NonbondedForce):
                        for index in atom_indices:
                            output.append(
                                force.getParticleParameters(int(index))[0]._value
                            )

                output = np.array(output, dtype=float).round(4) * puw.unit("e")

            elif element in ["group", "component", "chain", "molecule", "entity"]:
                atom_indices = get(
                    molecular_system,
                    element=element,
                    selection=selection,
                    atom_index=True,
                    syntax=syntax,
                )

                output = []

                for force_index in range(molecular_system.system.getNumForces()):
                    force = molecular_system.system.getForce(force_index)
                    if isinstance(force, NonbondedForce):
                        for atom_list in atom_indices:
                            var_aux = 0.0
                            for index in atom_list:
                                var_aux += force.getParticleParameters(int(index))[
                                    0
                                ]._value
                            output.append(var_aux)

                output = np.array(output, dtype=float).round(4) * puw.unit("e")

            elif element == "system":
                atom_indices = get(
                    molecular_system,
                    element="atom",
                    selection="all",
                    index=True,
                    syntax=syntax,
                )

                var_aux = 0.0
                for force_index in range(molecular_system.system.getNumForces()):
                    force = molecular_system.system.getForce(force_index)
                    if isinstance(force, NonbondedForce):
                        for index in atom_indices:
                            var_aux += force.getParticleParameters(int(index))[0]._value

                output = np.round(var_aux, 4) * puw.unit("e")

        else:
            openmm_system = convert(
                molecular_system, to_form="openmm.System", forcefield=forcefield
            )

            if element == "atom":
                atom_indices = get(
                    molecular_system,
                    element=element,
                    selection=selection,
                    atom_index=True,
                    syntax=syntax,
                )

                output = []

                for force_index in range(openmm_system.getNumForces()):
                    force = openmm_system.getForce(force_index)
                    if isinstance(force, NonbondedForce):
                        for index in atom_indices:
                            output.append(
                                force.getParticleParameters(int(index))[0]._value
                            )

                output = np.array(output, dtype=float).round(4) * puw.unit("e")

            elif element in ["group", "component", "chain", "molecule", "entity"]:
                atom_indices = get(
                    molecular_system,
                    element=element,
                    selection=selection,
                    atom_index=True,
                    syntax=syntax,
                )

                output = []

                for force_index in range(openmm_system.getNumForces()):
                    force = openmm_system.getForce(force_index)
                    if isinstance(force, NonbondedForce):
                        for atom_list in atom_indices:
                            var_aux = 0.0
                            for index in atom_list:
                                var_aux += force.getParticleParameters(int(index))[
                                    0
                                ]._value
                            output.append(var_aux)

                output = np.array(output, dtype=float).round(4) * puw.unit("e")

            elif element == "system":
                var_aux = 0.0
                for force_index in range(openmm_system.getNumForces()):
                    force = openmm_system.getForce(force_index)
                    if isinstance(force, NonbondedForce):
                        for index in range(openmm_system.getNumParticles()):
                            var_aux += force.getParticleParameters(int(index))[0]._value

                output = np.round(var_aux, 4) * puw.unit("e")

    else:
        raise NotImplementedMethodError

    output = puw.standardize(output)

    return output
