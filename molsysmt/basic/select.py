import errno
from numbers import Integral

import numpy as np
from smonitor import signal

from molsysmt._private.argdigest import arg_digest
from molsysmt._private.chemical_state import resolve_chemical_state
from molsysmt._private.query_readers import with_query_readers
from molsysmt._private.smonitor import (
    ArgumentError,
    NotImplementedMethodError,
    NotSupportedSyntaxError,
    NotWithThisFormError,
)
from molsysmt._private.variables import is_all, is_iterable_of_iterables
from molsysmt._recorda import record_execution, record_selection, recorded_call
from molsysmt.element import _singular_element_to_plural

from ._index_validation import (
    normalize_mask,
    validate_element_indices,
    validate_structure_indices,
)
from .selector import _dict_indices_to_selection, _dict_select


def _is_expression_translation(args, kwargs):
    return (args[0] if args else kwargs.get("molecular_system")) is None


def _project_atom_matches(molecular_system, element, indices):
    """Require a represented relation even when the selection matches no atoms."""
    from molsysmt.basic import get, get_form
    from molsysmt.native._group_hierarchy import known_indices

    field = "inner_bond_index" if element == "bond" else f"{element}_index"
    values = get(
        molecular_system,
        element="atom",
        selection=indices,
        skip_digestion=True,
        **{field: True},
    )
    if values is None and element == "bond":
        # A standalone ChemicalStates supplies source pairs but no per-atom
        # inner_bond_index. Keep its bond positions, including parallel edges.
        from molsysmt.form._bond_projection import atom_bond_indices

        pairs = get(molecular_system, element="bond", bonded_atom_pairs=True)
        if pairs is not None:
            values = atom_bond_indices(pairs, indices, internal=True)
    if values is None:
        raise NotWithThisFormError(
            form=get_form(molecular_system),
            requested_attribute=field,
            caller="molsysmt.select",
        )
    if element == "bond":
        return sorted({int(index) for row in values for index in row})
    return known_indices(values)


def _translate_expression(selection, syntax, to_syntax):
    from .selector._portable import parse_expression, render_expression

    if not isinstance(selection, str):
        raise ArgumentError(
            argument="selection",
            value=selection,
            caller="molsysmt.select",
            message="Selection translation without a molecular system requires an expression string.",
        )
    try:
        result = render_expression(
            parse_expression(selection.strip(), syntax), to_syntax
        )
    except (SyntaxError, ValueError, RecursionError) as error:
        raise ArgumentError(
            argument="selection",
            value=selection,
            caller="molsysmt.select",
            cause=error,
            message=f"Cannot translate the expression from {syntax} to {to_syntax}. {error}",
        ) from error

    record_execution(
        "selection_translation",
        mode="expression",
        profile="portable_atom_predicates",
        input_syntax=syntax,
        output_syntax=to_syntax,
    )
    return result


