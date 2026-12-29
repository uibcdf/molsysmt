from smonitor import signal

from molsysmt._private.argdigest import arg_digest
from molsysmt._private.variables import is_all
from molsysmt._recorda import record_execution, record_selection, recorded_call


@signal(tags=["api", "extract"])
@recorded_call("molsysmt.extract", "molecular_extraction")
@arg_digest()
def extract(
    molecular_system,
    selection="all",
    structure_indices="all",
    to_form=None,
    output_filename=None,
    copy_if_all=True,
    syntax="MolSysMT",
    skip_digestion=False,
    *,
    element=None,
    return_recorda=False,
):
    """
    Extracting selected molecular elements and/or structures from a system.

    This function creates a new molecular system containing only the elements and structures
    specified by `selection` and `structure_indices`. Composite inputs are materialized as a
    native `molsysmt.MolSys` before extraction so topology and structural data remain aligned.
    Optionally, the result can be returned in another form using `to_form`.


    Parameters
    ----------
    molecular_system : molecular system
        Molecular system in any supported MolSysMT format.
    selection : str, list, tuple, or numpy.ndarray, default='all'
        Selection string or boolean/integer array specifying elements.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Structure indices (0-based) to include or process.
    to_form : str, list of str, or None, default=None
        Target molecular-system form; `None` preserves or infers the input form.
    output_filename : str or pathlib.Path, default=None
        Output file path for serialization.
    copy_if_all : bool, default=True
        Whether an unrestricted extraction returns a copy instead of the original object.
    syntax : str, default='MolSysMT'
        Selection syntax used to evaluate `selection` (e.g., 'MolSysMT', 'MDTraj').
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    element : str or None, default=None
        Axis of `selection`. None uses atoms for atomistic systems and groups
        for atom-free group inventories. Explicit group, chain, molecule and
        entity selections retain their represented hierarchy; atomistic systems
        project these selections to their atoms.
    return_recorda : bool, default=False
        Return the native result and a Recorda operation record as a pair.

    Returns
    -------
    molecular system
        A new molecular system containing the selected inventory and structures,
        in `to_form` if provided. Otherwise, the result uses the singular input form or `molsysmt.MolSys`
        for a composite input.
        With ``return_recorda=True``, return ``(native_result, operation_record)``.


    Raises
    ------
    NotSupportedFormError
        If the input or requested output form is not supported.
    ArgumentError
        If input arguments are invalid or inconsistent, including an
        out-of-range structure index.


    Notes
    -----
    - Supported molecular-system forms are summarized in :ref:`Introduction_Forms`.
    - An active Recorda session can record the resolved source axes delivered
      to the extractor. Any subsequent ordering follows the selected adapter.
    - Selection strings must follow one of the syntaxes described in
      :ref:`Introduction_Selection`.
    - Native topology extraction requires unique in-range atom indices and
      retains ascending source atom order. Attribute queries can instead repeat
      atom positions. Use ``permute_atoms`` for a declared complete atom order.
    - When the input is an H5MSM file, extracting a subset to the same file
      form requires a distinct ``output_filename``. Use
      ``to_form='molsysmt.MolSys'`` for an in-memory subset.
    - Supported whole-file extraction adapters return an independent,
      session-owned temporary copy when no destination is requested. The
      explicit ``copy_if_all=False`` policy can retain the source. H5MSM retains
      its separately documented identity behavior. Registration alone does
      not establish extraction support for every file form.
      Coordinate-dump XYZ and XYZNPY subsets use independent temporary
      output. MDTraj HDF5 subsets need a distinct explicit destination.
      See :ref:`Cookbook_Copying_Disk_Systems` for file lifetime and ownership.
    - ViewerJSON extraction preserves explicit atom order, remaps retained bond
      endpoints and keeps bond columns aligned. Atom indices must be unique;
      structure indices preserve their requested order and repetitions. Only
      selected graphics data are copied, leaving the source unchanged.
    - Native chemical states retain their order, reference and structure
      associations under atom selection. With complete stored connectivity,
      components are recomputed on the retained induced graph, respecting
      ``joins_components``. Labels survive only for unchanged full source atom
      sets; changed components receive local string IDs and unknown names/types.
      With partial/unavailable connectivity, declared memberships are restricted
      without asserting a complete graph partition. Cutting a retained component
      downgrades a complete declaration to partial. Stable molecule ownership is
      independent of these state-local components. No chemical preparation is run.


    A Biopython Seq uses group positions. A subset preserves unknown
    positions and repeated indices. SeqRecord extraction requires a complete
    record to preserve feature locations and letter annotations.

    See Also
    --------
    :func:`molsysmt.basic.select`
        Select elements from a molecular system without extracting them.
    :func:`molsysmt.basic.copy`
        Create an independent copy of a molecular system.
    :func:`molsysmt.basic.convert`
        Convert a molecular system into a different form.


    Examples
    --------
    >>> import molsysmt as msm
    >>> from molsysmt import systems
    >>> molsys_A = msm.convert(systems['T4 lysozyme L99A']['181l.h5msm'])
    >>> molsys_B = msm.extract(molsys_A, selection='molecule_type=="protein"')
    >>> msm.contains(molsys_A, waters=True)
    True
    >>> msm.contains(molsys_B, waters=True)
    False


    .. admonition:: Tutorial with more examples

       See the following tutorial for a practical demonstration of how to use this function,
       along with additional examples:
       :ref:`Tutorial_Extract`.

    .. versionadded:: 1.0.0
    """

    from molsysmt._private.smonitor import ArgumentError
    from molsysmt.form import _dict_modules

    if element not in (
        None,
        "atom",
        "group",
        "chain",
        "molecule",
        "entity",
        "component",
    ):
        raise ArgumentError(
            "element",
            message="Extraction requires atom, group, chain, molecule, entity or component selection.",
        )

    from . import convert, get_form, select

    if output_filename is not None:
        to_form = output_filename

    from ._index_validation import validate_structure_indices

    structure_indices = validate_structure_indices(
        molecular_system, structure_indices, "molsysmt.extract"
    )

    forms_in = get_form(molecular_system)
    record_execution("source", forms=forms_in)
    record_selection("structures", structure_indices=structure_indices)

    if isinstance(forms_in, (list, tuple)):
        record_execution("extraction", method="compose_then_extract")
        native_system = convert(
            molecular_system,
            to_form="molsysmt.MolSys",
            skip_digestion=True,
        )
        return extract(
            native_system,
            selection=selection,
            structure_indices=structure_indices,
            to_form=to_form,
            copy_if_all=copy_if_all,
            syntax=syntax,
            skip_digestion=True,
            element=element,
        )

    from ._extract_group_inventory import extract_inventory

    inventory = extract_inventory(
        molecular_system,
        forms_in,
        selection,
        structure_indices,
        element,
        syntax,
        copy_if_all,
        to_form,
    )
    if inventory is not None:
        return inventory
    if element not in (None, "atom"):
        from . import get

        selected = select(
            molecular_system,
            selection=selection,
            structure_indices=structure_indices,
            element=element,
            syntax=syntax,
        )
        record_selection("parent_selection", **{f"{element}_indices": selected})
        parents = get(molecular_system, element="atom", **{element + "_index": True})
        selected = set(selected)
        selection = [
            index for index, parent in enumerate(parents) if parent in selected
        ]

    if to_form is not None:
        record_execution("extraction", method="convert_subset")
        options = {}
        if forms_in == "file:h5msm" and (
            to_form == "file:h5msm" or str(to_form).endswith(".h5msm")
        ):
            import h5py

            from molsysmt._private.h5msm_storage.versions import (
                MODULAR_VERSIONS,
                root_version,
            )

            with h5py.File(molecular_system, "r") as file:
                version = root_version(file)
                if version in MODULAR_VERSIONS:
                    options["format_version"] = version
        return convert(
            molecular_system,
            to_form=to_form,
            selection=selection,
            structure_indices=structure_indices,
            syntax=syntax,
            skip_digestion=True,
            **options,
        )

    if not is_all(selection):
        atom_indices = select(
            molecular_system,
            selection=selection,
            structure_indices=structure_indices,
            syntax=syntax,
            skip_digestion=True,
        )
    else:
        atom_indices = "all"

    record_execution("extraction", method="form_extractor")
    record_selection("adapter_indices", atom_indices=atom_indices)

    if not isinstance(forms_in, (list, tuple)):
        forms_in = [forms_in]
        molecular_system = [molecular_system]

    output = []

    for form_in, item in zip(forms_in, molecular_system):
        output_item = _dict_modules[form_in].extract(
            item,
            atom_indices=atom_indices,
            structure_indices=structure_indices,
            copy_if_all=copy_if_all,
            skip_digestion=True,
        )
        output.append(output_item)

    if len(output) == 1:
        output = output[0]

    return output
