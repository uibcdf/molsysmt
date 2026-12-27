from smonitor import signal

from molsysmt._private.argdigest import arg_digest
from molsysmt._recorda import captures_outputs, record_structure_join, recorded_call


@signal(tags=["api", "structure"])
@recorded_call("molsysmt.concatenate_structures", "structure_concatenation")
@arg_digest()
def concatenate_structures(
    molecular_systems,
    selections="all",
    structure_indices="all",
    to_form=None,
    syntax="MolSysMT",
    attribute_policy="intersection",
    skip_digestion=False,
    *,
    return_recorda=False,
):
    """
    Concatenating structures from a list of molecular systems into a single molecular system.

    This function collects structures from several molecular systems and returns a new
    molecular system whose structural dimension is the concatenation of the selected structures.
    All participating systems must be aligned in atom count and ordering over the chosen selections;
    use `selections` to provide per-system matching subsets when needed. Optionally, select specific
    structures from each input with `structure_indices`.


    Parameters
    ----------
    molecular_systems : list or tuple of molecular systems
        Molecular systems to inspect or combine in their given order.
    selections : str, list, tuple, or numpy.ndarray, default='all'
        Atom selection shared by the inputs or one selection per molecular system.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Structure indices (0-based) to include or process.
    to_form : str, list of str, or None, default=None
        Target molecular-system form; `None` preserves or infers the input form.
    syntax : str, default='MolSysMT'
        Selection syntax used to evaluate `selection` (e.g., 'MolSysMT', 'MDTraj').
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
    molecular system
        New molecular system containing the concatenated structures. The topology is inherited
        from the first item in `molecular_systems`. The output form is controlled by `to_form`
        (or inherited if `None`).
        With `return_recorda=True`, return the ordinary result and the record as a pair.

    Raises
    ------
    NotSupportedFormError
        If any input system is provided in an unsupported form.
    ArgumentError
        If input values are invalid or inconsistent.


    Notes
    -----
    - Supported molecular-system forms are summarized in :ref:`Introduction_Forms`.
    - Selection strings must follow one of the syntaxes described in
      :ref:`Introduction_Selection`.
    - All systems must be consistent in **number and ordering of atoms** over the final selections.
      Use `selections` to align subsets when needed.
    - Structural attributes concatenated include `coordinates`, `velocities`, `box`, `time`
      (when available in the inputs).
    - Input topology is optional after the first system establishes the output topology.
      Atom-count and ordering compatibility remain the caller's responsibility.
    - A native target with one chemical state associates new structures with that state
      implicitly. Multi-state targets preserve compatible explicit associations and use an
      unknown association only when the incoming state cannot be determined.
    - Lists and tuples always express per-system intent. Use a NumPy array or range when one
      index collection should be applied to every system.


    See Also
    --------
    :func:`molsysmt.basic.select` :
        Select elements from a molecular system.
    :func:`molsysmt.basic.append_structures` :
        Append structures from one molecular system to another.


    Examples
    --------
    >>> import molsysmt as msm
    >>> from molsysmt import systems
    >>> A = msm.convert(systems['alanine dipeptide']['alanine_dipeptide.h5msm'])
    >>> B = msm.structure.translate(A, translation='[0.1, 0.1, 0.1] nanometers')
    >>> C = msm.concatenate_structures([A, B])
    >>> msm.get(C, n_structures=True)
    2


    .. admonition:: Tutorial with more examples

       See the following tutorial for a practical demonstration of how to use this function,
       along with additional examples:
       :ref:`Tutorial_Concatenate_structures`.

    .. versionadded:: 1.0.0
    """

    from molsysmt._private.smonitor import ArgumentLengthError

    from . import append_structures, convert, extract, get_form

    n_molecular_systems = len(molecular_systems)

    if not isinstance(selections, (list, tuple)):
        selections = [selections for ii in range(n_molecular_systems)]
    elif len(selections) != n_molecular_systems:
        raise ArgumentLengthError(
            argument="selections",
            expected=n_molecular_systems,
            actual=len(selections),
            caller="molsysmt.basic.concatenate_structures",
        )

    if not isinstance(structure_indices, (list, tuple)):
        structure_indices = [structure_indices for ii in range(n_molecular_systems)]
    elif len(structure_indices) != n_molecular_systems:
        raise ArgumentLengthError(
            argument="structure_indices",
            expected=n_molecular_systems,
            actual=len(structure_indices),
            caller="molsysmt.basic.concatenate_structures",
        )

    if to_form is None:
        to_molecular_system = extract(
            molecular_systems[0],
            selection=selections[0],
            structure_indices=structure_indices[0],
        )
    else:
        to_molecular_system = convert(
            molecular_systems[0],
            to_form=to_form,
            selection=selections[0],
            structure_indices=structure_indices[0],
        )

    for aux_molecular_system, aux_selection, aux_structure_indices in zip(
        molecular_systems[1:], selections[1:], structure_indices[1:]
    ):
        append_structures(
            to_molecular_system,
            aux_molecular_system,
            selection=aux_selection,
            structure_indices=aux_structure_indices,
            syntax=syntax,
            in_place=True,
            attribute_policy=attribute_policy,
            skip_digestion=True,
        )

    if captures_outputs():
        record_structure_join(
            [to_molecular_system],
            [get_form(to_molecular_system)],
            attribute_policy=attribute_policy,
            n_inputs=n_molecular_systems,
        )
    return to_molecular_system