@signal(tags=["api", "selection"])
@recorded_call(
    "molsysmt.select", "molecular_selection", when=_is_expression_translation
)
@with_query_readers
@arg_digest()
@resolve_chemical_state(bounded_file_queries=True)
def select(
    molecular_system=None,
    selection="all",
    structure_indices="all",
    element="atom",
    mask=None,
    syntax="MolSysMT",
    to_syntax=None,
    chemical_state="reference",
    skip_digestion=False,
    *,
    return_recorda=False,
):
    """
    Selecting elements or translating an atom-selection expression.

    With a molecular system, the query selects elements and returns their
    indices. With a system and ``to_syntax``, the output is an expression for
    those resolved indices. To translate a portable rule for another system,
    supply ``selection``, ``syntax`` and ``to_syntax`` without a molecular system.

    Selection strings must follow one of the syntaxes described in :ref:`Introduction_Selection`.


    Parameters
    ----------
    molecular_system : molecular system or None, default=None
        System on which to evaluate the query. Omit it to translate the rule.
    selection : str, list, tuple, or numpy.ndarray, default='all'
        Selection string or boolean/integer array specifying elements.
        Rule translation requires a string.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Zero-based structure indices to use in geometric queries. For MDAnalysis
        syntax, the default uses the provider's active structure. An explicit
        list requires the same atom matches in every requested structure.
    element : str, default='atom'
        Element whose positions to return ('atom', 'group', 'bond', 'component',
        'molecule', 'chain', 'entity').
    mask : str, list, tuple, numpy.ndarray, or None, default=None
        Boolean mask combined with `selection` when choosing elements.
    syntax : str, default='MolSysMT'
        Selection syntax used to evaluate `selection` (e.g., 'MolSysMT', 'MDTraj').
    to_syntax : str or None, default=None
        Output syntax for the resolved indices or, without a system, the rule.
    chemical_state : {'reference', 'structure'}, int, or None, default='reference'
        Chemical state used to resolve state-dependent attributes.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.
    return_recorda : bool, default=False
        Whether to return the Recorda operation alongside the result.

    Returns
    -------
    list, str, tuple or None
        Selected indices, an expression for those indices, or a translated rule.
        An unset selection on a molecular system can return ``None``.
        With ``return_recorda=True``, returns ``(result, operation_record)``.


    Raises
    ------
    NotSupportedFormError
        Raised if the molecular system is provided in an unsupported form.
    NotWithThisFormError
        Raised when selecting all elements on an unavailable inventory axis.
    ArgumentError
        Raised if a selection cannot be parsed or if an element, mask, or
        structure index is outside the valid range.
    MemoryError
        Raised when selection evaluation exhausts available memory. The original
        exception object and its existing cause are preserved.
    OSError
        Raised unchanged when selection evaluation reports ``errno.ENOMEM``.
        Other parser failures retain the ordinary argument-error diagnostic.


    Notes
    -----
    - All-element selections obtain counts through a direct getter or the
      source form's registered attribute pipe.
    - Supported molecular-system forms are summarized in :ref:`Introduction_Forms`.
    - On an MDAnalysis AtomGroup, MolSysMT predicates return local positions
      for all matching occurrences. A query projected onto bonds keeps the
      retained bonds whose endpoints both match.
    - Selection syntaxes and valid query expressions are described in :ref:`Introduction_Selection`.
    - Syntax support is directional. :func:`molsysmt.supported.syntaxes`
      reports the accepted input and output directions and their scope.
    - Rule translation supports exact uppercase atom and group names, literal
      atom indices and Boolean logic across MolSysMT, MDTraj, MDAnalysis and VMD.
      It uses atom predicates without a mask, selected structures or a specified
      chemical state. See :ref:`Tutorial_Translate_Selection`.
    - MDAnalysis expressions use its native length unit (angstrom) and periodic
      geometry rules with the selected structure's cell. Explicit structure
      selection restores an existing Universe's cursor after evaluation, including
      on error. To obtain different matches per structure, call once per position.
    - An empty result translated to MDTraj matches zero atoms.
    - An output expression preserves membership on a matching index axis.
      Reading it back can sort the indices and remove repetitions. Native
      MolSysMT output addresses the requested element directly. MDAnalysis
      and VMD output address atoms and can project source groups and chains
      onto their atoms. A selected parent without atoms cannot be projected.
    - VMD input supports ``all``, ``none``, atom-index lists and inclusive
      ``to`` ranges, and the portable exact-name and Boolean expressions.
      This subset runs without the VMD program.
    - The selection is always returned as indices corresponding to the specified element level,
      unless a translation to another syntax is explicitly requested via `to_syntax`.
    - A valid ``bonded to`` operand matching no atoms yields an empty selection.
      ``not bonded to`` such an operand retains the left selection. Missing
      chemical information and malformed expressions still raise diagnostics.
    - Explicit element and structure indices are non-negative and range checked.
      Structure bounds are checked for numeric and all-element selections too.
      Supported parser failures are exposed as :class:`molsysmt.ArgumentError`
      while retaining the original exception as their cause.
      Memory exhaustion retains its original ``MemoryError`` or OS ``ENOMEM``
      exception so callers can handle capacity independently of invalid input.
    - With a Biopython Seq or SeqRecord, select groups by original position
      or by the exact one-letter names of a defined sequence.
    - When projecting atom matches onto a parent element, only known parent
      indices contribute. Atoms without a parent at that level add no index.
    - Native atom selections by molecule or entity use declared molecule
      membership, including atoms without a group. A group label requires
      a group assignment.
    - An active mask returns the sorted set intersection with selection.
      Repeated indices in either input do not duplicate or introduce members.
    - MolSysMT syntax treats IDs as exact labels. In equality and membership
      tests, an integer denotes its decimal spelling. Both ``group_id==106``
      and ``group_id in [106]`` match ``"106"``. Quote ``"0106"`` or ``"106A"``
      to match those labels. Numeric ordering such as ``atom_id<10`` uses a
      separate numeric view when all present IDs are integer-like. Otherwise
      it warns and compares strings. Index fields keep positional semantics.
    - Quoted labels and names of ``@variables`` do not request columns.
      Projecting atom matches to bonds or components needs connectivity.
      An available graph can yield an empty selection. A missing graph
      raises an error.
    - Native chemical-state atom attributes, components, and connectivity are
      resolved through ``chemical_state``. Missing values and ambiguous
      multi-state systems raise explicit diagnostics instead of producing an
      empty selection.
    - With ``element='bond'``, MolSysMT predicates over canonical bond
      attributes are evaluated directly and return bond indices.
    - Explicit integer state selection uses MolSysMT syntax with native
      ChemicalStates, ChemicalStatesDict, MolSys, an explicit native domain
      composition or a compatible H5MSM 0.5 path.
    - On H5MSM 0.5, numeric selections read axis metadata. MolSysMT expressions
      use the required static domains, and spatial expressions read only their
      requested structures. External selection backends retain their conversion
      behavior and are not covered by this projected-file guarantee.
    - A structure selection spanning multiple associated states cannot return
      one ordinary atom-index selection and is rejected.


    See Also
    --------
    :func:`molsysmt.basic.get`
        Retrieving attributes of selected elements.


    Examples
    --------
    >>> import molsysmt as msm
    >>> from molsysmt import systems
    >>> molsys = systems['T4 lysozyme L99A']['181l.h5msm']
    >>> msm.basic.select(molsys, element='group', selection='group_name in ["HIS", "THR"]')
    [20, 25, 30, 33, 53, 58, 108, 114, 141, 150, 151, 154, 156]
    >>> msm.select(molsys, 'all bonded to atom_type=="Xe"')
    []
    >>> query = msm.select(molsys, [4, 1, 4], to_syntax='VMD')
    >>> msm.select(molsys, query, syntax='VMD')
    [1, 4]
    >>> query = msm.select(molsys, [2, 0], element='group', to_syntax='MolSysMT')
    >>> msm.select(molsys, query, element='group')
    [0, 2]
    >>> msm.select(selection='atom_name == "CA" and group_name == "GLY"', to_syntax='MDTraj')
    'name CA and resname GLY'

    Chemical-state attributes, such as ``formal_charge``, are also selectable
    when available in the resolved native state.

    >>> states = msm.ChemicalStates(n_atoms=3)
    >>> _ = states.append_state()
    >>> msm.set(states, element='atom', formal_charge=[0, 1, -1])
    >>> msm.select(states, 'formal_charge!=0', chemical_state=0)
    [1, 2]
    >>> states.add_bonds([[0, 1]])
    >>> msm.set(states, element='bond', bond_is_aromatic=[True])
    >>> msm.select(states, 'bond_is_aromatic==True', element='bond')
    [0]


    .. admonition:: Tutorial with more examples

       See the following tutorial for a practical demonstration of how to use this function,
       along with additional examples:
       :ref:`Tutorial_Select`

    .. versionadded:: 1.0.0
    """

    if molecular_system is None:
        if to_syntax is None:
            raise ArgumentError(
                argument="molecular_system",
                caller="molsysmt.select",
                message="A molecular system is required to evaluate a selection. Supply 'to_syntax' to translate a rule.",
            )
        for argument, value, compatible in (
            ("element", element, element == "atom"),
            ("mask", mask, mask is None or is_all(mask)),
            (
                "structure_indices",
                structure_indices,
                structure_indices is None or is_all(structure_indices),
            ),
        ):
            if not compatible:
                raise ArgumentError(
                    argument=argument,
                    value=value,
                    caller="molsysmt.select",
                    message=f"'{argument}' requires a molecular system for this selection.",
                )
        return _translate_expression(selection, syntax, to_syntax)

    from molsysmt.basic import get, where_is_attribute
    from molsysmt.form import _dict_modules

    if (
        chemical_state != "reference"
        and syntax != "MolSysMT"
        and isinstance(selection, str)
    ):
        raise ArgumentError(
            argument="syntax",
            value=syntax,
            caller="molsysmt.select",
        )

    structure_indices = validate_structure_indices(
        molecular_system, structure_indices, "molsysmt.select"
    )

    if is_all(selection):
        attribute = "n_" + _singular_element_to_plural[element]
        aux_item, aux_form = where_is_attribute(
            molecular_system, attribute, skip_digestion=True
        )
        if aux_form is None:
            from . import get_form

            raise NotWithThisFormError(
                form=get_form(molecular_system),
                requested_attribute=attribute,
                caller="molsysmt.select",
            )
        getter = getattr(_dict_modules[aux_form], f"get_{attribute}_from_system", None)
        n_elements = (
            getter(aux_item)
            if getter is not None
            else get(aux_item, skip_digestion=True, **{attribute: True})
        )

        if n_elements is None:
            raise NotWithThisFormError(
                form=aux_form, requested_attribute=attribute, caller="molsysmt.select"
            )
        output_indices = np.arange(n_elements, dtype="int64").tolist()

    elif isinstance(selection, (int, np.int64, np.int32)):
        output_indices = validate_element_indices(
            molecular_system, [selection], element, "selection", "molsysmt.select"
        )

    elif selection is None:
        output_indices = None

    elif isinstance(selection, (list, tuple, np.ndarray)):
        if all([isinstance(ii, (int, np.int32, np.int64)) for ii in selection]):
            output_indices = validate_element_indices(
                molecular_system, selection, element, "selection", "molsysmt.select"
            )

        else:
            output_indices = []

            for tmp_selection in selection:
                tmp_indices = select(
                    molecular_system,
                    selection=tmp_selection,
                    structure_indices=structure_indices,
                    element=element,
                    chemical_state=chemical_state,
                    syntax=syntax,
                    skip_digestion=True,
                )

                output_indices.append(tmp_indices)

    else:
        if syntax in _dict_select:
            try:
                inventory = None
                evaluating_mask = False
                direct_bond_selection = False
                direct_indices = None
                if syntax == "MolSysMT":
                    from .selector.molsysmt import select_index_expression

                    direct_indices = select_index_expression(
                        molecular_system, selection, element
                    )
                    if (
                        direct_indices is None
                        and element in ("group", "chain")
                        and isinstance(mask, str)
                        and chemical_state == "reference"
                    ):
                        from .selector.molsysmt import masked_inventory

                        molecular_system, inventory = masked_inventory(
                            molecular_system, selection, mask
                        )
                    if direct_indices is None and element in {
                        "group",
                        "chain",
                        "molecule",
                        "entity",
                    }:
                        from .selector._group_inventory import select_inventory

                        direct_indices = select_inventory(
                            molecular_system, selection, element
                        )
                if syntax == "MolSysMT" and element == "bond":
                    from .selector.molsysmt import (
                        select_bonds_standard,
                        selection_uses_bond_attributes,
                    )

                    direct_bond_selection = selection_uses_bond_attributes(selection)
                if direct_indices is not None:
                    output_indices = direct_indices
                elif direct_bond_selection:
                    output_indices = select_bonds_standard(molecular_system, selection)
                else:
                    atom_indices = _dict_select[syntax](
                        molecular_system if inventory is None else inventory,
                        selection,
                        structure_indices,
                    )
                    if inventory is not None:
                        # Project each predicate separately on the original axis.
                        # Two different atoms can satisfy them in the same group.
                        evaluating_mask = True
                        mask = _project_atom_matches(
                            molecular_system, element, _dict_select[syntax](inventory, mask)
                        )
            except (ArgumentError, MemoryError):
                raise
            except Exception as exc:
                if isinstance(exc, OSError) and exc.errno == errno.ENOMEM:
                    raise
                from smonitor.integrations import CatalogException

                if isinstance(exc, CatalogException):
                    raise
                raise ArgumentError(
                    argument="mask" if evaluating_mask else "selection",
                    value=mask if evaluating_mask else selection,
                    caller="molsysmt.select",
                    cause=exc,
                    message=(
                        f"The selection could not be parsed with the {syntax!r} syntax: {exc}"
                    ),
                ) from exc
        else:
            raise NotSupportedSyntaxError(syntax=syntax)

        if direct_bond_selection or direct_indices is not None:
            pass

        elif element == "atom":
            output_indices = atom_indices

        elif element in {"group", "component", "chain", "molecule", "entity", "bond"}:
            if len(atom_indices) and is_iterable_of_iterables(atom_indices):
                output_indices = [
                    _project_atom_matches(molecular_system, element, row)
                    for row in atom_indices
                ]
            else:
                output_indices = _project_atom_matches(
                    molecular_system, element, atom_indices
                )

        else:
            raise NotImplementedMethodError(caller="molsysmt.basic.select")

    if is_all(mask):
        mask = None

    if (mask is not None) and (output_indices is not None):
        if isinstance(mask, str):
            mask = select(
                molecular_system,
                selection=mask,
                structure_indices=structure_indices,
                element=element,
                chemical_state=chemical_state,
                syntax=syntax,
                skip_digestion=True,
            )
        else:
            mask = normalize_mask(molecular_system, mask, element, "molsysmt.select")
        output_indices = np.intersect1d(output_indices, mask).tolist()

    if to_syntax is None:
        output = output_indices
        if return_recorda:
            record_execution(
                "selection_evaluation", input_syntax=syntax, element=element
            )
            record_selection("selection_evaluation_axis", indices=output_indices)

    else:
        if to_syntax in _dict_indices_to_selection:
            if output_indices is None or any(
                not isinstance(index, Integral) for index in output_indices
            ):
                raise ArgumentError(
                    argument="selection",
                    value=selection,
                    caller="molsysmt.select",
                    message="Selection translation requires a single collection of element indices.",
                )
            output = _dict_indices_to_selection[to_syntax](
                molecular_system, output_indices, element
            )
            record_execution(
                "selection_translation",
                mode="resolved_indices",
                input_syntax=syntax,
                output_syntax=to_syntax,
                source_element=element,
            )
            record_selection("selection_translation_axis", indices=output_indices)
        else:
            raise NotSupportedSyntaxError(syntax=to_syntax)

    return output
