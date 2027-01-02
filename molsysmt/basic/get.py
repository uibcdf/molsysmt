import numpy as np
from smonitor import signal

from molsysmt._private.argdigest import arg_digest
from molsysmt._private.chemical_state import resolve_chemical_state
from molsysmt._private.query_readers import with_query_readers
from molsysmt._private.sequence_conversion import RECORD_INVENTORIES
from molsysmt._private.variables import is_all, is_iterable


@signal(tags=["api", "get"])
@with_query_readers
@arg_digest()
@resolve_chemical_state(bounded_file_queries=True)
def get(
    molecular_system,
    element="system",
    selection="all",
    structure_indices="all",
    mask=None,
    syntax="MolSysMT",
    get_missing_bonds=True,
    output_type="values",
    chemical_state="reference",
    skip_digestion=False,
    **kwargs,
):
    """
    Retrieving attribute values from a molecular system.

    This function retrieves values of one or more attributes from a molecular system (or from
    a selected subset of it), optionally specifying the hierarchical `element` level. Attributes
    to be returned are indicated via keyword flags in `**kwargs` (e.g., ``n_atoms=True``,
    ``coordinates=True``).

    A numerical selection of positions, velocities, time and box fields from
    one OpenMM Context or Simulation reads those fields from one State.
    A structure index gives a position on the source axis. A structure ID
    is a separate label and may be absent. For native systems and PDB text,
    an explicit list of structure indices counts each requested row.
    A PDB identifier resolves to one deposited entry per query. Model
    positions and atom indices refer to that entry's aligned inventory.
    For example, ``structure_indices=[1, 0, 1]`` gives ``n_structures=3``
    and returns the second structure twice.


    Parameters
    ----------
    molecular_system : molecular system
        Molecular system in any supported MolSysMT format.
    element : str, default='system'
        Structural element level to query ('atom', 'group', 'component', 'molecule', 'chain', 'entity').
    selection : str, list, tuple, or numpy.ndarray, default='all'
        Selection string or boolean/integer array specifying elements.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Structure indices (0-based) to include or process.
    mask : str, list, tuple, numpy.ndarray, or None, default=None
        Boolean mask combined with `selection` when choosing elements.
    syntax : str, default='MolSysMT'
        Selection syntax used to evaluate `selection` (e.g., 'MolSysMT', 'MDTraj').
    get_missing_bonds : bool, default=True
        Whether to infer missing covalent bonds before resolving derived attributes.
        For PDB files and text this applies to bond and component queries.
        Adding a bond query leaves the stable molecule inventory unchanged.
        Convert to MolSys with inference enabled to use the reconstructed inventory.
    output_type : str, default='values'
        Representation used for the returned result.
    chemical_state : {'reference', 'structure'}, int, or None, default='reference'
        Chemical state used to resolve state-dependent attributes.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    Any or list or dict or None
        With output_type='values', a single requested attribute returns its value
        (including None when absent). Multiple attributes return a list of values
        in their requested order. With output_type='dictionary', the result maps
        each requested attribute name to its value.


    Raises
    ------
    NotSupportedFormError
        If the molecular system has an unsupported form.
    ArgumentError
        If any input argument is invalid or inconsistent, including malformed
        selections and out-of-range element, mask, or structure indices.
    FormatError
        If a legacy H5MSM file has missing, invalid, or contradictory units,
        or structures YAML has an unsupported schema or invalid quantity record.
    NotWithThisFormError
        If a form declares a requested attribute but provides neither a
        compatible direct getter, registered derivation, nor usable attribute
        pipe.


    Notes
    -----
    With an OpenMM Topology, Modeller, Simulation or PDBFixer object,
    component, molecule and entity labels are derived from the full
    inventory before selecting rows. Use ``chain_id`` for the source
    chain label. OpenMM supplies no independent ``chain_name``. On an
    edge-free topology, ``get_missing_bonds=False`` keeps components
    separate when reading the hierarchy.

    ``n_groups=True`` counts positions in one- or three-letter sequence text
    and in Biopython sequences. Terminal caps count as source groups. A record
    without a sequence returns None. A known length remains available when
    the sequence letters are undefined. FASTA and PIR queries share one read
    within the call and preserve repeated record positions. Each protein
    record supplies one chain, molecule and entity. Direct entity IDs are
    the record identifiers. FASTA chain IDs are alphabetic and PIR chain
    IDs come from the records. Use positions to distinguish equal labels.
    The native conversion assigns local entity IDs and classifies molecules
    by their sequence. A short chain can have native type ``peptide`` even
    when the file reports the source class ``protein``.
    For FASTA, PIR and UniProt, request record fields on groups, molecules,
    chains or entities. Those records have no atom, bond or component rows.
    An unsupported record axis is rejected before retrieving a UniProt entry.
    NetworkX graph queries use zero-based positions in node and edge
    iteration order. Node keys may have arbitrary types. On the atom
    axis, ``n_atoms`` counts selected positions and ``n_bonds`` counts incident
    edges per position. A system-level ``formal_charge`` query returns
    the stored charges in node order. Unknown entries remain ``None``.
    RDKit conformers use structure positions independently of their IDs.
    The instance check
    with ``has_attribute`` distinguishes assigned values from nullable fields.

    MDAnalysis AtomGroup queries use local positions. Parent membership,
    atom labels, formal charges and vectors follow the view, including
    repeated atoms. ``bonded_atoms`` lists all local occurrences of each
    neighbor. ``bonded_atom_pairs`` requires one local position for each
    requested bond endpoint. Use a view with unique atoms for such pairs.

    On ParmEd Structure and GromacsTopologyFile, ``atom_type`` gives the
    element and ``atom_ff_type`` gives the stored force-field label. Use
    ``element="bond"`` with ``bonded_atom_pairs=True`` for endpoints in
    retained bond order. A system query for ``b_factor`` returns the per-atom
    values over the selected structures in squared length units.

    An OpenMM PDBFile supplies atom, group and chain counts from its topology.
    On OpenMM CHARMM CRD and GRO readers, ``element="group", atom_index=True``
    returns the source atom positions in each selected group. Consecutive
    records define groups by segment and number in CRD and by number and
    name in GRO. Counts of groups selected through atoms use these positions.

    ``particle_parameters=True`` reads a complete detached mechanical table
    in particle order. It includes ``atom_to_particle`` and ``particle_to_atom``
    (-1 for an extra particle), mass in Da, charge in elementary charge,
    Lennard-Jones sigma in nm and epsilon in kJ/mol. Declared mixing rules,
    exceptions, ordered bonded terms, distance constraints and virtual site
    definitions travel with this table. A missing
    family leaves its coverage unknown. ``n_particles=True``
    counts working particles, including extra ones. Both return None if
    only archived sets or no particle data are available.

    XYZ length quantities expose coordinates at the atom level. Use
    ``element='atom'`` explicitly: the default ``element='system'`` has no XYZ
    coordinate getter and raises NotWithThisFormError. Atom-level results have
    shape (n_structures, n_atoms, 3), including for a single input vector or
    structure. Requested atom and structure positions keep order and repeats.
    An existing coordinate quantity can instead be passed directly as the
    ``coordinates`` value of ``basic.set`` on a mutable molecular system;
    select the intended target structures and preserve the declared atom order.

    H5MSM 0.5 paths retain their file form during queries. Axis counts use
    metadata; dense structural fields read only the requested atom/structure
    positions, including their order and repetitions. Static queries share
    decoded inventory/chemistry within the call without loading coordinate
    series or named interaction observations. Results follow the active
    PyUnitWizard unit policy. Full resident conversion is a separate operation.

    B factors and occupancies on native systems and H5MSM use NaN to mark
    unmeasured entries in a present array. An absent field returns None.
    Occupancy is dimensionless and B factors have squared-length units.

    Scalar mechanics attributes also use Boolean request flags. For example,
    ``constraints=True`` reads the stored policy, while ``constraints=False``
    omits that attribute. A stored Boolean setting is returned as data when
    requested with True; it is not confused with the reader flag. An absent
    setting returns None without filling defaults or constructing an engine
    model. Physical parameter values belong to setters/converters, not flags.

    Complementary mechanics rows must span the same atom axis before
    selection. Matching lengths alone cannot establish atom order.
    A chemical provider owns formal charges even when the accompanying
    mechanical domain has a populated formal-charge annotation.

    Native atom-level group identities preserve missing parent membership as
    None per selected atom when the hierarchy is partially populated. The same
    missing-parent mapping applies to group-based molecule/entity identities.
    A wholly absent group table retains its group-identity None result.
    Present IDs are string labels. Missing ID values (None, pandas.NA and
    numeric NaN) remain None in scalar, flat and nested results. Actual strings
    such as '<NA>', 'None', 'nan' or an empty string remain literal labels.
    This normalizer is shared by native get() methods; it does not invent an ID
    or reinterpret an ID as a positional index.
    Native hierarchical atom-index membership follows the requested source element
    order, including empty elements; atoms without that parent are excluded.

    - Supported molecular-system forms are summarized in :ref:`Introduction_Forms`.
    - Selection strings must follow one of the syntaxes described in
      :ref:`Introduction_Selection`.
    - A request may combine attributes from different element levels when an
      incompatible attribute has exactly one catalog-supported level. MolSysMT
      evaluates that attribute at its supported level and preserves the input
      attribute order. For example, with ``element='atom'``, ``coordinates``
      are evaluated on atoms while ``structure_id`` is evaluated on the system.
      The atom selection is not applied to system-level attributes.
    - Native B factors retain the requested structure order and repetitions,
      including a leading axis of size one for a scalar structure index and
      size zero for an empty selection. B factors carry length-squared units;
      atom queries may additionally select the atom axis.
    - Native Structures and MolSys objects expose stored temperature, potential
      energy, and kinetic energy series. Total energy is returned only when both
      energy components are present. OpenMM Context and Simulation objects expose
      temperature only when their integrator defines it.
    - Native MolSys objects resolve state-dependent atom chemistry,
      components and bonds from ``chemical_state``. Topology supplies stable
      membership and ChemicalStates supplies edges. The default uses the
      reference-state rules. Access is rejected when multiple states exist
      without a reference and no explicit index is supplied.
    - A native group can span several components. Component indices and
      labels follow component position within each group. One known component
      gives a scalar, several give a list and none give None. Per-group
      ``n_components`` counts distinct known rows, including zero.
    - For molecules, entities and chains, component fields are lists per
      selected row, including an empty list for a parent with no known
      members. In the reverse direction, each component retains its atom
      and group lists. A single chain, molecule or entity yields a scalar.
      Counts of molecules and entities cover the union of selected components.
      A MolSysBuilder reads the assignments present before construction.
      Topology alone cannot supply a component axis.
    - A partial native MolSys without topology can still expose its atom count,
      chemical-state inventory, and stored structural series. Attributes that
      require an absent domain return ``None``. Explicit chemical-state
      selection requires a present chemical collection; actual attribute
      delivery still depends on the native domain providers.
    - ``isotope`` is stable atom metadata. Rich bond attributes keep integral
      and fractional order, relationship type, aromaticity, conjugation,
      stereochemistry and reference atoms, direction, component participation,
      and evidence independent.
    - State inventory attributes such as ``chemical_state_index`` and
      ``chemical_state_id`` continue to describe every state even when
      ``chemical_state`` selects one state for other requested attributes.
    - ChemicalStates and ChemicalStatesDict expose stored atom, bond and
      component rows without constructing Topology. On atoms, ``bonded_atoms``
      lists neighbors per selected atom. On components, ``bonded_atom_pairs``
      includes crossing edges and ``inner_bonded_atom_pairs`` requires both
      endpoints in the same component. Read completeness alongside counts.
      Zero stored bonds alone cannot certify complete chemistry. See
      :ref:`user-foundations-native-world-classes-molsysmt-chemicalstates`.
    - Explicit integer state selection accepts ChemicalStates, ChemicalStatesDict, MolSys,
      explicit native domain compositions and H5MSM paths with stored states.
      Topology alone carries no chemistry. Convert other external forms before
      querying a non-reference state.
    - ``chemical_state='structure'`` uses a native MolSys or H5MSM path with
      associated structures. Missing assignments and selections spanning
      multiple states are rejected. The stored reference is unchanged.
    - ``structure_indices`` also scopes internal spatial selections and masks;
      they use the requested structures rather than the entire structural axis.
    - On MDTraj PDB and GRO readers, atom labels and group membership
      refer to the provider topology. With ``element="group"``, request
      ``atom_index=True`` for the source atom positions in each group.
      PDB readers also supply chain rows and the provider's bond pairs.
    - For TRR and H5MD paths, a flat numeric selection without a mask can
      gather coordinates, velocities, time, box and step labels together.
      ``structure_index`` gives source positions and ``structure_id`` gives
      stored steps. Repeated positions count separately on both axes.
      A joint coordinate, time and box query on an MDTraj GRO reader uses
      one private read of the requested series.
    - A single MDTraj HDF5 path or reader can supply selected atom labels,
      coordinates, velocities, time, box and energy fields in one read per
      contiguous structure interval. This applies to flat numeric selections
      without a mask. Repeated positions are restored on both axes. The
      coordinate shape supplies the particle count even without a topology.
      Optional fields absent from the file return ``None``. A borrowed
      reader keeps its position.
    - For a single modular H5MSM path, numeric selections can read atom
      labels, isotope mass numbers and parent fields by row. The parent
      indices, IDs, names and types keep a missing membership as ``None``.
      State-dependent and reverse membership queries can still require
      complete static domains.
    - In a joint query on one OpenMM Context or Simulation, coordinates,
      velocities, time and box fields come from one State. Counts and
      labels stay on their original provider. This covers numeric atom
      selections and masks. A Simulation also evaluates MolSysMT atom
      expressions against its topology and that same snapshot. A new
      call reads the current state again.
    - A native topology with zero groups returns ``None`` for atom-level
      ``group_id``, ``group_name``, and ``group_type`` queries. No group or ligand
      label is invented.
    - Empty native connectivity is valid. With ``element='atom'``, ``n_bonds``
      returns a zero count and ``bond_index`` an empty list for each selected
      atom. With ``element='system'`` (the default), the total bond count is zero.
      This does not establish that chemical connectivity is complete.
    - With ``element='group'``, ``n_bonds`` counts distinct bonds incident on
      each selected group in the selected chemical state. An internal bond
      contributes once; a bond between groups contributes once to each group.
    - For groups, components, molecules, entities and chains, bond fields
      return one row per requested parent in source selection order. An
      internal edge has both endpoints in the same row. Use
      ``inner_bonded_atom_pairs`` to exclude crossing edges, even when both
      parents are selected. The entire system has ``n_inner_bonds == n_bonds``.
    - On an MDTraj topology or trajectory, derived component, molecule
      and entity labels use the complete inventory. With ``element="entity"``,
      ``chain_id`` returns a list of chain IDs per requested entity, including
      repeated positions. For MDTraj and OpenMM, ``n_chains`` at entity
      level counts chains in each of those lists. At component level,
      ``n_chains`` counts chains per component. A bond across groups
      can join two molecules in one component. MDAnalysis queries
      use the inventory of the supplied topology, universe or atom group.
    - With ``element='atom'``, ``bonded_atoms`` and ``inner_bonded_atoms`` on
      native MolSys, MDTraj and OpenMM topologies return one neighbor list
      per selected position, including isolated and repeated atoms. The inner
      list only includes selected neighbors. A pair list records each source
      bond once. For portable counts per atom, take the length of each
      ``bond_index`` or ``inner_bond_index`` row. OpenMM's atom-level
      ``n_bonds`` and ``n_inner_bonds`` count distinct edges in the selection.
    - ``formal_charge`` reads a list of integer charges in elementary charge
      units from the current OpenMM or MDTraj topology. Zero is a known
      value. Unknown charges and unlabelled ``bond_is_aromatic`` entries
      return ``None``. An aromatic bond label supplies no atom assignment.
    - OpenFF ``partial_charge`` queries return an independent quantity in
      elementary charge units. When only some molecules have assignments,
      unassigned atoms read as NaN. When the entire source lacks assignments,
      the result is None. A supplied zero is a known charge.
    - Native ``isotope`` queries return mass numbers as Python integers,
      with ``None`` for unknown entries. The stable inventory supplies these
      values independently of the selected chemical state.
    - Grouped ``bond_order`` and ``bond_type`` follow the incident bond indices.
      Request ``element='bond'`` for flat source annotations. OpenMM and
      MDTraj return their provider labels, including missing entries.
      Native bond types describe chemical relationships and conversion can
      reorder bonds. Match by endpoints when comparing different forms.
    - For a whole H5MSM system, ``inner_bond_index`` returns all stored bond
      positions in the selected chemical state. With an explicit atom selection,
      each selected atom has its own list of incident bonds with both endpoints
      selected. A borrowed legacy handler reads
      the reference state.
    - Form-independent attributes such as box lengths, angles, shape, and volume
      are derived from the box matrix when the source form exposes that matrix
      but does not implement a dedicated getter.
    - Legacy H5MSM 0.3/0.4 files and handlers expose ``structure_index`` from
      metadata without reading dataset payloads. Positions preserve requested
      order and repetitions, independently of stored structure IDs. Empty
      selections return ``[]`` and ``structure_indices=None`` returns ``None``.
      Bounds checks, explicit unit validation and deprecation warnings remain
      active. Stored primary occupancies follow both selected axes.
      Legacy assembly metadata is available directly on the source.
      Dense alternate labels cannot supply individual site observations.
    - Sparse ``alternate_location`` mappings are keyed by integer atom indices
      in the source system. Atom selections filter these keys without renumbering
      them. The outer list follows ``structure_indices``, including repeated
      indices and structures with no alternate sites (empty dictionaries).
      Each entry's ``atom_id`` values remain string labels. An absent
      alternate-location attribute returns ``None``.


    See Also
    --------
    :func:`molsysmt.basic.select`
        Select elements from a molecular system.
    :func:`molsysmt.basic.get_attributes`
        Get the list of available attributes for a molecular system.


    Examples
    --------
    >>> import molsysmt as msm
    >>> from molsysmt import systems
    >>> msm.get(systems['alanine dipeptide']['alanine_dipeptide.h5msm'], structure_indices=0, structure_index=True)
    [0]
    >>> molsys = systems['T4 lysozyme L99A']['181l.h5msm']
    >>> msm.get(molsys, element='group', selection=[10,11,12], n_atoms=True)
    [9, 4, 8]
    >>> msm.get(molsys, element='molecule', selection='molecule_type=="water"', n_molecules=True)
    136
    >>> msm.get(molsys, element='bond', selection=[0,1,2,3,4], bonded_atoms=True)
    [0, 1, 2, 3, 4, 8]
    >>> from molsysmt.native import MolSys, Topology
    >>> molsys = MolSys(n_atoms=3)
    >>> msm.set(molsys, element='atom', formal_charge=[0, -1, 1])
    >>> msm.get(molsys, element='atom', chemical_state=0, formal_charge=True)
    [0, -1, 1]
    >>> msm.set(molsys, element='atom', isotope=[13, None, 2])
    >>> msm.get(molsys, element='atom', isotope=True)[0]
    13
    >>> msm.get(molsys, element='system', n_chemical_states=True,
    ...         reference_chemical_state_index=True)
    [1, 0]
    >>> import numpy as np
    >>> from molsysmt.native import MolSys
    >>> molsys = MolSys(n_atoms=1)
    >>> molsys.structures.coordinates = msm.pyunitwizard.quantity(np.zeros((2, 1, 3)), 'nm')
    >>> msm.get(molsys, structure_chemical_state_index=True)
    [0, 0]
    >>> msm.set(molsys, b_factor=msm.pyunitwizard.quantity([[1], [2]], 'nm**2'))
    >>> selected = msm.get(molsys, structure_indices=[1, 0, 1], b_factor=True)
    >>> msm.pyunitwizard.get_value(selected, to_unit='nm**2').tolist()
    [[2], [1], [2]]


    >>> molsys = MolSys(n_atoms=2)
    >>> msm.get(molsys, element='atom', n_bonds=True)
    [0, 0]
    >>> msm.get(molsys, element='atom', bond_index=True)
    [[], []]
    >>> msm.get(molsys, n_groups=True)
    0
    >>> msm.get(molsys, element='atom', group_name=True) is None
    True
    >>> msm.get(Topology(n_atoms=2), n_bonds=True) is None
    True

    >>> from molsysmt.native import Structures
    >>> molsys = Structures(
    ...     coordinates=msm.pyunitwizard.quantity(np.zeros((1, 3, 3)), 'nm'),
    ...     alternate_location=[{2: {
    ...         'location_id': np.array(['A', 'B']), 'atom_id': [10, 11],
    ...         'occupancy': np.array([0.6, 0.4]),
    ...         'b_factor': msm.pyunitwizard.quantity(np.zeros(2), 'nm**2'),
    ...         'coordinates': msm.pyunitwizard.quantity(np.zeros((2, 3)), 'nm'),
    ...     }}])
    >>> sites = msm.get(molsys, selection=[2], alternate_location=True)
    >>> list(sites[0])
    [2]
    >>> sites[0][2]['atom_id']
    ['10', '11']

    >>> from molsysmt.native import MolecularMechanics
    >>> molsys = MolecularMechanics(constraints='none')
    >>> msm.get(molsys, constraints=True)
    'none'
    >>> msm.get(molsys, constraints=False, output_type='dictionary')
    {}


    .. admonition:: Tutorial with more examples

       See the following tutorial for a practical demonstration of how to use this function,
       along with additional examples:
       :ref:`Tutorial_Get`.

    .. versionadded:: 1.0.0
    """

    return _get(
        molecular_system,
        element=element,
        selection=selection,
        structure_indices=structure_indices,
        mask=mask,
        syntax=syntax,
        get_missing_bonds=get_missing_bonds,
        output_type=output_type,
        chemical_state=chemical_state,
        skip_digestion=skip_digestion,
        **kwargs,
    )


