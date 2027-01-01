from functools import wraps

from smonitor import signal

from molsysmt._private.argdigest import arg_digest
from molsysmt._private.chemical_state import resolve_chemical_state
from molsysmt._private.query_readers import with_query_readers
from molsysmt._private.variables import is_all
from molsysmt._recorda import record_execution, record_selection, recorded_call


def _edit_owner(function):
    """Resolve a writable dictionary before resolving its chemical state."""

    @wraps(function)
    def wrapped(molecular_system, *args, **kwargs):
        from molsysmt.native import MolSysDict, TopologyDict, ViewerJSON

        if isinstance(molecular_system, ViewerJSON):
            from molsysmt.form.molsysmt_ViewerJSON.set import edit_payload

            return edit_payload(molecular_system, function, args, kwargs)

        if isinstance(molecular_system, (MolSysDict, TopologyDict)):
            from molsysmt.form._declarative import edit_dictionary

            return edit_dictionary(molecular_system, function, args, kwargs)
        return function(molecular_system, *args, **kwargs)

    return wrapped


def _attribute_setter(module, attribute, element, form):
    """Resolve an editing route independently of read capability."""
    setter = getattr(module, f"set_{attribute}_to_{element}", None)
    if not callable(setter):
        from molsysmt._private.smonitor import NotWithThisFormError

        raise NotWithThisFormError(
            caller="molsysmt.set",
            requested_attribute=attribute,
            message=f"Form {form!r} has no editing route for {attribute!r} on {element!r}.",
        )
    return setter


