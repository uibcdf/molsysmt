import numpy as np
from depdigest import dep_digest

from molsysmt import pyunitwizard as puw
from molsysmt._private.argdigest import arg_digest
from molsysmt._private.smonitor import ArgumentChoiceError, NotImplementedMethodError
from molsysmt._recorda import recorded_call
from molsysmt.physchem.groups._lookup import group_table_value, reference_population


@recorded_call("molsysmt.physchem.get_charge", "physchem")
@arg_digest()
@dep_digest("openmm", when={"definition": "OpenMM"})
def get_charge(
    molecular_system,
    element="group",
    selection="all",
    definition="physical_pH7",
    forcefield="AMBER14",
    water_model=None,
    syntax="MolSysMT",
    skip_digestion=False,
    *,
    return_recorda=False,
):
    """
    Getting reference charge scales or mechanical partial charges.

    Returns the selected definition at the requested hierarchical level.
    Definitions have different scientific meanings:

    * ``'physical_pH7'`` — fixed amino-acid group reference charges at neutral
      pH, summed across the groups within the requested element. These are
      reference values, not a new formal-charge or protonation assignment.
    * ``'collantes'`` — retained electronic charge index (ECI) scores for
      side-chain polarity in QSAR. The legacy electric-charge wrapper and
      higher-level arithmetic sums reproduce the historical interface.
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
    return_recorda : bool, default=False
        Return the quantity together with a Recorda operation view.

    Returns
    -------
    quantity or tuple
        Selected values as a PyUnitWizard quantity, standardized to the active
        policy. Physical_pH7 and OpenMM deliver charge values. For Collantes,
        read the magnitude in elementary charge to recover the historical
        score from the compatibility wrapper.
        Shape is ``(n_elements,)`` for atom/group/component/
        molecule/chain/entity elements, or a scalar for ``element='system'``.


    Raises
    ------
    StructuralInconsistencyError
        If the OpenMM model lacks a unique complete NonbondedForce, or a
        requested particle has a nonfinite base charge.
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
    The original Collantes abstract identifies ECI as a side-chain descriptor.
    Later studies describe it as a sum of absolute atomic charge contributions,
    which discards the signs used to compute a net charge. Treat higher-level
    sums as aggregate descriptor scores. The original table and its unit or
    normalization still require verification in MolI/molsysmt#62. Independent
    evidence for the physical_pH7 and OpenMM definitions covers those
    charge definitions. The scientific evidence matrix classifies the
    combined API as partial.

    Published application tables assign the ASN and GLN ECI values in the
    reverse order to this lookup. Their LEU entries also differ. See
    :ref:`Collantes table assignments <collantes-reference-tables>` for the
    affected values and sources.

    OpenMM values are base particle charges, before parameter offsets or
    live context changes. Sums use the original values and results are rounded
    to four decimal places in elementary charge. A supplied System or
    Simulation keeps its own parameters. The force field and water model
    apply when constructing a System. A system total uses the entire source
    regardless of selection.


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

    if definition in ("physical_pH7", "collantes"):
        from molsysmt.physchem.groups.charge import collantes, physical_pH7, units

        if element == "atom":
            raise ArgumentChoiceError(
                argument="element",
                value=element,
                choices=["group", "component", "molecule", "chain", "entity", "system"],
                caller="molsysmt.physchem.get_charge",
                message='Only elements bigger than, or equal to, groups are allowed when definition is "physical_pH7" or "collantes"',
            )
        legacy = definition == "collantes"
        table = collantes if legacy else physical_pH7
        names = reference_population(
            molecular_system,
            element,
            selection,
            syntax,
            definition=definition,
            interpretation="collantes_eci" if legacy else "reference_charge",
            units=units,
        )

        def scores(groups):
            return [
                group_table_value(
                    table, name, table="charge", caller="molsysmt.physchem.get_charge"
                )
                for name in groups
            ]

        if element == "group":
            values = np.asarray(scores(names))
        elif element == "system":
            values = np.sum(scores(names))
        else:
            values = np.asarray([np.sum(scores(group_names)) for group_names in names])
        output = puw.quantity(values, units)
    elif definition == "OpenMM":
        output = _openmm_charges(
            molecular_system, element, selection, syntax, forcefield, water_model
        )
    else:
        raise NotImplementedMethodError()

    return puw.standardize(output)


def _openmm_charges(
    molecular_system, element, selection, syntax, forcefield, water_model
):
    import openmm

    from molsysmt._private.partial_charges import openmm_base_charges
    from molsysmt._recorda import captures_outputs, record_execution, record_selection
    from molsysmt.basic import convert, get, get_form

    caller = "molsysmt.physchem.get_charge"
    form = get_form(molecular_system)
    if form == "openmm.System":
        if element not in ("atom", "system"):
            raise ArgumentChoiceError(
                argument="element",
                value=element,
                choices=["atom", "system"],
                caller=caller,
                message='openmm.System only allows element in ["atom", "system"]',
            )
        system = molecular_system
    elif form == "openmm.Simulation":
        system = molecular_system.system
    else:
        system = convert(
            molecular_system,
            to_form="openmm.System",
            forcefield=forcefield,
            water_model=water_model,
        )

    if element == "system":
        indices = range(system.getNumParticles())
        values = np.sum(openmm_base_charges(system, caller=caller))
    else:
        projection = (
            {f"{element}_index": True}
            if element != "atom" and captures_outputs()
            else {}
        )
        lookup = get(
            molecular_system,
            element=element,
            selection=selection,
            syntax=syntax,
            atom_index=True,
            output_type="dictionary",
            **projection,
        )
        atoms = lookup["atom_index"]
        if element == "atom":
            values = openmm_base_charges(system, caller=caller, indices=atoms)
        else:
            charges = openmm_base_charges(system, caller=caller)
            values = np.asarray(
                [np.sum(charges[np.asarray(row, dtype=int)]) for row in atoms]
            )
        if captures_outputs():
            indices = lookup[f"{element}_index"]

    if captures_outputs():
        axis = "atom" if element == "system" else element
        record_selection("property_axis", **{f"{axis}_indices": indices})
        built = form not in ("openmm.System", "openmm.Simulation")
        record_execution(
            "reference_property",
            definition="OpenMM",
            element=element,
            interpretation="openmm_base_particle_charge",
            unit_status="physical",
            source_unit="e",
            source_form=form,
            openmm_version=str(openmm.__version__),
            n_particles=system.getNumParticles(),
            decimal_places=4,
            aggregation="lookup" if element == "atom" else "sum",
            forcefield=forcefield if built else None,
            water_model=water_model if built else None,
        )
    return np.round(values, 4) * puw.unit("e")