def _get(
    molecular_system,
    element="system",
    selection="all",
    structure_indices="all",
    mask=None,
    syntax="MolSysMT",
    get_missing_bonds=True,
    output_type="values",
    chemical_state="reference",
    skip_digestion=False,
    *,
    _native=None,
    **kwargs,
):
    """Execute a validated query using general or known-native providers."""
    from molsysmt.attribute import (
        attributes,
    )
    from molsysmt.form import _dict_modules

    from .. import get_form, select, where_is_attribute

    if _native is not None:
        get_form = _native.form_of
        select = _native.select
        where_is_attribute = _native.locate
        from functools import partial

        query = partial(_get, _native=_native)
    else:
        query = get
        from molsysmt.native._query_domains import compose_query_domains

        molecular_system = compose_query_domains(molecular_system)
    form = get_form(molecular_system)

    if isinstance(form, (list, tuple)):
        attributes_filter = _dict_modules[form[0]].attributes.copy()
        for aux_form in form[1:]:
            for aux_attribute, aux_bool in _dict_modules[aux_form].attributes.items():
                if aux_bool:
                    attributes_filter[aux_attribute] = True
    else:
        attributes_filter = _dict_modules[form].attributes

    in_attributes = []
    # print(f"DEBUG: get() called with kwargs keys: {list(kwargs.keys())}")
    for key in kwargs.keys():
        if kwargs[key]:
            in_attributes.append(key)
    # print(f"DEBUG: in_attributes resolved: {in_attributes}")

    if not isinstance(molecular_system, (list, tuple)):
        molecular_system = [molecular_system]
        form = [form]

    if not in_attributes:
        return {} if output_type == "dictionary" else []

    # A parsed source may need one joint inventory and chemistry decision
    # before field grouping, including for a single derived field.
    if _native is None and len(molecular_system) == 1:
        resolve = getattr(_dict_modules[form[0]], "_native_for_get", None)
        if resolve is not None and all(
            attributes_filter[name] for name in in_attributes
        ):
            native = resolve(
                molecular_system[0], in_attributes, get_missing_bonds=get_missing_bonds
            )
            if native is not None:
                return query(
                    native,
                    element=element,
                    selection=selection,
                    structure_indices=structure_indices,
                    mask=mask,
                    syntax=syntax,
                    chemical_state=chemical_state,
                    get_missing_bonds=get_missing_bonds,
                    output_type=output_type,
                    skip_digestion=True,
                    **kwargs,
                )

        if not get_missing_bonds:
            from molsysmt._private.conversion_route import OPENMM_INVENTORIES

            if form[0] in OPENMM_INVENTORIES:
                from molsysmt.form.openmm_Topology._declared import declared_query

                values = declared_query(
                    molecular_system[0],
                    form[0],
                    in_attributes,
                    attributes_filter,
                    element=element,
                    selection=selection,
                    mask=mask,
                    structure_indices=structure_indices,
                    syntax=syntax,
                    chemical_state=chemical_state,
                )
                if values is not None:
                    if output_type == "dictionary":
                        return values
                    rows = list(values.values())
                    return rows[0] if len(rows) == 1 else rows

    # A file provider can gather a whole request before element grouping
    # separates particle arrays from the time and cell on the same records.
    if (
        _native is None
        and len(molecular_system) == 1
        and element in ("atom", "system")
        and mask is None
        and structure_indices is not None
    ):
        project_query = getattr(_dict_modules[form[0]], "_project_numeric_query", None)
        if project_query is not None:
            values = project_query(
                molecular_system[0],
                element,
                selection,
                structure_indices,
                in_attributes,
            )
            if values is not None:
                return _format_query(
                    [values[key] for key in in_attributes], in_attributes, output_type
                )

    if any(attributes[attribute]["runs_on_structures"] for attribute in in_attributes):
        from ._index_validation import validate_structure_indices

        structure_indices = validate_structure_indices(
            molecular_system,
            structure_indices,
            "molsysmt.get",
            count_getter=None if _native is None else _native.count,
        )

    captured = None
    # Split by element only after the provider has captured all live fields.
    # A spatial expression must resolve against the same coordinates.
    if (
        _native is None
        and len(molecular_system) == 1
        and element in ("atom", "system")
        and structure_indices is not None
    ):
        adapter = _dict_modules[form[0]]
        if hasattr(adapter, "_snapshot_for_get"):
            captured, selection, mask = _capture_query(
                adapter,
                molecular_system[0],
                in_attributes,
                element,
                selection,
                structure_indices,
                mask,
                syntax,
                chemical_state,
            )

    attribute_groups = _group_attributes_by_element(element, selection, in_attributes)

    if (
        captured is not None
        or len(attribute_groups) > 1
        or element not in attribute_groups
    ):
        output_dictionary = {}

        for target_element, provider, target_attributes in _query_groups(
            attribute_groups, molecular_system, captured
        ):
            if element == "system" and not is_all(selection):
                use_requested_selection = target_element == "atom"
            else:
                use_requested_selection = target_element == element
            target_selection = selection if use_requested_selection else "all"
            target_mask = mask if use_requested_selection else None
            output_dictionary.update(
                query(
                    provider,
                    element=target_element,
                    selection=target_selection,
                    structure_indices=structure_indices,
                    chemical_state=chemical_state,
                    mask=target_mask,
                    syntax=syntax,
                    get_missing_bonds=get_missing_bonds,
                    output_type="dictionary",
                    skip_digestion=True,
                    **{attribute: True for attribute in target_attributes},
                )
            )

        if output_type == "dictionary":
            return {
                attribute: output_dictionary[attribute] for attribute in in_attributes
            }

        output = [output_dictionary[attribute] for attribute in in_attributes]
        return output[0] if len(output) == 1 else output

    if _native is None and len(form) == 1 and form[0] in RECORD_INVENTORIES:
        from molsysmt.form._sequence_records import check_record_query

        check_record_query(form[0], element, in_attributes)

    if not is_all(selection):
        indices = select(
            molecular_system,
            element=element,
            selection=selection,
            structure_indices=structure_indices,
            chemical_state=chemical_state,
            mask=mask,
            syntax=syntax,
            skip_digestion=True,
        )
    else:
        if (mask is None) or (is_all(mask)):
            indices = "all"
        else:
            indices = select(
                molecular_system,
                element=element,
                selection=mask,
                structure_indices=structure_indices,
                chemical_state=chemical_state,
                syntax=syntax,
                skip_digestion=True,
            )

    # Preserve selected source rows before a full topology conversion.
    if _native is None and len(molecular_system) == 1:
        adapter = _dict_modules[form[0]]
        source_query = getattr(adapter, "_get_on_source_axis", None)
        if source_query is not None:
            fields = source_query(
                molecular_system[0],
                element,
                indices,
                structure_indices,
                chemical_state,
                in_attributes,
            )
            if fields is not None:
                return _format_query(
                    [fields[key] for key in in_attributes], in_attributes, output_type
                )
        project = getattr(adapter, "_get_projected_fields", None) or getattr(
            adapter, "_get_bond_fields", None
        )
        if project is not None:
            fields = project(
                adapter, molecular_system[0], element, indices, in_attributes
            )
            if fields:
                # Resolve additional metadata with the original provider and
                # the same selected rows. The mask has already been applied.
                remaining = {k: True for k in in_attributes if k not in fields}
                if remaining:
                    fields.update(
                        query(
                            molecular_system,
                            element=element,
                            selection=indices,
                            structure_indices=structure_indices,
                            chemical_state=chemical_state,
                            syntax=syntax,
                            get_missing_bonds=get_missing_bonds,
                            output_type="dictionary",
                            skip_digestion=True,
                            **remaining,
                        )
                    )
                if output_type == "dictionary":
                    return {name: fields[name] for name in in_attributes}
                output = [fields[name] for name in in_attributes]
                return output[0] if len(output) == 1 else output

    # A single provider may resolve a system query on the selected source
    # rows before an ordinary pipe materializes the complete trajectory.
    if (
        _native is None
        and len(molecular_system) == 1
        and element == "system"
        and is_all(indices)
    ):
        adapter = _dict_modules[form[0]]
        project = getattr(adapter, "_get_projected_system_attributes", None)
        if project is not None:
            projected = project(
                adapter, molecular_system[0], in_attributes, structure_indices
            )
            if projected is not None:
                if output_type == "dictionary":
                    return {key: projected[key] for key in in_attributes}
                output = [projected[key] for key in in_attributes]
                return output[0] if len(output) == 1 else output

    if _native is None:
        piped_molecular_systems, piped_attributes = _piped_molecular_system(
            molecular_system,
            element,
            in_attributes,
            indices=indices,
            chemical_state=chemical_state,
            get_missing_bonds=get_missing_bonds,
        )
    else:
        piped_molecular_systems, piped_attributes = None, None

    if piped_molecular_systems is None:
        output = []

        for in_attribute in in_attributes:
            if attributes_filter[in_attribute]:
                dict_indices = {}
                if element != "system":
                    if attributes[in_attribute]["runs_on_elements"]:
                        dict_indices["indices"] = indices
                if attributes[in_attribute]["runs_on_structures"]:
                    dict_indices["structure_indices"] = structure_indices

                aux_item, aux_form = where_is_attribute(
                    molecular_system, in_attribute, skip_digestion=True
                )

                if aux_item is None:
                    result = None
                else:
                    getter_name = f"get_{in_attribute}_from_{element}"
                    aux_get = getattr(_dict_modules[aux_form], getter_name, None)
                    if aux_get is None:
                        from molsysmt._private.attribute_derivation import (
                            NOT_DERIVABLE,
                            derive_attribute,
                        )

                        result = derive_attribute(
                            _dict_modules[aux_form],
                            aux_item,
                            in_attribute,
                            element,
                            indices=indices,
                            structure_indices=dict_indices.get(
                                "structure_indices", "all"
                            ),
                        )
                        if result is NOT_DERIVABLE:
                            from molsysmt._private.smonitor import NotWithThisFormError

                            raise NotWithThisFormError(
                                caller="molsysmt.get",
                                form=aux_form,
                                requested_attribute=in_attribute,
                                message=(
                                    f"Form {aux_form!r} declares attribute {in_attribute!r} but "
                                    f"does not implement {getter_name!r}, a registered derivation, "
                                    "or a usable attribute pipe."
                                ),
                            )
                    else:
                        if _native is None:
                            result = aux_get(aux_item, **dict_indices)
                        else:
                            result = aux_get(
                                aux_item, skip_digestion=True, **dict_indices
                            )

                if (result is not None) and in_attribute.endswith("_id"):
                    result = _coerce_ids_to_string(result)
                if in_attribute == "alternate_location" and result is not None:
                    result = _coerce_alternate_location_ids(result)

            else:
                result = None

            output.append(result)

    else:
        output_dictionary = {}

        for aux_molecular_system, aux_attributes in zip(
            piped_molecular_systems, piped_attributes
        ):
            if aux_molecular_system is None:
                aux_molecular_system = molecular_system

            # Inventory-only pipes can deliberately carry zero structures.
            # The source has already resolved the selection on its own axis.
            needs_rows = chemical_state == "structure" or any(
                attributes[name]["runs_on_structures"] for name in aux_attributes
            )
            aux_dict = query(
                aux_molecular_system,
                element=element,
                selection=indices,
                structure_indices=structure_indices if needs_rows else "all",
                chemical_state=chemical_state,
                mask=mask,
                syntax=syntax,
                get_missing_bonds=get_missing_bonds,
                output_type="dictionary",
                skip_digestion=False,
                **{ii: True for ii in aux_attributes},
            )

            output_dictionary.update(aux_dict)

        output = []

        for in_attribute in in_attributes:
            output.append(output_dictionary[in_attribute])

    return _format_query(output, in_attributes, output_type)