@signal(tags=["api", "set"])
@recorded_call("molsysmt.set", "molecular_edit")
@with_query_readers
@arg_digest()
@_edit_owner
@resolve_chemical_state(writable=True)
def set(
    molecular_system,
    element=None,
    selection="all",
    structure_indices="all",
    syntax="MolSysMT",
    chemical_state="reference",
    skip_digestion=False,
    *,
    return_recorda=False,
    **kwargs,
):
    """
    Setting attribute values in a molecular system.

    Pass the attributes to modify as keyword arguments. Selection identifies the
    elements to update and structure indices select the observations.


    Parameters
    ----------
    molecular_system : molecular system
        Molecular system in any supported MolSysMT format.
    element : str, default=None
        Element receiving values ('atom', 'bond', 'group', 'component',
        'molecule', 'chain', 'entity' or 'system'). If omitted, use the attribute's
        declared assignment element.
    selection : str, list, tuple, or numpy.ndarray, default='all'
        Selection string or boolean/integer array specifying elements.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Structure indices (0-based) to include or process.
    syntax : str, default='MolSysMT'
        Selection syntax used to evaluate `selection` (e.g., 'MolSysMT', 'MDTraj').
    chemical_state : {'reference', 'structure'}, int, or None, default='reference'
        Chemical state used to resolve state-dependent attributes.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.
    return_recorda : bool, default=False
        Return the optional Recorda operation with the fields and axes edited.

    Returns
    -------
    None or tuple
        Updates the supplied item in place. With `return_recorda=True`, returns
        `(None, operation)`.

    Raises
    ------
    NotSupportedFormError
        If the molecular system is provided in an unsupported form.
    NotWithThisFormError
        If a supplied domain has no editing route for the requested attribute
        and element, even when that attribute is readable.
    ArgumentError
        If the input arguments do not meet the expected requirements, including
        an out-of-range structure index for a structural attribute.


    Notes
    -----
    On NetworkX graphs and RDKit molecules, assign ``atom_id`` and
    ``atom_name`` by atom position. Graph keys and RDKit atom maps stay
    unchanged. RDKit stores these labels in MolSysMT atom properties.
    Set Cartesian coordinates on existing RDKit conformers by structure
    position. Supply distinct positions on both destination axes.

    A PDB identifier is read-only. Convert it to a MolSys before editing.
    A readable attribute may lack an editing route. Supply bioassembly
    metadata through the Structures constructor. To edit a YAML document,
    convert it to a native object and write the result to a new destination.
    Direct assignments to a standalone MolSysDict 0.2 or TopologyDict
    0.2/0.3 use a private native owner. They replace the dictionary payload
    only after all requested edits and serialization succeed. Legacy
    dictionaries require explicit conversion before editing. Ordinary
    native assignments in a multi-attribute call remain sequential.

    A standalone ViewerJSON stages atom ID, atom name, coordinate, time
    and box edits together. Address distinct destination positions and
    create or clear optional series only on the complete structure axis.
    A loaded molsysviewer.View is read-only through this operation. Convert
    it to a MolSys snapshot to edit independently of the displayed system.

    For resident MDTraj objects, setting ``atom_id`` updates the serial
    on the attached topology, including any other owner sharing it.
    ``mdtraj.Trajectory`` also accepts coordinates, time and box edits.
    Select distinct destinations. Position arrays use the Cartesian product
    of selected structures and atoms. Times can contain fractional ps.
    MDTraj stores lengths and angles. Use lower-triangular cell vectors
    with positive diagonal entries and supply every structure when creating
    or clearing the box. For a single MDTraj trajectory, all requested
    edits are validated before changing any field or shared atom serial.

    A native element's own index is a position. An assignment can only
    confirm the selected positions in order. To relabel rows, set their IDs.
    With ``element="group"``, assigning a chain or component index applies
    to every atom of each selected group. Supply a single membership or one
    value per distinct group. Empty groups have no atoms to receive a
    declaration. Chain membership is independent of chemical connectivity.

    Direct native parent-column edits retain nullable integer storage:
    group_index/chain_index on atoms, molecule_index on groups and entity_index
    on molecules. A None entry in an aligned value vector denotes unknown
    membership. A selected atom chain assignment requires a declared chain
    row for each known index. A fully known whole-inventory assignment may
    rebuild inferred chain rows. Invalid lengths or noninteger values fail before that column
    is published. This is per-column staging, not a transaction across several
    attributes or a new hierarchy-projection capability.

    An OpenMM Context or Simulation accepts one coordinate structure in
    distinct particle selection order. Assignment changes positions in
    place without advancing time or enforcing constraints. A Simulation
    must have one topology atom per Context particle. An OpenMM Topology
    accepts one box matrix for its single record, or None to clear it.
    OpenMM Modeller and PDBFixer accept a finite coordinate structure of shape
    (1, n_selected_atoms, 3) with length units. Distinct atom positions
    are assigned in selection order. The replacement keeps the source length
    unit, topology, periodic cell and any previous repair decisions. PDB text and
    an OpenMM PDBFile are read-only. Convert to a native system for
    editable models.

    Native box assignment requires one matrix per addressed structure, with
    shape (n_selected_structures, 3, 3) and explicit length units. A single
    matrix is one structure, not an implicit broadcast. Incompatible full-axis
    cardinalities fail before publishing the box or invalidating analyses,
    including for standalone Structures and analysis-free MolSys. None clears
    the full box series; partial initialization requires an existing series.
    Full coordinate replacement likewise preserves the axes shared with other
    stored structural series; it cannot silently resize only that series.
    Attached coordinate edits also preserve the MolSys atom domain. A first
    coordinate series can define a previously undeclared atom axis; None clears
    the complete series while preserving other declared domains and series.

    MolSys, MolecularMechanics and MolecularMechanicsDict accept system
    mechanics settings. Pass None to clear a setting. On MolSys, formal
    charge belongs to the selected chemical state. Editing the standalone
    mechanics formal-charge column has no effect on that state. When both
    inputs are supplied, the chemical provider owns formal-charge edits.

    Native MolecularMechanics and MolecularMechanicsDict atom assignments accept one-dimensional string
    atom_ff_type labels or explicit partial-charge vectors. Values follow the
    selected atom order. A subset requires a declared atom axis. A companion
    can supply that axis for the first assignment. Atom columns and particle
    maps must cover the full shared axis. Invalid lengths fail before writing
    that field. Manual replacement clears the named
    provenance of the replaced mechanical attribute. On a versioned
    MolecularMechanicsDict each edit validates the payload before replacing
    the working field. Saved parameter sets retain their original values.

    Set ``particle_parameters`` on the full system with an explicit
    ``atom_to_particle`` vector and quantity vectors ``mass`` (Da), ``charge``
    (elementary charge), ``sigma`` (nm) and ``epsilon`` (kJ/mol) in particle
    order. Use None to clear the whole table. The reverse ``particle_to_atom``
    map is optional on input and checked if present. Atom charges remain
    independent. Include any combining rule, exception inventory and
    ordered ``harmonic_bonds``, ``harmonic_angles`` or ``periodic_torsions``
    in the same replacement. Include ``distance_constraints`` and ``virtual_sites``
    when known. Term endpoints, targets and parents use particle indices.
    A plain dictionary cannot hold this table.

    On a native MolSys, ``atom_ff_type`` writes its MolecularMechanics domain.
    A first subset assignment allocates the complete system atom axis, leaving
    unselected labels unknown. None clears only the full type column; an empty
    selection changes nothing. Charges and chemical assignments remain intact.
    These dimensionless manual labels do not certify a named typing scheme.

    - Supported molecular-system forms are described in :ref:`Introduction_Forms`.
    - Selection syntaxes and valid query expressions are described in :ref:`Introduction_Selection`.
    - If `element` is not specified, it is inferred from the attribute definition.
    - If the attribute runs over structures, `structure_indices` must be defined accordingly.
    - Setting ``formal_charge``, atom aromaticity, radical state,
      implicit-hydrogen semantics, atom stereochemistry, components, or bonds on
      a native MolSys writes the ChemicalStates state selected by
      ``chemical_state``. Formal charge accepts integer counts or quantities
      compatible with elementary charge. Use an aligned nullable integer
      vector for missing assignments. Charge inputs reject masked arrays
      and boolean magnitudes before unit conversion.
    - Through a native MolSys, a component label supplied for a group
      reaches every component represented by its atoms. A shared component
      receives one label even when other groups contain some of its atoms.
      Empty groups, unknown memberships and conflicting labels reject
      before that attribute is published. Use ``element="component"`` to
      target just one component of a group. A group-level ``component_index``
      assigns membership to its atoms, including None for unknown.
    - Standalone ``ChemicalStates`` supports those seven atom assignments and
      the twelve rich bond fields through the same state selector. Values follow
      unique selected positions; None assigns unknown values. No state or graph
      is created implicitly. Component indices declare membership in existing
      state-local rows; a changed declaration is partial and preserves labels only
      for exact full atom sets. Component labels accept scalars or aligned vectors;
      an atom projection rejects unknown memberships and conflicting row labels.
      Label edits preserve observations; membership changes invalidate them.
    - Each standalone ChemicalStates attribute is validated and staged before publication.
      Several attributes in one call are separate assignments, not one transaction.
    - ``isotope`` sets the stable nullable isotope mass number. It does not set
      atomic mass and is independent of ``chemical_state``.
    - ``partial_charge`` on a native MolSys writes MolecularMechanics, independently
      of formal charges. Supply a finite one-dimensional charge quantity or
      numerical values in elementary charge, aligned with the selected atoms.
      Unknown unselected values remain missing; None clears the full charge column.
    - ``atom_id`` accepts scalar integer/string labels or an aligned vector.
      Native MolSys/Topology stores numeric labels as strings and preserves
      lexical labels such as ``'00101'``. A scalar broadcasts over selected
      atoms; source atom indices do not change.
    - Rich bond order, fractional order, type, aromaticity, conjugation,
      stereochemistry and reference atoms, direction, component participation,
      and evidence are independent attributes; setting one does not infer the
      others.
    - Explicit integer state selection requires a writable ChemicalStates,
      ChemicalStatesDict, MolSys or typed MolSysDict owner. To edit data
      from H5MSM, load a native owner and write the changed system explicitly.
    - A standalone StructuresDict accepts ordered coordinates, velocities,
      occupancy, B factors, box, time and structure labels. The original
      units of an existing series are preserved. A first partial occupancy
      or B-factor assignment leaves unselected sites unknown. Initialize
      other series in full before editing a subset. One stored box can
      describe a constant cell. Editing selected boxes expands that cell
      into one matrix per structure before applying the change.
    - ``structure_chemical_state_index`` sets the nullable MolSys association
      aligned to `structure_indices`. A partial assignment keeps the resolved
      states of untouched structures, including an implicit single state.
      The reference state is unchanged.
    - Editing coordinates or box through a native MolSys invalidates every
      named interaction analysis on the selected structures. Their observations
      are removed and those structures become unevaluated. Other structures
      and existing result views are preserved; no scientific recalculation is
      performed. Empty selections and identifier/time edits do not invalidate.
      With attached analyses, full geometry assignment cannot resize the
      structure axis; use extraction or append operations instead.
    - Invalidation is staged before geometry delegation. If delegation fails
      after it starts, selected structures remain unevaluated because a partial
      write may have occurred. Allocation and validation failures before
      delegation preserve the existing system. Direct edits through a separate
      Structures object require explicit owner invalidation.
    - Editing native MolSys atom-state assignments or scientific bond-state
      attributes invalidates every evaluated structure in every named analysis.
      This includes charge, aromaticity, hydrogen and stereochemical assignments;
      ``bond_id`` remains a label. Chemical dependencies are not inferred, even
      when ``chemical_state`` names one state or ``structure_indices`` selects
      only some structures: the assignment changes that state's chemical data.
      Editing ``structure_chemical_state_index`` invalidates only the selected
      structures. Controlled ChemicalStates assignment routes also notify their
      owning MolSys. Raw table writes and mechanics edits require explicit owner
      invalidation.


    See Also
    --------
    :func:`molsysmt.basic.select`
        Selecting elements of a molecular system.
    :func:`molsysmt.basic.get`
        Retrieving attribute values from a molecular system.


    Examples
    --------
    >>> import molsysmt as msm
    >>> molsys = msm.convert(msm.systems['T4 lysozyme L99A']['181l.pdb'])
    >>> msm.basic.get(molsys, element='group', selection='group_index==30', group_name=True)
    ['HIS']
    >>> msm.basic.set(molsys, selection='group_index==30', group_name='HSD')
    >>> msm.basic.get(molsys, element='group', selection='group_index==30', group_name=True)
    ['HSD']
    >>> from molsysmt.native import MolSys, Topology
    >>> topology = Topology(n_atoms=2)
    >>> msm.set(topology, selection=[0], atom_id=101)
    >>> msm.set(topology, selection=[1], atom_id='00101')
    >>> msm.get(topology, element='atom', atom_id=True)
    ['101', '00101']
    >>> chemistry = msm.ChemicalStates(n_atoms=2)
    >>> _ = chemistry.append_state()
    >>> msm.set(chemistry, element='atom', chemical_state=0, formal_charge=[1, -1])
    >>> msm.get(chemistry, element='atom', chemical_state=0, formal_charge=True)
    [1, -1]
    >>> msm.set(topology, element='atom', isotope=[13, 2])
    >>> msm.get(topology, element='atom', isotope=True)
    [13, 2]
    >>> from molsysmt.native import ChemicalStates
    >>> chemical_states = ChemicalStates(n_atoms=2)
    >>> chemical_states.append_state()
    0
    >>> msm.set(chemical_states, selection=[1], chemical_state=0, formal_charge=-1)
    >>> chemical_states.get(element='atom', formal_charge=True)
    [None, -1]
    >>> molsys = MolSys(n_atoms=1)
    >>> molsys.structures.append(coordinates=msm.pyunitwizard.quantity(
    ...     [[[0, 0, 0]]], 'nm'))
    >>> analysis = msm.Interactions.from_records([], n_atoms=1, n_structures=1,
    ...     evaluated_structure_indices=[0], method='example')
    >>> molsys.interactions = {'example': analysis}
    >>> msm.set(molsys, coordinates=msm.pyunitwizard.quantity(
    ...     [[[1, 0, 0]]], 'nm'))
    >>> molsys.interactions['example'].evaluated_structure_indices.tolist()
    []
    >>> molsys.interactions = {'example': analysis}
    >>> msm.set(molsys, element='atom', formal_charge=[0])
    >>> molsys.interactions['example'].evaluated_structure_indices.tolist()
    []


    .. admonition:: Tutorial with more examples

       See the following tutorial for a practical demonstration of how to use this function,
       along with additional examples:
       :ref:`Tutorial_Set`

    .. versionadded:: 1.0.0
    """

    from molsysmt._private.mechanics_parameters import (
        ATOM_UNITS,
        MECHANICS_FORMS,
        assign_atom_data,
    )
    from molsysmt.attribute import attributes
    from molsysmt.form import _dict_modules

    from . import select, where_is_attribute

    in_attributes = kwargs.keys()
    if in_attributes and isinstance(molecular_system, str):
        from . import get_form

        # Check the owner before a selection or an axis check can trigger
        # a remote retrieval for an immutable string.
        source = get_form(molecular_system)
        module = _dict_modules[source]
        if module.form_type == "string":
            for name in in_attributes:
                _attribute_setter(
                    module, name, element or attributes[name]["set_to"], source
                )

    if "particle_parameters" in in_attributes and not is_all(selection):
        from molsysmt._private.smonitor import ArgumentError

        raise ArgumentError(
            "selection",
            caller="molsysmt.set",
            message="Replace particle_parameters on the full atom axis with selection='all'.",
        )

    if any(
        attributes[in_attribute]["runs_on_structures"] for in_attribute in in_attributes
    ):
        from ._index_validation import validate_structure_indices

        structure_indices = validate_structure_indices(
            molecular_system, structure_indices, "molsysmt.set"
        )

    # Resolve every selection before applying the first edit.
    element_indices = {}
    for name in in_attributes:
        target = element or attributes[name]["set_to"]
        if target == "system" or target in element_indices:
            continue
        if element is not None or attributes[name]["runs_on_elements"]:
            element_indices[target] = (
                "all"
                if is_all(selection)
                else select(
                    molecular_system,
                    element=target,
                    selection=selection,
                    chemical_state=chemical_state,
                    syntax=syntax,
                )
            )

    record_selection("selected_elements", **element_indices)
    record_selection("structures", structure_indices=structure_indices)
    assignments = {}
    prepared = []
    for name, value in kwargs.items():
        target = element or attributes[name]["set_to"]
        item, form = where_is_attribute(molecular_system, name, include_none=False)
        if form is None:
            from molsysmt._private.smonitor import NotWithThisFormError

            raise NotWithThisFormError(
                caller="molsysmt.set",
                requested_attribute=name,
                message=f"No supplied domain can store {name!r}.",
            )
        module = _dict_modules[form]
        setter = _attribute_setter(module, name, target, form)
        scope = {}
        if target != "system" and (
            element is not None or attributes[name]["runs_on_elements"]
        ):
            key = "atom_indices" if form in MECHANICS_FORMS else "indices"
            scope[key] = element_indices[target]
        if attributes[name]["runs_on_structures"]:
            scope["structure_indices"] = structure_indices

        if (
            form in MECHANICS_FORMS
            and isinstance(molecular_system, (tuple, list))
            and len(molecular_system) > 1
            and (name in ATOM_UNITS or name == "particle_parameters")
        ):
            from . import get

            # A settings-only companion has no rows until its first assignment.
            size = get(molecular_system, n_atoms=True)
            assign_atom_data(
                item, name, scope.get("atom_indices", "all"), value, parent_size=size
            )
        elif (
            item is molecular_system
            and len(in_attributes) > 1
            and hasattr(module, "_prepare_assignment")
        ):
            prepared.append(
                module._prepare_assignment(item, name, **scope, value=value)
            )
        else:
            setter(item, **scope, value=value)
        assignments[name] = {"form": form, "element": target}
    for apply in prepared:
        apply()
    record_execution("assignments", fields=assignments, chemical_state=chemical_state)
