from smonitor import signal

from molsysmt._private.argdigest import arg_digest
from molsysmt._private.chemical_state import resolve_chemical_state
from molsysmt._private.query_readers import with_query_readers


@signal(tags=["api", "get"])
@with_query_readers
@arg_digest()
@resolve_chemical_state(bounded_file_queries=True)
def has_attribute(
    molecular_system,
    attribute,
    include_none=False,
    structure_indices="all",
    chemical_state="reference",
    skip_digestion=False,
):
    """
    Checking whether a molecular system has a specific attribute.

    This function returns `True` if the given attribute is available for the input molecular
    system, and `False` otherwise. Availability depends on the form-specific backend and the global attribute registry.


    Parameters
    ----------
    molecular_system : molecular system
        Molecular system in any supported MolSysMT format.
    attribute : str
        Name of the molecular-system attribute to locate or inspect.
    include_none : bool, default=False
        Whether to include attributes whose value is `None`.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Structure indices (0-based) to include or process.
    chemical_state : {'reference', 'structure'}, int, or None, default='reference'
        Chemical state used to resolve state-dependent attributes.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    bool
        `True` if the attribute is available in the molecular system, `False` otherwise.


    Raises
    ------
    NotSupportedFormError
        If the molecular system has a form that is not supported.
    ArgumentError
        If input arguments are invalid or inconsistent.


    Notes
    -----
    - For PDB identifiers, checking assigned observations retrieves the
      deposited entry. Use ``include_none=True`` for a local check of
      declared support without contacting RCSB.
    - For CIF and BinaryCIF files, the first block supplies the values.
      Use ``include_none=True`` to check support without reading the file.
      A measured occupancy of zero counts as an observation.
    - With complementary forms, a mechanical annotation cannot fill a
      missing formal charge on a provider of chemical assignments.
    - Supported molecular-system forms are summarized in :ref:`Introduction_Forms`.
    - Selection strings must follow one of the syntaxes described in
      :ref:`Introduction_Selection`.
    - For OpenMM and MDTraj topologies, a formal charge, bond order, bond
      type or bond aromaticity is available when at least one entry is
      known. A zero charge and a non-aromatic label both count. Set
      ``include_none=True`` to check support without scanning the values.
    - For native multi-state systems, ``chemical_state`` resolves availability
      without changing the topology's reference state.
    - Explicit integer state selection requires a native chemical-state owner,
      a compatible native composition or an H5MSM 0.5 chemical-state layer.
    - For MDTraj HDF5 files, box fields require stored cell lengths and
      angles. Total energy requires kinetic and potential energy. Atom
      positions and indices remain available without embedded topology.
    - H5MSM 0.5 structural availability uses schema/field metadata without
      loading coordinate series. Static availability uses only the required
      native inventory/chemistry; file handles close on success or failure.
    - For a partial native MolSys, availability depends on the domains that
      are present. A missing topology or structures domain does not count as
      an available attribute even with ``include_none=True``.


    See Also
    --------
    :func:`molsysmt.basic.get_attributes`
        Retrieve the list of available attributes in a molecular system.
    :func:`molsysmt.basic.get`
        Retrieve values of specific attributes from a molecular system.


    Examples
    --------
    >>> import molsysmt as msm
    >>> from molsysmt import systems
    >>> molsys = msm.convert(systems['T4 lysozyme L99A']['181l.h5msm'])
    >>> msm.has_attribute(molsys, 'box')
    True
    >>> msm.has_attribute(molsys, 'forcefield')
    False


    .. admonition:: Tutorial with more examples

       See the following tutorial for a practical demonstration of how to use this function,
       along with additional examples:
       :ref:`Tutorial_Has_attribute`.

    .. versionadded:: 1.0.0
    """

    from molsysmt import get_form
    from molsysmt.form import _dict_modules

    forms_in = get_form(molecular_system)

    if not isinstance(forms_in, (list, tuple)):
        forms_in = [forms_in]
        molecular_system = [molecular_system]

    owners = None
    if attribute == "formal_charge" and len(forms_in) > 1:
        from molsysmt._private.mechanics_parameters import formal_charge_sources

        owners = formal_charge_sources(forms_in)
    output = False

    for form_in, item in zip(forms_in, molecular_system):
        if owners is not None and form_in not in owners:
            continue
        if _dict_modules[form_in].has_attribute(
            item, attribute, include_none=include_none
        ):
            output = True
            break

    return output