def _format_query(output, in_attributes, output_type):
    """Apply the same unit and scalar policy to ordinary and projected reads."""
    import pyunitwizard as puw

    _CANONICAL_UNITS = {
        "coordinates": "nm",
        "box": "nm",
        "box_lengths": "nm",
        "box_angles": "radians",
        "box_volume": "nm**3",
        "velocities": "nm/ps",
        "time": "ps",
        "time_step": "ps",
        "potential_energy": "kJ/mol",
        "kinetic_energy": "kJ/mol",
        "total_energy": "kJ/mol",
        "temperature": "K",
        "b_factor": "nm**2",
    }

    def _standardize(value, attribute):
        if value is None:
            return None
        # Exact built-in scalars cannot carry a unit backend. Keep physical
        # fields on their wrapping path and custom numeric subclasses on the
        # ordinary quantity check.
        if type(value) in (bool, int, float, str) and attribute not in _CANONICAL_UNITS:
            return value
        if puw.is_quantity(value):
            return puw.standardize(value)
        if attribute in _CANONICAL_UNITS:
            return puw.quantity(value, _CANONICAL_UNITS[attribute])
        if attribute in _ATTRIBUTES_WITH_NUMPY_SCALARS:
            return _coerce_native_scalars(value)
        return value

    if output_type == "values":
        if len(output) == 1:
            return _standardize(output[0], in_attributes[0])
        else:
            return [_standardize(val, attr) for val, attr in zip(output, in_attributes)]
    elif output_type == "dictionary":
        return {ii: _standardize(jj, ii) for ii, jj in zip(in_attributes, output)}


