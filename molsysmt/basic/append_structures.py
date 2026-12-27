from smonitor import signal

from molsysmt._private.argdigest import arg_digest
from molsysmt._private.smonitor import ArgumentError, StructuralInconsistencyError
from molsysmt._recorda import (
    captures_outputs,
    record_selection,
    record_structure_join,
    recorded_call,
)


@signal(tags=["api", "structure"])
@recorded_call("molsysmt.append_structures", "structure_append")
@arg_digest()
def append_structures(
    to_molecular_system,
    from_molecular_system,
    selection="all",
    structure_indices="all",
    syntax="MolSysMT",
    in_place=False,
    attribute_policy="intersection",
    skip_digestion=False,
    *,
    return_recorda=False,
):
    """
    Appending structures from one molecular system into another.

    This function appends structural information (coordinates, box dimensions, velocities, etc.)
    from a source molecular system (`from_molecular_system`) into a target molecular system
    (`to_molecular_system`). The result is a molecular system with additional structures
    (frames or conformations).

    The appended structures must correspond to the same number and ordering of atoms as the
    target system. The source does not need to provide topology; coordinate-only forms such as
    XTC, DCD, and XYZ are accepted. If the number of atoms differs, a selection of atoms from
    the source system must be provided using the `selection` argument. Matching atom ordering
    is the caller's responsibility when the source has no topology.

    Native MolSys and Structures targets preserve named structure columns from
    native and H5MSM sources, with explicit coverage for missing rows. A source
    with named columns requires one of these target forms.

    By default, this function returns a new molecular system. Pass
    `in_place=True` to append directly to the target.


    Parameters
    ----------
    to_molecular_system : molecular system
        Target molecular system that receives the added elements or structures.
    from_molecular_system : molecular system
        Source molecular system providing the elements or structures to add.
    selection : str, list, tuple, or numpy.ndarray, default='all'
        Selection string or boolean/integer array specifying elements.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Structure indices (0-based) to include or process.
    syntax : str, default='MolSysMT'
        Selection syntax used to evaluate `selection` (e.g., 'MolSysMT', 'MDTraj').
    in_place : bool, default=False
        Whether to modify the target. In-place appending requires a single
        writable destination.
    attribute_policy : {'intersection', 'strict'}, default='intersection'
        Native targets retain shared fields under 'intersection'. Use 'strict' to
        reject missing fields. Temperature, potential energy and kinetic energy
        follow the selected structure order, including repeated indices.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.
    return_recorda : bool, default=False
        Request a Recorda operation record with the effective attribute policy
        and a summary of the resulting native observables.

    Returns
    -------
    molecular system or None
        If `in_place=True`, returns `None` and modifies `to_molecular_system` directly.
        If `in_place=False`, returns a new molecular system (same form as the input) with the appended structures.
        With `return_recorda=True`, return the ordinary result and the record as a pair.

    Raises
    ------
    NotSupportedFormError
        If either molecular system is not provided in a supported form.
    ArgumentError
        If in-place appending is requested for multiple target items.
    StructuralInconsistencyError
        If atom counts differ, structural axes are inconsistent, or strict policy
        rejects one-sided attributes.
    SyntaxError
        If the selection syntax is not recognized.


    Notes
    -----
    - All forms listed in :ref:`Introduction_Forms` are accepted for both source and target systems.
    - Selection strings must follow one of the syntaxes described in
      :ref:`Introduction_Selection`.
    - Source topology is optional. Atom-count compatibility is always required, while chemical
      identity is not inferred from coordinates alone.
    - A target with one chemical state associates new structures with that state implicitly.
      Multi-state targets preserve explicit source associations when inventories match and use
      an unknown association only when the incoming state cannot be determined.
    - Native declared inventories compare ordered values, including equivalent
      object-backed and nullable string storage after H5MSM/dictionary recovery.
      This does not coerce numbers into labels or ignore missing values, changed
      assignments, bonds, completeness or state/reference order. The comparison
      does not modify either input's stored tables.


    See Also
    --------
    :func:`molsysmt.basic.select` :
        Select atoms from a molecular system.
    :func:`molsysmt.basic.concatenate_structures` :
        Concatenate structures from multiple molecular systems into one.
    :func:`molsysmt.basic.add` :
        Adding elements from one molecular system into another.
    :func:`molsysmt.basic.merge` :
        Merge multiple molecular systems into one.


    Examples
    --------
    >>> import molsysmt as msm
    >>> from molsysmt import systems
    >>> molsys_A = msm.convert(systems['alanine dipeptide']['alanine_dipeptide.h5msm'])
    >>> molsys_B = msm.structure.translate(molsys_A, translation='[0.1, 0.1, 0.1] nanometers')
    >>> msm.get(molsys_A, n_structures=True)
    1
    >>> msm.append_structures(molsys_A, molsys_B, in_place=True)
    >>> msm.get(molsys_A, n_structures=True)
    2


    .. admonition:: Tutorial with more examples

       See the following tutorial for a practical demonstration of how to use this function,
       along with additional examples: :ref:`Tutorial_Append_structures`.

    .. versionadded:: 1.0.0
    """

    from molsysmt.form import _dict_modules

    from . import copy, extract, get, get_form

    _input_was_sequence = isinstance(to_molecular_system, (list, tuple))
    if in_place and _input_was_sequence and len(to_molecular_system) != 1:
        raise ArgumentError(
            "to_molecular_system",
            caller="molsysmt.basic.append_structures",
            message=(
                "In-place appending requires a single writable destination. "
                "Pass the writable item, assemble a single MolSys with convert, "
                "or use in_place=False for independent results."
            ),
        )
    if not in_place:
        to_molecular_system = copy(to_molecular_system)

    if not _input_was_sequence:
        to_molecular_system = [to_molecular_system]

    to_forms = get_form(to_molecular_system)
    from_form = get_form(from_molecular_system)
    native_forms = ("molsysmt.MolSys", "molsysmt.Structures")
    source_has_columns = False
    if from_form in native_forms:
        structures = (
            from_molecular_system.structures
            if from_form == "molsysmt.MolSys"
            else from_molecular_system
        )
        source_has_columns = structures is not None and bool(structures.column_names)
    elif from_form == "file:h5msm":
        from molsysmt._private.h5msm_storage.structure_columns import file_has_columns

        source_has_columns = file_has_columns(from_molecular_system)
    if source_has_columns and any(form not in native_forms for form in to_forms):
        raise StructuralInconsistencyError(
            reason="Appending named structure columns requires a native MolSys or Structures target.",
            caller="molsysmt.basic.append_structures",
        )

    coordinates, velocities, b_factor, occupancy, alternate_location = get(
        from_molecular_system,
        element="atom",
        selection=selection,
        syntax=syntax,
        structure_indices=structure_indices,
        coordinates=True,
        velocities=True,
        b_factor=True,
        occupancy=True,
        alternate_location=True,
        skip_digestion=True,
    )

    (
        structure_id,
        time,
        box,
        temperature,
        potential_energy,
        kinetic_energy,
    ) = get(
        from_molecular_system,
        element="system",
        structure_indices=structure_indices,
        syntax=syntax,
        structure_id=True,
        time=True,
        box=True,
        temperature=True,
        potential_energy=True,
        kinetic_energy=True,
        skip_digestion=True,
    )

    if coordinates is not None:
        n_source_atoms = coordinates.shape[1]
    elif velocities is not None:
        n_source_atoms = velocities.shape[1]
    else:
        atom_indices = get(
            from_molecular_system,
            element="atom",
            selection=selection,
            syntax=syntax,
            atom_index=True,
            skip_digestion=True,
        )
        n_source_atoms = len(atom_indices)

    selected_structures = None
    for aux_to_item, aux_to_form in zip(to_molecular_system, to_forms):
        n_target_atoms = get(
            aux_to_item,
            element="system",
            n_atoms=True,
            skip_digestion=True,
        )
        if n_source_atoms != n_target_atoms:
            raise StructuralInconsistencyError(
                reason=(
                    f"Selected source atoms ({n_source_atoms}) do not match target "
                    f"n_atoms ({n_target_atoms}). Adjust `selection` or ensure the "
                    "source structures use the target atom ordering."
                ),
                caller="molsysmt.basic.append_structures",
            )

        if aux_to_form == "molsysmt.MolSys" and from_form == "molsysmt.MolSys":
            source = extract(
                from_molecular_system,
                selection=selection,
                structure_indices=structure_indices,
                syntax=syntax,
                to_form="molsysmt.MolSys",
                skip_digestion=True,
            )
            aux_to_item.append_structures(
                source,
                attribute_policy=attribute_policy,
                skip_digestion=True,
            )
            continue

        if source_has_columns:
            if selected_structures is None:
                selected_structures = extract(
                    from_molecular_system,
                    selection=selection,
                    structure_indices=structure_indices,
                    syntax=syntax,
                    to_form="molsysmt.Structures",
                    skip_digestion=True,
                )
            if aux_to_form == "molsysmt.MolSys":
                aux_to_item._append_structure_payload(
                    source_structures=selected_structures,
                    attribute_policy=attribute_policy,
                )
            else:
                aux_to_item.append_structures(
                    selected_structures,
                    attribute_policy=attribute_policy,
                    skip_digestion=True,
                )
            continue

        kwargs = {
            "structure_id": structure_id,
            "time": time,
            "coordinates": coordinates,
            "box": box,
            "velocities": velocities,
        }
        if aux_to_form in {
            "molsysmt.MolSys",
            "molsysmt.Structures",
            "molsysmt.StructuresDict",
        }:
            kwargs.update(
                {
                    "temperature": temperature,
                    "potential_energy": potential_energy,
                    "kinetic_energy": kinetic_energy,
                    "b_factor": b_factor,
                    "alternate_location": alternate_location,
                    "occupancy": occupancy,
                    "attribute_policy": attribute_policy,
                }
            )
        _dict_modules[aux_to_form].append_structures(aux_to_item, **kwargs)

    if captures_outputs():
        record_selection("source_axis", structure_indices=structure_indices)
        record_structure_join(
            to_molecular_system,
            to_forms,
            attribute_policy=attribute_policy,
            in_place=in_place,
            source_form=from_form,
            n_source_atoms=int(n_source_atoms),
            source_observables=[
                name
                for name, series in (
                    ("temperature", temperature),
                    ("potential_energy", potential_energy),
                    ("kinetic_energy", kinetic_energy),
                )
                if series is not None
            ],
        )

    if not in_place:
        return to_molecular_system if _input_was_sequence else to_molecular_system[0]
