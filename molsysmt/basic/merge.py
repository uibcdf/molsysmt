import inspect

from smonitor import signal

from molsysmt._private.argdigest import arg_digest
from molsysmt._private.variables import is_all
from molsysmt._recorda import captures_outputs, record_execution, recorded_call


@signal(tags=["api", "structure"])
@recorded_call("molsysmt.merge", "molecular_merge")
@arg_digest()
def merge(
    molecular_systems,
    selections="all",
    structure_indices="all",
    keep_ids=True,
    syntax="MolSysMT",
    to_form=None,
    skip_digestion=False,
    *,
    return_report=False,
    return_recorda=False,
):
    """
    Merging elements from multiple molecular systems into a new one.

    This function builds a new molecular system by merging selected elements from several
    input systems. All inputs must be compatible in their number of structures; otherwise,
    `structure_indices` must be provided to align the structures that will be merged. You can also
    provide per-system atom selections via `selections`. The output form can be set with
    `to_form` (defaults to the first system’s form).


    Parameters
    ----------
    molecular_systems : list or tuple of molecular systems
        Molecular systems to inspect or combine in their given order.
    selections : str, list, tuple, or numpy.ndarray, default='all'
        Atom selection shared by the inputs or one selection per molecular system.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Structure indices (0-based) to include or process.
    keep_ids : bool, default=True
        Whether to preserve element identifiers from the input systems.
    syntax : str, default='MolSysMT'
        Selection syntax used to evaluate `selection` (e.g., 'MolSysMT', 'MDTraj').
    to_form : str, list of str, or None, default=None
        Target molecular-system form; `None` preserves or infers the input form.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.
    return_report : bool, default=False
        Include source-to-output index pairs per input occurrence. Requires
        resident MolSys inputs with topology and a MolSys output.
    return_recorda : bool, default=False
        Return the ordinary result together with the Recorda operation.

    Returns
    -------
    molecular system or dict or tuple
        New molecular system composed of the selected elements from the inputs. Its form is
        controlled by `to_form` (or inherited from the first input when `None`).
        With a report, the dictionary contains ``molecular_system`` and
        ``report``. Each entry of ``report["occurrences"]`` identifies its
        zero-based input position and lists source and destination indices for
        atoms, groups, chains, molecules and structures. Pairs reference the
        original inputs even when selections omit or reorder elements.


    Raises
    ------
    NotImplementedError
        If a report would require mapping through an unsupported conversion.
    NotSupportedFormError
        If any input molecular system has an unsupported form.
    ArgumentError
        If input arguments are invalid or inconsistent in length or compatibility.
    StructuralInconsistencyError
        If the native inputs cannot align the represented domains or the number
        of selected structures.


    Notes
    -----
    - Supported molecular-system forms are summarized in :ref:`Introduction_Forms`.
    - Selection strings must follow one of the syntaxes described in
      :ref:`Introduction_Selection`.
    - All input systems must be aligned in **number of structures** or explicitly aligned via
      `structure_indices`. Internal conversions are performed when the input forms differ from
      the chosen `to_form`.
    - Lists and tuples always express per-system intent. Use a NumPy array or range when one
      index collection should be applied to every system.
    - Native ``MolSys`` inputs can all omit chemistry or all supply one chemical
      state and a topology each. When chemistry is absent throughout, the
      topology must also be present throughout or absent throughout.
    - For geometry from sources with different domain availability, choose
      ``to_form='molsysmt.Structures'``. Converting that result to ``MolSys``
      leaves topology and chemical states absent. When an explicit atom order
      matters, convert the complete atom axes to ``Structures`` before passing
      the ordered selections to ``merge``. Conversion can use source order for
      atom subsets.
    - Native occupancy follows the selected structure and atom axes. The output
      supplies occupancy when every contributing input supplies it.
    - For native ``MolSys`` or ``MolecularMechanics`` inputs, prepared charge/type
      columns follow the combined selected atom axis. Native charges remain numerical
      values in elementary charge. A column missing from a contributing input is
      cleared with a warning; empty selections do not contribute. Scalar mechanics
      settings come from the first input. Combining inputs or selecting atoms clears
      named charge/type assignment reports with a warning, because they do not describe
      a joint calculation. A single full input retains detached reports.


    See Also
    --------
    :func:`molsysmt.basic.select`
        Select elements from a molecular system.
    :func:`molsysmt.basic.add`
        Add elements from one system to another.
    :func:`molsysmt.basic.append_structures` :
        Append structures from one system to another.
    :func:`molsysmt.basic.concatenate_structures` :
        Concatenate structures across multiple molecular systems.


    Examples
    --------
    >>> import molsysmt as msm
    >>> molsys = msm.systems['alanine dipeptide']['alanine_dipeptide.h5msm']
    >>> molsys_A = msm.convert(molsys)
    >>> molsys_B = msm.structure.translate(molsys_A, translation='[0.1, 0.1, 0.1] nanometers')
    >>> molsys_merged = msm.basic.merge([molsys_A, molsys_B])
    >>> msm.basic.get(molsys_merged, n_peptides=True)
    2
    >>> joined = msm.merge([molsys_A, molsys_A], return_report=True)
    >>> [row["input_index"] for row in joined["report"]["occurrences"]]
    [0, 1]

    >>> from molsysmt.native import Structures
    >>> points = msm.pyunitwizard.quantity([[[0., 0., 0.], [1., 0., 0.]]], 'nm')
    >>> geometry = msm.convert(Structures(coordinates=points), to_form='molsysmt.MolSys')
    >>> combined = msm.merge([geometry, geometry], selections=[[1], [0]])
    >>> msm.get(combined, n_atoms=True), combined.chemical_states is None
    (2, True)

    .. admonition:: Tutorial with more examples

       See the following tutorial for a practical demonstration of how to use this function,
       along with additional examples:
       :ref:`Tutorial_Merge`.

    .. versionadded:: 1.0.0
    """

    from molsysmt._private.smonitor import ArgumentLengthError
    from molsysmt.form import _dict_modules

    from . import convert, get_form, select

    n_molecular_systems = len(molecular_systems)

    if not isinstance(selections, (list, tuple)):
        selections = [selections for ii in range(n_molecular_systems)]
    elif len(selections) != n_molecular_systems:
        raise ArgumentLengthError(
            argument="selections",
            expected=n_molecular_systems,
            actual=len(selections),
            caller="molsysmt.basic.merge",
        )

    if not isinstance(structure_indices, (list, tuple)):
        structure_indices = [structure_indices for ii in range(n_molecular_systems)]
    elif len(structure_indices) != n_molecular_systems:
        raise ArgumentLengthError(
            argument="structure_indices",
            expected=n_molecular_systems,
            actual=len(structure_indices),
            caller="molsysmt.basic.merge",
        )

    aux_molecular_systems = []
    aux_atom_indices = []
    aux_structure_indices = []
    if to_form is None:
        to_form = get_form(molecular_systems[0])
    native = (
        (return_report or captures_outputs())
        and to_form == "molsysmt.MolSys"
        and all(
            get_form(item) == "molsysmt.MolSys" and item.topology is not None
            for item in molecular_systems
        )
    )
    if return_report and not native:
        raise NotImplementedError(
            "Occurrence maps require native MolSys inputs with topology and MolSys output."
        )
    for tmp_molecular_system, tmp_selection, tmp_structure_indices in zip(
        molecular_systems, selections, structure_indices
    ):
        tmp_form = get_form(tmp_molecular_system)
        if tmp_form == to_form:
            aux_molecular_systems.append(tmp_molecular_system)
            if is_all(tmp_selection):
                aux_atom_indices.append(tmp_selection)
            else:
                aux_atom_indices.append(
                    select(
                        tmp_molecular_system,
                        selection=tmp_selection,
                        syntax=syntax,
                        skip_digestion=True,
                    )
                )
            aux_structure_indices.append(tmp_structure_indices)
        else:
            aux = convert(
                tmp_molecular_system,
                to_form=to_form,
                selection=tmp_selection,
                structure_indices=tmp_structure_indices,
                skip_digestion=True,
            )
            aux_molecular_systems.append(aux)
            aux_atom_indices.append("all")
            aux_structure_indices.append("all")

    merge_arguments = {}
    merge_function = _dict_modules[to_form].merge
    input_arguments = set(inspect.signature(merge_function).parameters)

    if "atom_indices" in input_arguments:
        merge_arguments["atom_indices"] = aux_atom_indices

    if "structure_indices" in input_arguments:
        merge_arguments["structure_indices"] = aux_structure_indices

    merge_arguments["skip_digestion"] = True
    if "keep_ids" in input_arguments:
        merge_arguments["keep_ids"] = keep_ids

    if native:
        merge_arguments["return_report"] = True
    output = merge_function(aux_molecular_systems, **merge_arguments)
    if captures_outputs():
        if native:
            from molsysmt.form.molsysmt_MolSys._merge_report import record_merge

            record_merge(output["report"])
        else:
            record_execution(
                "merge",
                n_inputs=n_molecular_systems,
                keep_ids=keep_ids,
                maps="unsupported",
            )
    if native and not return_report:
        return output["molecular_system"]

    return output