# Attributes whose getters assemble Python containers by iterating NumPy arrays, so
# the scalars inside them arrive as `np.int64` or `np.str_` instead of native types.
# `devguide/INTERFACES.md`, *Scalar types in returned values*, requires native scalars
# in Python containers, and this is where that is enforced.
#
# The set is deliberate rather than a blanket pass over every return. Walking a value
# to find out whether it needs fixing costs more than the getter itself where nothing
# does: measured on a 78 974-atom system, normalising the already-clean `atom_index`
# costs 12.4 ms against a 6.1 ms call, while `bonded_atoms` pays 100.7 ms against
# 589.6 ms. Membership is O(1); only the attributes below are walked.
#
# `tests/basic/get/test_native_scalar_delivery.py` sweeps the whole attribute
# catalogue and fails if an attribute outside this set delivers NumPy scalars, so a
# new one cannot be forgotten silently.
_ATTRIBUTES_WITH_NUMPY_SCALARS = frozenset(
    {
        "bonded_atoms",
        "bonded_atom_pairs",
        "inner_bonded_atoms",
        "inner_bonded_atom_pairs",
        "chain_index",
        "chain_name",
        "chain_type",
        "component_index",
        "entity_index",
        "group_index",
        "molecule_index",
        "n_amino_acids",
        "n_dnas",
        "n_ions",
        "n_lipids",
        "n_nucleotides",
        "n_peptides",
        "n_polysaccharides",
        "n_proteins",
        "n_rnas",
        "n_saccharides",
        "n_small_molecules",
        "n_waters",
    }
)


