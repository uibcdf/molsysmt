import inspect

from smonitor import signal

from molsysmt._private.argdigest import arg_digest
from molsysmt._private.variables import is_all


@signal(tags=["api", "structure"])
@arg_digest()
def add(
    to_molecular_system,
    from_molecular_system,
    selection="all",
    structure_indices="all",
    keep_ids=True,
    in_place=False,
    syntax="MolSysMT",
    attribute_policy="intersection",
    skip_digestion=False,
):
    """
    Adding elements from one molecular system into another.

    This function adds selected elements from a source molecular system (`from_molecular_system`)
    into a target molecular system (`to_molecular_system`). Both systems must be compatible in
    terms of structure count: if the target system contains structural information (e.g., coordinates),
    the source must either match this number of structures or the user must explicitly provide
    `structure_indices` to specify which structures to use during the addition.


    Parameters
    ----------
    to_molecular_system : molecular system
        Target molecular system that receives the added elements or structures.
    from_molecular_system : molecular system
        Source molecular system providing the elements or structures to add.
    selection : str, list, tuple, or numpy.ndarray, default='all'
        Source atom selection. With native topology, unique selected atoms
        are added in ascending source-index order, as in native extraction.
        Repeated source atom indices are rejected.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Structure indices (0-based) to include or process.
    keep_ids : bool, default=True
        Whether to preserve element identifiers from the input systems. Native
        chain IDs are string labels and may coincide between distinct chains.
    in_place : bool, default=False
        Set to True to modify the target system. By default the result is
        independent of the target.
    syntax : str, default='MolSysMT'
        Selection syntax used to evaluate `selection` (e.g., 'MolSysMT', 'MDTraj').
    attribute_policy : str or dict, default='intersection'
        'intersection' drops attributes available in one input and 'strict'
        rejects such losses. Native MolSys and Structures accept a dictionary
        such as {'b_factor': 'preserve', 'occupancy': 'preserve'}. The named
        measurements retain their known values, with NaN for missing entries.
        Other attributes follow 'intersection'.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    molecular system or None
        If `in_place=True`, returns `None` and modifies `to_molecular_system` directly.
        If `in_place=False`, returns a new molecular system (same form as the input) with the added elements.


    Raises
    ------
    NotSupportedFormError
        If any molecular system is provided in an unsupported form.
    ArgumentError
        If any argument has an invalid or inconsistent value.


    Notes
    -----
    - All forms listed in :ref:`Introduction_Forms` are accepted for both source and target systems.
    - Selection strings must follow one of the syntaxes described in
      :ref:`Introduction_Selection`.
    - `add` takes one target and one source. A list is read as one molecular system
      split into complementary items, exactly as :func:`molsysmt.basic.convert` reads
      it, and is assembled before the addition; it is never a sequence of systems to
      add one after another.
    - By default, a one-sided coordinate, velocity, B-factor or occupancy
      series is dropped with a ``StructuralAttributeDropWarning``.
      See `attribute_policy` for other behavior.
    - The target's periodic box, `time`, `structure_id` and `time_step` are preserved:
      adding atoms does not touch the structure axis and does not reinterpret the unit
      cell. A box disagreement is reported with an ``IncompatibleBoxWarning``.
    - `temperature`, `potential_energy` and `kinetic_energy` describe the whole system,
      and the system changes when atoms are added, so they are dropped.
    - Bioassemblies from both systems are combined, with the incoming chain indices
      remapped; a colliding assembly identifier is renamed and reported.
    - Native chain indices are offset independently of their labels. With
      ``keep_ids=True``, explicit chain IDs and names are preserved, including
      duplicate IDs. With ``keep_ids=False``, local chain IDs are regenerated.
    - The same selected source atom map applies to coordinates, chemical
      fields, connectivity and mechanical columns. Bioassembly operations
      survive only when their referenced source chains remain present, with
      remapped chain indices.
      Structure indices retain the supplied order and repetitions.


    See Also
    --------
    :func:`molsysmt.basic.select` :
        Select elements from a molecular system.
    :func:`molsysmt.basic.merge` :
        Merge multiple molecular systems into one.
    :func:`molsysmt.basic.append_structures` :
        Append structures from one system to another.
    :func:`molsysmt.basic.concatenate_structures` :
        Concatenate multiple systems along the structural dimension.


    Examples
    --------
    >>> import molsysmt as msm
    >>> from molsysmt import systems
    >>> molsys_A = msm.convert(systems['alanine dipeptide']['alanine_dipeptide.h5msm'])
    >>> molsys_B = msm.convert(systems['valine dipeptide']['valine_dipeptide.h5msm'])
    >>> msm.get(molsys_A, n_molecules=True)
    1
    >>> msm.add(molsys_A, molsys_B, in_place=True)
    >>> msm.get(molsys_A, n_molecules=True)
    2


    .. admonition:: Tutorial with more examples

       See the following tutorial for a practical demonstration of how to use this function,
       along with additional examples: :ref:`Tutorial_Add`.

    .. versionadded:: 1.0.0
    """

    from molsysmt._private.smonitor import ArgumentError
    from molsysmt.form import _dict_modules

    from . import convert, copy, get_form, select

    # A list is one molecular system split into complementary items, never a sequence of
    # systems to visit. Assembling it here is what keeps `add` reading a list the same
    # way `convert` does.
    if isinstance(to_molecular_system, (list, tuple)):
        if in_place:
            raise ArgumentError(
                "to_molecular_system",
                value=to_molecular_system,
                caller="molsysmt.basic.add",
                message=(
                    "A molecular system given as complementary items cannot be "
                    "grown in place, because the result is a new assembled system. "
                    "Call add with in_place=False."
                ),
            )
        to_molecular_system = convert(to_molecular_system)
    elif not in_place:
        to_molecular_system = copy(to_molecular_system)

    to_form = get_form(to_molecular_system)
    if isinstance(attribute_policy, dict) and to_form not in {
        "molsysmt.MolSys",
        "molsysmt.Structures",
    }:
        raise ArgumentError(
            "attribute_policy",
            caller="molsysmt.basic.add",
            message="Per-attribute preservation requires a native MolSys or Structures target.",
        )

    if is_all(selection):
        atom_indices = selection
    else:
        atom_indices = select(from_molecular_system, selection=selection, syntax=syntax)

    if (
        isinstance(from_molecular_system, (list, tuple))
        or get_form(from_molecular_system) != to_form
    ):
        from_item = convert(
            from_molecular_system,
            to_form=to_form,
            selection=atom_indices,
            structure_indices=structure_indices,
        )
        aux_atom_indices = "all"
        aux_structure_indices = "all"
    else:
        from_item = from_molecular_system
        aux_atom_indices = atom_indices
        aux_structure_indices = structure_indices

    add_function = _dict_modules[to_form].add
    input_arguments = set(inspect.signature(add_function).parameters)

    add_arguments = {}
    if "atom_indices" in input_arguments:
        add_arguments["atom_indices"] = aux_atom_indices
    if "structure_indices" in input_arguments:
        add_arguments["structure_indices"] = aux_structure_indices
    if "keep_ids" in input_arguments:
        add_arguments["keep_ids"] = keep_ids
    if "attribute_policy" in input_arguments:
        add_arguments["attribute_policy"] = attribute_policy

    add_function(to_molecular_system, from_item, **add_arguments)

    if not in_place:
        return to_molecular_system