def _coerce_native_scalars(value):
    """Replace NumPy scalars with native Python ones, preserving container and shape.

    `ndarray` and `Quantity` values are returned untouched: NumPy scalars belong
    inside a typed buffer, and those are the numeric magnitudes the rule keeps there.
    """
    if isinstance(value, np.ndarray):
        return value
    if isinstance(value, np.generic):
        return value.item()
    if isinstance(value, list):
        # Parent indices often arrive as a complete column of native integers.
        # Still normalize mixed rows, nested relations and NumPy scalars.
        return [
            item if item is None or type(item) is int else _coerce_native_scalars(item)
            for item in value
        ]
    if isinstance(value, tuple):
        return tuple(_coerce_native_scalars(item) for item in value)
    if isinstance(value, set):
        return {_coerce_native_scalars(item) for item in value}
    if isinstance(value, dict):
        return {
            _coerce_native_scalars(k): _coerce_native_scalars(v)
            for k, v in value.items()
        }
    return value


def _coerce_ids_to_string(value):
    """Normalize present *_id values to strings while preserving missing IDs."""
    import pandas as pd

    if value is None:
        return None
    # Native tables often deliver an entire column of normalized labels.
    # Keep NumPy's conversion for NUL padding and non-Python scalars.
    if type(value) is list and all(
        item is None or (type(item) is str and "\0" not in item) for item in value
    ):
        return value.copy()
    if (
        is_iterable(value)
        and (not isinstance(value, np.ndarray) or value.ndim > 0)
        and any(is_iterable(item) for item in value)
    ):
        return [_coerce_ids_to_string(aux_value) for aux_value in value]
    else:
        # A mixed Python list must not coerce NaN to the literal text 'nan',
        # or integer labels to floats, before missing-value classification.
        arr = np.asarray(value, dtype=object)
        if arr.shape == ():
            if pd.isna(arr.item()):
                return None
            return str(arr.astype(str))
        else:
            if arr.dtype.kind in "Of" and np.any(pd.isna(arr)):
                missing = pd.isna(arr)
                normalized = np.empty(arr.shape, dtype=object)
                normalized[missing] = None
                normalized[~missing] = arr[~missing].astype(str)
                return normalized.tolist()
            return arr.astype(str).tolist()


def _coerce_alternate_location_ids(value):
    """Normalize atom ID labels without changing source atom-index keys."""
    output = []
    for structure_dict in value:
        if structure_dict is None:
            output.append(structure_dict)
            continue
        new_struct = {}
        for key, entry in structure_dict.items():
            new_entry = dict(entry)
            if "atom_id" in new_entry:
                new_entry["atom_id"] = _coerce_ids_to_string(new_entry["atom_id"])
            new_struct[key] = new_entry
        output.append(new_struct)
    return output


def _capture_query(
    adapter, item, names, element, selection, structures, mask, syntax, chemical_state
):
    """Resolve supported atom expressions on the same snapshot as the data."""
    expressions = [
        value
        for value in (selection, mask)
        if isinstance(value, str) and not is_all(value)
    ]
    if expressions:
        if syntax != "MolSysMT" or (element == "system" and is_all(selection)):
            return None, selection, mask
    elif len(names) == 1:
        return None, selection, mask

    captured = adapter._snapshot_for_get(item, names, expressions=expressions)
    if captured is None or not expressions:
        return captured, selection, mask

    from .. import select

    rows = select(
        adapter._selection_from_snapshot(item, captured[0]),
        element="atom",
        selection=selection,
        structure_indices=structures,
        chemical_state=chemical_state,
        mask=mask,
        syntax=syntax,
        skip_digestion=True,
    )
    return captured, rows, None


def _query_groups(groups, molecular_system, captured):
    """Keep a single snapshot across element groups without moving static fields."""
    for element, names in groups.items():
        if captured is None:
            yield element, molecular_system, names
            continue
        snapshot, live = captured
        if selected := [name for name in names if name in live]:
            yield element, [snapshot], selected
        if remaining := [name for name in names if name not in live]:
            yield element, molecular_system, remaining


def _group_attributes_by_element(element, selection, in_attributes):
    """Group attributes by an unambiguous catalog-compatible element."""
    from molsysmt.attribute import attributes

    output = {}
    atom_selection_from_system = element == "system" and not is_all(selection)

    for attribute in in_attributes:
        supported_elements = attributes[attribute]["get_from"]
        target_element = element

        if atom_selection_from_system and "atom" in supported_elements:
            target_element = "atom"
        elif supported_elements and element not in supported_elements:
            if attribute in ("bond_order", "bond_type"):
                # Keep the original flat bond view for system and atom requests.
                target_element = "bond"
            elif len(supported_elements) == 1:
                target_element = supported_elements[0]

        output.setdefault(target_element, []).append(attribute)

    return output


def _piped_molecular_system(
    molecular_system,
    element,
    in_attributes,
    *,
    indices="all",
    chemical_state="reference",
    get_missing_bonds=True,
):
    """Resolve piped attributes across items for get(); returns tuple (item, attribute list) or (None, None)."""

    from molsysmt.attribute import (
        attributes,
        bonds_are_required_to_get_attribute,
        is_structural_attribute,
        is_topological_attribute,
    )
    from molsysmt.form import _dict_modules

    from .. import convert, get_form, where_is_attribute

    topological_pipes = {}
    structural_pipes = {}
    any_pipes = {}

    form = get_form(molecular_system)

    if not isinstance(molecular_system, (list, tuple)):
        molecular_system = [molecular_system]
        form = [form]

    # Inferring edges in a deposited structure can also create a molecule
    # inventory. Only graph queries should see that reconstruction.
    if len(form) == 1:
        adapter = _dict_modules[form[0]]
        graph_pipe = getattr(adapter, "piped_graph_attribute", None)
        if graph_pipe is not None:
            graph = [
                key
                for key in in_attributes
                if adapter.attributes.get(key, False)
                and bonds_are_required_to_get_attribute(
                    key, element, skip_digestion=True
                )
            ]
            if graph:
                needs_rows = chemical_state == "structure" or any(
                    attributes[name]["runs_on_structures"] for name in graph
                )
                native = convert(
                    molecular_system[0],
                    to_form=graph_pipe,
                    structure_indices="all" if needs_rows else [],
                    get_missing_bonds=get_missing_bonds,
                    skip_digestion=True,
                )
                other = [key for key in in_attributes if key not in graph]
                if other:
                    return [native, None], [graph, other]
                return [native], [graph]

    # A form can prove that this particular bulk query reads stored fields.
    # Retain its ordinary conversion pipes for derived or defaulted values.
    if len(in_attributes) > 1 and all(
        (probe := getattr(_dict_modules[aux_form], "_can_get_without_conversion", None))
        is not None
        and probe(item, element, in_attributes, indices)
        for item, aux_form in zip(molecular_system, form)
    ):
        return None, None

    for aux_form in form:
        topological_pipes[aux_form] = getattr(
            _dict_modules[aux_form], "piped_topological_attribute"
        )
        structural_pipes[aux_form] = getattr(
            _dict_modules[aux_form], "piped_structural_attribute"
        )
        any_pipes[aux_form] = getattr(_dict_modules[aux_form], "piped_any_attribute")

    not_piped = (
        all([ii is None for ii in topological_pipes.values()])
        & all([ii is None for ii in structural_pipes.values()])
        & all([ii is None for ii in any_pipes.values()])
    )

    single_attribute_has_direct_getter = False
    if len(in_attributes) == 1:
        in_attribute = next(iter(in_attributes))
        _, aux_form = where_is_attribute(
            molecular_system, in_attribute, skip_digestion=True
        )
        if aux_form is not None:
            getter_name = f"get_{in_attribute}_from_{element}"
            single_attribute_has_direct_getter = (
                getattr(_dict_modules[aux_form], getter_name, None) is not None
            )
            if not single_attribute_has_direct_getter:
                from molsysmt._private.attribute_derivation import can_derive_attribute

                single_attribute_has_direct_getter = can_derive_attribute(
                    _dict_modules[aux_form],
                    in_attribute,
                    element,
                )

    if not_piped or single_attribute_has_direct_getter:
        return None, None

    else:
        aux_topological_attributes = []
        aux_topological_pipes = []
        aux_structural_attributes = []
        aux_structural_pipes = []
        aux_any_pipes = []

        bonds_required_by_attributes = False

        for in_attribute in in_attributes:
            # A converter can generate labels absent from every input. Leave
            # those fields on the original source, as for a single getter.
            if not any(
                _dict_modules[f].attributes.get(in_attribute, False) for f in form
            ):
                continue
            bonds_required_by_attributes += bonds_are_required_to_get_attribute(
                in_attribute, element, skip_digestion=True
            )
            if is_topological_attribute(in_attribute, skip_digestion=True):
                aux_topological_attributes.append(in_attribute)
                _, aux_form = where_is_attribute(
                    molecular_system, in_attribute, skip_digestion=True
                )
                if aux_form is not None:
                    if topological_pipes[aux_form] is not None:
                        if topological_pipes[aux_form] not in aux_topological_pipes:
                            aux_topological_pipes.append(topological_pipes[aux_form])
                    if any_pipes[aux_form] is not None:
                        if any_pipes[aux_form] not in aux_any_pipes:
                            aux_any_pipes.append(any_pipes[aux_form])
            elif is_structural_attribute(in_attribute, skip_digestion=True):
                _, aux_form = where_is_attribute(molecular_system, in_attribute)
                aux_structural_attributes.append(in_attribute)
                if aux_form is not None:
                    if structural_pipes[aux_form] is not None:
                        if structural_pipes[aux_form] not in aux_structural_pipes:
                            aux_structural_pipes.append(structural_pipes[aux_form])
                    if any_pipes[aux_form] is not None:
                        if any_pipes[aux_form] not in aux_any_pipes:
                            aux_any_pipes.append(any_pipes[aux_form])

        n_top_pipes = len(aux_topological_pipes)
        n_str_pipes = len(aux_structural_pipes)
        n_any_pipes = len(aux_any_pipes)

        n_top_atts = len(aux_topological_attributes)
        n_str_atts = len(aux_structural_attributes)

        output_systems = []
        output_attributes = []

        # A separate topology pipe reads the same inventory whether the
        # caller also requests a structural field or not. Keep structures
        # only when an explicit state association needs them.
        metadata_options = (
            {"structure_indices": []}
            if aux_topological_pipes == ["molsysmt.MolSys"]
            and chemical_state != "structure"
            else {}
        )

        if n_top_pipes == 0 and n_str_pipes == 0 and n_any_pipes == 0:
            output_systems = None
            output_attributes = None

        elif n_top_atts > 0 and n_str_atts == 0:
            if n_top_pipes == 1:
                aux_molecular_system = convert(
                    molecular_system,
                    to_form=aux_topological_pipes[0],
                    get_missing_bonds=bonds_required_by_attributes,
                    skip_digestion=True,
                    **metadata_options,
                )

            else:
                aux_molecular_system = convert(
                    molecular_system,
                    to_form="molsysmt.Topology",
                    get_missing_bonds=bonds_required_by_attributes,
                    skip_digestion=True,
                )

            output_systems.append(aux_molecular_system)
            output_attributes.append(aux_topological_attributes)

        elif n_top_atts == 0 and n_str_atts > 0:
            if n_str_pipes == 1:
                aux_molecular_system = convert(
                    molecular_system,
                    to_form=aux_structural_pipes[0],
                    skip_digestion=True,
                )

            else:
                aux_molecular_system = convert(
                    molecular_system, to_form="molsysmt.Structures", skip_digestion=True
                )

            output_systems.append(aux_molecular_system)
            output_attributes.append(aux_structural_attributes)

        else:
            if n_any_pipes == 1:
                aux_molecular_system = convert(
                    molecular_system,
                    to_form=aux_any_pipes[0],
                    get_missing_bonds=bonds_required_by_attributes,
                    skip_digestion=True,
                )

                output_systems.append(aux_molecular_system)
                output_attributes.append(
                    aux_topological_attributes + aux_structural_attributes
                )

            elif n_any_pipes > 1:
                aux_molecular_system = convert(
                    molecular_system,
                    to_form="molsysmt.MolSys",
                    get_missing_bonds=bonds_required_by_attributes,
                    skip_digestion=True,
                )

                output_systems.append(aux_molecular_system)
                output_attributes.append(
                    aux_topological_attributes + aux_structural_attributes
                )

            elif n_any_pipes == 0:
                if n_top_pipes == 1:
                    aux_molecular_system = convert(
                        molecular_system,
                        to_form=aux_topological_pipes[0],
                        get_missing_bonds=bonds_required_by_attributes,
                        skip_digestion=True,
                        **metadata_options,
                    )

                elif n_top_pipes > 1:
                    aux_molecular_system = convert(
                        molecular_system,
                        to_form="molsysmt.Topology",
                        get_missing_bonds=bonds_required_by_attributes,
                        skip_digestion=True,
                    )

                else:
                    aux_molecular_system = None

                output_systems.append(aux_molecular_system)
                output_attributes.append(aux_topological_attributes)

                if n_str_pipes == 1:
                    aux_molecular_system = convert(
                        molecular_system,
                        to_form=aux_structural_pipes[0],
                        skip_digestion=True,
                    )

                elif n_str_pipes > 1:
                    aux_molecular_system = convert(
                        molecular_system,
                        to_form="molsysmt.Structures",
                        skip_digestion=True,
                    )

                else:
                    aux_molecular_system = None

                output_systems.append(aux_molecular_system)
                output_attributes.append(aux_structural_attributes)

    if output_systems is not None:
        covered = {attribute for group in output_attributes for attribute in group}
        remaining = [
            attribute for attribute in in_attributes if attribute not in covered
        ]
        if remaining:
            # Reduced topology/structure pipes cannot deliver other domains.
            # Query them on the original source instead of omitting their keys.
            output_systems.append(None)
            output_attributes.append(remaining)

    return output_systems, output_attributes
