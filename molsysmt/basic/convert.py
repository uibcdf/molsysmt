import inspect

import numpy as np

from molsysmt._private.argdigest import arg_digest
from molsysmt._private.conversion_route import (
    canonical_target_form,
    conversion_targets,
    h5msm_input_form,
    is_mdtraj_gro_pair,
    mdtraj_reader_projection,
    missing_conversion_inputs,
)
from molsysmt._private.mechanical_model import rejected_controls
from molsysmt._private.pdb_reader import with_pdb_readers
from molsysmt._private.query_readers import with_query_readers
from molsysmt._private.sequence_conversion import (
    SEQUENCES,
    reject_axis,
    unsupported_axis,
)
from molsysmt._private.smiles_conversion import (
    SMILES,
    reject_smiles_axis,
    unsupported_smiles_axis,
)
from molsysmt._private.smonitor import (
    NotCompatibleConversionError,
    NotImplementedConversionError,
    NotImplementedMethodError,
    NotWithThisFormError,
    warn,
)
from molsysmt._private.variables import is_all
from molsysmt._recorda import record_conversion, record_execution, recorded_call
from molsysmt.configure import default_attribute


def _uses_openmm_pdb_reader(source, target):
    if source == "string:pdb_id":
        return target in {"openmm.PDBFile", "pdbfixer.PDBFixer"}
    if source == "string:alphafold_id":
        return target == "openmm.PDBFile"
    return source in ("file:pdb", "string:pdb_text") and target in (
        "openmm.PDBFile",
        "pdbfixer.PDBFixer",
        "openmm.Topology",
        "openmm.Modeller",
        "openmm.System",
        "openmm.Simulation",
    )


def _conversion_rejection(error):
    """Expose the failed leg and missing inputs without logging a path or file contents."""
    if isinstance(error, (NotCompatibleConversionError, NotImplementedMethodError)):
        if rejection := (
            error.extra.get("smiles_axis")
            or error.extra.get("graph_loss")
            or error.extra.get("xyz_loss")
            or error.extra.get("graphics_loss")
            or error.extra.get("mdtraj_reader_loss")
            or error.extra.get("mdanalysis_loss")
        ):
            return rejection
    if isinstance(error, NotCompatibleConversionError):
        if rejection := error.extra.get("sequence_loss") or error.extra.get(
            "openmm_loss"
        ):
            return rejection
        source = error.extra.get("from_form")
        target = error.extra.get("to_form")
        fields = error.extra.get("missing_arguments")
        if (
            target == "XYZ"
            and source in ("molsysmt.MolSys", "molsysmt.Structures")
            and fields == {"coordinates"}
        ):
            return dict(
                source=source,
                target=target,
                reason="missing_conversion_inputs",
                fields=["coordinates"],
                scope="structures",
            )
        if source in ("string:smiles", "rdkit.Mol") and target == "openff.Molecule":
            if fields == {"isotope"}:
                return dict(
                    source=source,
                    target=target,
                    fields=["isotope"],
                    reason="unsupported_isotope",
                    scope="chemical_state",
                )
            if fields == {"partial_charge"}:
                return dict(
                    source=source,
                    target=target,
                    fields=["partial_charge"],
                    reason="incompatible_charges",
                    scope="molecular_mechanics",
                )
        if _uses_openmm_pdb_reader(source, target) and fields == {
            "connectivity_policy"
        }:
            return dict(
                reason="incompatible_connectivity_policy",
                source=source,
                target=target,
                scope="chemical_states",
                reader="openmm.PDBFile",
            )
        if (source, target) == (
            "file:top",
            "parmed.GromacsTopologyFile",
        ) and fields == {"force_field_parameters"}:
            return dict(
                reason="unresolved_parameters",
                source=source,
                target=target,
                scope="molecular_mechanics",
                fields=["force_field_parameters"],
            )
        if isinstance(source, str) and isinstance(target, str):
            missing = missing_conversion_inputs(source, target, {})
            if missing and fields == set(missing[1]):
                return dict(
                    reason="missing_conversion_inputs",
                    source=source,
                    target=target,
                    scope=missing[0],
                    fields=list(missing[1]),
                )
    if isinstance(error, (NotWithThisFormError, NotImplementedMethodError)):
        if rejection := error.extra.get("sequence_axis"):
            return rejection
    return rejected_controls(error)


def _convert_one_to_one(
    molecular_system,
    from_form,
    to_form="molsysmt.MolSys",
    selection="all",
    structure_indices="all",
    syntax="MolSysMT",
    *,
    _model_controls=None,
    **options,
):
    """Internal helper: convert a single input from one form to another (one-to-one path)."""

    from molsysmt._private.conversion_route import select_for_conversion
    from molsysmt.attribute import attributes
    from molsysmt.element import _element_indices
    from molsysmt.form import _dict_modules, load_converter

    from . import get, has_attribute

    output = None
    destination = canonical_target_form(to_form)
    if (
        _uses_openmm_pdb_reader(from_form, destination)
        and options.get("get_missing_bonds") is False
    ):
        raise NotCompatibleConversionError(
            from_form,
            destination,
            {"connectivity_policy"},
            caller="molsysmt.convert",
            message="The direct OpenMM PDB reader assigns standard bonds. "
            "For a different connectivity policy, read a native MolSys with "
            "the requested settings first, then export it to OpenMM.",
        )
    if missing := missing_conversion_inputs(from_form, destination, options):
        _, fields, reason = missing
        raise NotCompatibleConversionError(
            from_form,
            destination,
            set(fields),
            caller="molsysmt.convert",
            message=reason,
        )
    for target in conversion_targets(from_form, destination):
        module = _dict_modules[from_form]
        function = load_converter(module, module._convert_to[target])
        parameters = inspect.signature(function).parameters
        input_arguments = set(parameters)
        conversion_arguments = {}
        if target == destination:
            kwargs = options
            if destination != to_form:
                conversion_arguments["output_filename"] = to_form
        elif target == "openmm.Topology" and destination == "openmm.Modeller":
            # Keep the complete source axis until the builder gathers the
            # companion coordinates. Resolve queries on the MDTraj inventory.
            kwargs = {}
            if "atom_indices" in options:
                kwargs["atom_indices"] = "all"
            elif not is_all(selection):
                options["atom_indices"] = select_for_conversion(
                    molecular_system,
                    from_form,
                    "atom",
                    selection,
                    structure_indices,
                    syntax,
                    options,
                )
                selection = "all"
        else:
            # Leave writer options and the destination path for the final leg.
            accepts_all = any(
                p.kind is inspect.Parameter.VAR_KEYWORD for p in parameters.values()
            )
            kwargs = {
                name: value
                for name, value in options.items()
                if name in parameters or accepts_all
            }
            # Source indices no longer address the selected native inventory.
            for axis in _element_indices.values():
                if axis in parameters:
                    options.pop(axis, None)

        if "structure_indices" in input_arguments:
            conversion_arguments["structure_indices"] = structure_indices

        for element, axis in _element_indices.items():
            if axis in input_arguments:
                if axis in kwargs:
                    if not is_all(selection):
                        from molsysmt._private.smonitor import ArgumentError

                        raise ArgumentError(
                            axis,
                            caller="molsysmt.convert",
                            message="Use either selection or explicit element indices, not both.",
                        )
                    break
                if not is_all(selection):
                    conversion_arguments[axis] = select_for_conversion(
                        molecular_system,
                        from_form,
                        element,
                        selection,
                        structure_indices,
                        syntax,
                        options,
                    )
                else:
                    conversion_arguments[axis] = "all"
                break

        kwargs["skip_digestion"] = True

        missing_arguments = input_arguments - (
            set(conversion_arguments) | set(kwargs) | {"item", "copy_if_all"}
        )

        from molsysmt._private.mechanical_model import (
            CONSTRUCTION_TARGETS,
            PARAMETERIZED,
            requested,
        )

        model_defaults = (_model_controls or {}) if target == destination else {}
        if (
            _model_controls is None
            and target in CONSTRUCTION_TARGETS
            and from_form not in PARAMETERIZED
        ):
            model_defaults, _, _ = requested(
                molecular_system, overrides=kwargs, caller="molsysmt.basic.convert"
            )
        stored_mechanics = False
        for missing_argument in missing_arguments:
            if missing_argument in model_defaults:
                control = model_defaults[missing_argument]
                kwargs[missing_argument] = control["value"]
                stored_mechanics |= control["origin"] == "stored"
            elif attributes.get(missing_argument, {}).get(
                "mechanical", False
            ) and has_attribute(
                molecular_system, missing_argument, skip_digestion=True
            ):
                kwargs[missing_argument] = get(
                    molecular_system,
                    element="system",
                    skip_digestion=True,
                    **{missing_argument: True},
                )
                stored_mechanics = True
            elif missing_argument in default_attribute:
                kwargs[missing_argument] = default_attribute[missing_argument]

        if stored_mechanics:
            # Stored settings are new inputs, not previously validated keywords.
            kwargs["skip_digestion"] = False

        missing_arguments = input_arguments - (
            set(conversion_arguments) | set(kwargs) | {"item", "copy_if_all"}
        )

        if "get_missing_bonds" in kwargs and "get_missing_bonds" not in input_arguments:
            del kwargs["get_missing_bonds"]

        optional = getattr(module, "_conversion_opt_kwargs", {})
        missing_arguments.difference_update(optional.get(target, ()))
        missing_arguments.difference_update(
            {
                "compression",
                "compression_opts",
                "int_precision",
                "float_precision",
                "get_missing_bonds",
                "from_naming_scheme",
            }
        )
        if missing_arguments:
            raise NotCompatibleConversionError(from_form, target, missing_arguments)

        record_conversion(from_form, target, function, conversion_arguments, kwargs)
        output = function(molecular_system, **conversion_arguments, **kwargs)

        molecular_system, from_form = output, target
        selection = structure_indices = "all"

    return output


def _convert_multiple_to_one_with_shortcuts(
    molecular_system,
    from_forms,
    to_form="molsysmt.MolSys",
    selection="all",
    structure_indices="all",
    syntax="MolSysMT",
    **kwargs,
):
    """Internal helper: convert a list/tuple of inputs to one output using conversion shortcuts."""

    from molsysmt._private.conversion_shortcuts import _multiple_conversion_shortcuts
    from molsysmt.element import _element_index, _element_indices
    from molsysmt.form import _dict_modules, is_file, is_item

    from . import get_form, select

    output = None

    # Conversion arguments

    conversion_arguments = {}

    # If to_form is a file

    if is_item(to_form):
        if is_file(to_form):
            conversion_arguments["output_filename"] = to_form
            to_form = get_form(to_form)

    # Conversion
    sorted_forms = tuple(sorted(from_forms))

    if to_form in _multiple_conversion_shortcuts[sorted_forms]:
        function = _multiple_conversion_shortcuts[sorted_forms][to_form]

        input_arguments = set(inspect.signature(function).parameters)

        if "structure_indices" in input_arguments:
            conversion_arguments["structure_indices"] = structure_indices

        if "get_missing_bonds" in kwargs and "get_missing_bonds" not in input_arguments:
            del kwargs["get_missing_bonds"]

        for element, element_index in _element_index.items():
            if _element_indices[element] in input_arguments:
                if not is_all(selection):
                    conversion_arguments[_element_indices[element]] = select(
                        molecular_system,
                        element=element,
                        selection=selection,
                        syntax=syntax,
                        skip_digestion=True,
                    )
                else:
                    conversion_arguments[_element_indices[element]] = "all"
                break

        record_conversion(from_forms, to_form, function, conversion_arguments, kwargs)
        output = function(molecular_system, **conversion_arguments, **kwargs)

    elif ("molsysmt.MolSys" in _multiple_conversion_shortcuts[sorted_forms]) and (
        to_form in _dict_modules["molsysmt.MolSys"]._convert_to
    ):
        output = _convert_multiple_to_one_with_shortcuts(
            molecular_system,
            sorted_forms,
            to_form="molsysmt.MolSys",
            selection=selection,
            structure_indices=structure_indices,
            syntax=syntax,
            **kwargs,
        )
        output = _convert_one_to_one(output, "molsysmt.MolSys", to_form=to_form)

    return output


def _prune_structural_attributes_off_the_axis(
    molecular_system, from_forms, from_attributes
):
    """Removing structural attributes from items that do not span the structure axis.

    An item holding a single reference conformation beside a trajectory contributes
    identity and topology, not structures. Leaving its structural series in place would
    let item order decide how many structures the converted system has.
    """

    from molsysmt._private.smonitor import StructuralAttributeOffAxisWarning
    from molsysmt._private.structure_axis import structure_axis
    from molsysmt.attribute import is_structural_attribute

    axis, counts = structure_axis(
        molecular_system, from_forms, caller="molsysmt.convert"
    )
    if axis is None:
        return {}

    dropped = set()
    for index, count in enumerate(counts):
        if count is None or count == axis:
            continue
        off_axis = {
            attribute
            for attribute in from_attributes[index]
            if is_structural_attribute(attribute)
            and not attribute.startswith("n_")
            # Positional indices are regenerated below, not copied observations.
            and attribute not in {"atom_index", "structure_index"}
        }
        from_attributes[index] -= off_axis
        dropped |= off_axis

    # Only report what no item on the axis can supply: otherwise the attribute is
    # delivered, just by the trajectory instead of by the reference conformation.
    on_axis = set()
    for index, count in enumerate(counts):
        if count == axis:
            on_axis |= from_attributes[index]
    dropped -= on_axis

    if dropped:
        warn(
            StructuralAttributeOffAxisWarning(
                attributes=sorted(dropped), caller="molsysmt.convert"
            ),
            stacklevel=2,
        )
    return {
        index: count
        for index, count in enumerate(counts)
        if count is not None and count != axis
    }


def _convert_multiple_to_one(
    molecular_system,
    from_forms,
    to_form="molsysmt.MolSys",
    selection="all",
    structure_indices="all",
    syntax="MolSysMT",
    **kwargs,
):
    """Internal helper: convert a list/tuple of inputs to one output via plain graph resolution."""

    from molsysmt.attribute import attributes as _attributes
    from molsysmt.basic import has_attribute
    from molsysmt.element import _element_index, _element_indices
    from molsysmt.form import _dict_modules, is_file, is_item, load_converter

    from . import get_form, select

    n_items = len(from_forms)

    # Conversion arguments

    conversion_arguments = {}

    # If to_form is a file

    if is_item(to_form):
        if is_file(to_form):
            conversion_arguments["output_filename"] = to_form
            to_form = get_form(to_form)

    from molsysmt._private.charmm_composition import compose_psf_crd, is_psf_crd_pair
    from molsysmt._private.native_composition import (
        compose_mdtraj_gro,
        compose_with_coordinate_source,
    )

    if is_mdtraj_gro_pair(from_forms, to_form):
        return compose_mdtraj_gro(
            molecular_system, from_forms, selection, structure_indices, syntax
        )

    if is_psf_crd_pair(from_forms):
        record_conversion(from_forms, "molsysmt.MolSys", compose_psf_crd, {})
        native = compose_psf_crd(molecular_system, from_forms)
        if to_form == "molsysmt.MolSys":
            kwargs.setdefault("copy_if_all", False)
        return _convert_one_to_one(
            native,
            "molsysmt.MolSys",
            to_form=to_form,
            selection=selection,
            structure_indices=structure_indices,
            syntax=syntax,
            **conversion_arguments,
            **kwargs,
        )

    composed = compose_with_coordinate_source(
        molecular_system, from_forms, structure_indices
    )
    if composed is not None:
        record_conversion(
            from_forms,
            "molsysmt.MolSys",
            compose_with_coordinate_source,
            {"structure_indices": structure_indices},
        )
        return _convert_one_to_one(
            composed,
            "molsysmt.MolSys",
            to_form=to_form,
            selection=selection,
            structure_indices="all",
            syntax=syntax,
            **conversion_arguments,
            **kwargs,
        )

    #### Checking attributes sets for straight and indirect conversion

    to_attributes = set(
        [ii for ii, jj in _dict_modules[to_form].attributes.items() if jj]
    )

    from_attributes = []
    for from_form, from_item in zip(from_forms, molecular_system):
        aux_set = set()
        for ii, jj in _dict_modules[from_form].attributes.items():
            if jj:
                if _dict_modules[from_form].has_attribute(from_item, ii):
                    aux_set.add(ii)
        from_attributes.append(aux_set)

    # Only items spanning the structure axis of the system may contribute structural
    # attributes. Pruning them here, once, keeps the three provider searches below --
    # which all walk the items from last to first -- from choosing a reference
    # conformation over the trajectory just because it was listed later.
    off_axis_items = _prune_structural_attributes_off_the_axis(
        molecular_system, from_forms, from_attributes
    )

    attributes_to_be_discarded = []
    for attribute in to_attributes:
        if attribute.startswith("n_"):
            attributes_to_be_discarded.append(attribute)
    for attributes in from_attributes:
        for attribute in attributes:
            if attribute.startswith("n_"):
                attributes_to_be_discarded.append(attribute)

    attributes_to_be_discarded += [
        "box_volume",
        "box_shape",
        "box_angles",
        "box_lengths",
    ]
    attributes_to_be_discarded += ["atom_index", "structure_index"]

    for attribute in attributes_to_be_discarded:
        to_attributes.discard(attribute)
        for ii in from_attributes:
            ii.discard(attribute)

    all_from_attributes = set()
    all_from_attributes = all_from_attributes.union(*from_attributes)

    #### straight conversion

    straight_conversions = {}

    for item_index in range(n_items):
        from_form = from_forms[item_index]
        aux_set = from_attributes[item_index]
        if from_form in _dict_modules:
            if to_form in _dict_modules[from_form]._convert_to:
                function = _dict_modules[from_form]._convert_to[to_form]

                function = load_converter(_dict_modules[from_form], function)

                input_arguments = set(inspect.signature(function).parameters)
                for ii in [
                    "atom_indices",
                    "group_indices",
                    "component_indices",
                    "chain_indices",
                    "molecule_indices",
                    "entity_indices",
                    "structure_indices",
                    "molecular_system",
                    "copy_if_all",
                ]:
                    input_arguments.discard(ii)

                attributes_in_other_forms = {}

                for aux_attribute in (all_from_attributes - aux_set) & to_attributes:
                    for ii in range(n_items - 1, -1, -1):
                        if aux_attribute in from_attributes[ii]:
                            attributes_in_other_forms[aux_attribute] = [
                                molecular_system[ii],
                                from_forms[ii],
                            ]
                            break

                repeated_attributes = {}
                for aux_attribute in aux_set:
                    for ii in range(n_items - 1, item_index, -1):
                        if aux_attribute in from_attributes[ii]:
                            if has_attribute(molecular_system[ii], aux_attribute):
                                repeated_attributes[aux_attribute] = [
                                    molecular_system[ii],
                                    from_forms[ii],
                                ]
                                break

                input_attributes = {}
                set_attributes = {}

                for aux_attribute, aux_value in attributes_in_other_forms.items():
                    if _dict_modules[from_form].attributes[aux_attribute]:
                        set_attributes[aux_attribute] = aux_value
                    else:
                        if aux_attribute in input_arguments:
                            input_attributes[aux_attribute] = aux_value
                        else:
                            set_attributes[aux_attribute] = aux_value

                for aux_attribute, aux_value in repeated_attributes.items():
                    set_attributes[aux_attribute] = aux_value

                # A newly imported PDBFixer owns a separate OpenMM topology.
                # Its selected box belongs to the same pose as the coordinates.
                pose_box = None
                if (
                    from_form == "openmm.Topology"
                    and to_form == "pdbfixer.PDBFixer"
                    and "coordinates" in input_attributes
                ):
                    pose_box = set_attributes.pop("box", None)

                status_set_attributes = True

                for aux_attribute in set_attributes:
                    set_to = _attributes[aux_attribute]["set_to"]
                    if not hasattr(
                        _dict_modules[to_form], f"set_{aux_attribute}_to_{set_to}"
                    ):
                        status_set_attributes = False
                        break

                straight_conversions[item_index] = {
                    "item": molecular_system[item_index],
                    "form": from_form,
                    "input_arguments": input_arguments,
                    "attributes_in_form": aux_set,
                    "attributes_in_other_forms": attributes_in_other_forms,
                    "repeated_attributes": repeated_attributes,
                    "input_attributes": input_attributes,
                    "pose_box": pose_box,
                    "set_attributes": set_attributes,
                    "status_set_attributes": status_set_attributes,
                }

    if False:
        for ii in straight_conversions:
            print(ii, straight_conversions[ii])
            print("----")
        print("@@@@")

    basic_index = None
    n_set_attributes = np.inf

    for aux_index, aux_dict in straight_conversions.items():
        if aux_dict["status_set_attributes"]:
            if n_set_attributes > len(aux_dict["set_attributes"]):
                basic_index = aux_index
                n_set_attributes = len(aux_dict["set_attributes"])

    if basic_index is not None:
        aux_dict = straight_conversions[basic_index]

        from molsysmt._private.native_composition import topology_ordered_reference

        ordered_inventory = to_form == "molsysmt.MolSys" and topology_ordered_reference(
            aux_dict["item"], aux_dict["form"]
        )
        selected_indices = {}
        staged_structures = {}

        def indices_for(element):
            if is_all(selection) or element == "system":
                return "all"
            if element not in selected_indices:
                indices = select(
                    molecular_system,
                    element=element,
                    selection=selection,
                    structure_indices=structure_indices,
                    syntax=syntax,
                )
                # The resident builder defines the output atom axis. Every
                # companion attribute must use that axis, including on routes
                # that materialize a MolSys before reaching the final target.
                if element == "atom" and aux_dict["form"] in {
                    "openmm.Topology",
                    "mdtraj.Topology",
                    "openmm.Modeller",
                    "mdtraj.Trajectory",
                }:
                    from molsysmt._private.resident_inventory import retained_atoms

                    indices = retained_atoms(
                        aux_dict["item"],
                        indices,
                        "molsysmt.convert",
                        provider=aux_dict["form"].split(".")[0],
                    )
                elif element == "atom" and ordered_inventory:
                    # The inventory and every companion series must use the
                    # same source rows, including on a full permutation.
                    indices = sorted(indices)
                selected_indices[element] = indices
            return selected_indices[element]

        def read_attribute(attribute, provider):
            from molsysmt._private.native_composition import supplies_only_structures

            from .get import get

            item, form = provider
            module = _dict_modules[form]
            element = _attributes[attribute]["get_from"][0]
            getter = getattr(module, f"get_{attribute}_from_{element}", None)
            if getter is None:
                # An indirect form may deliver its trajectory fields through
                # a single Structures conversion. Apply both source axes once.
                if (
                    "molsysmt.Structures" in module._convert_to
                    and supplies_only_structures(form)
                ):
                    key = id(item)
                    if key not in staged_structures:
                        staged_structures[key] = convert(
                            item,
                            to_form="molsysmt.Structures",
                            selection=indices_for("atom"),
                            structure_indices=structure_indices,
                        )
                    if attribute == "structure_id":
                        # Preserve the provider's integer steps and missing labels.
                        # Public get() formats IDs as strings for presentation.
                        return staged_structures[key].structure_id
                    return get(
                        staged_structures[key], element=element, **{attribute: True}
                    )
                return get(
                    item,
                    element=element,
                    selection=indices_for(element),
                    structure_indices=structure_indices,
                    **{attribute: True},
                )
            parameters = inspect.signature(getter).parameters
            arguments = {}
            if "structure_indices" in parameters:
                arguments["structure_indices"] = structure_indices
            if "indices" in parameters:
                arguments["indices"] = indices_for(element)
            return getter(item, **arguments)

        for attribute, provider in aux_dict["input_attributes"].items():
            conversion_arguments[attribute] = read_attribute(attribute, provider)
        conversion_function = _dict_modules[aux_dict["form"]]._convert_to[to_form]

        conversion_function = load_converter(
            _dict_modules[aux_dict["form"]], conversion_function
        )

        input_arguments = set(inspect.signature(conversion_function).parameters)
        # A mixed query can request bond inference even when the inventory
        # reader already supplies an explicit graph, as for PRMTOP plus DCD.
        if "get_missing_bonds" not in input_arguments:
            kwargs.pop("get_missing_bonds", None)
        if "structure_indices" in input_arguments:
            # A reference contributes inventory, not positions on the trajectory
            # axis. Read its one representative, never trajectory indices.
            conversion_arguments["structure_indices"] = (
                ([0] if off_axis_items[basic_index] else "all")
                if basic_index in off_axis_items
                else structure_indices
            )
        for element, element_index in _element_index.items():
            if _element_indices[element] in input_arguments:
                conversion_arguments[_element_indices[element]] = indices_for(element)
                break
        record_conversion(
            aux_dict["form"], to_form, conversion_function, conversion_arguments, kwargs
        )
        source = aux_dict["item"]
        if basic_index in off_axis_items and aux_dict["form"] == "molsysmt.MolSys":
            # Replacing the structure domain must never retire the caller's pose.
            if "copy_if_all" in kwargs:
                kwargs = {**kwargs, "copy_if_all": True}
        if (
            aux_dict["form"] == "mdtraj.Topology"
            and to_form == "mdtraj.Trajectory"
            and "coordinates" in conversion_arguments
            and not is_all(indices_for("atom"))
        ):
            # The standalone MDTraj constructor expects a full source axis.
            # Its companion has already gathered only the retained atoms.
            from molsysmt.form.mdtraj_Topology.extract import (
                extract as extract_topology,
            )

            source = extract_topology(
                source, atom_indices=indices_for("atom"), skip_digestion=True
            )
            conversion_arguments["atom_indices"] = "all"
        output = conversion_function(source, **conversion_arguments, **kwargs)

        if aux_dict["pose_box"] is not None:
            from molsysmt.form.pdbfixer_PDBFixer._from_openmm import apply_pose_box

            provider = aux_dict["pose_box"]
            apply_pose_box(
                output, read_attribute("box", provider), provider[1], structure_indices
            )

        if basic_index in off_axis_items:
            from molsysmt.native import MolSys, Structures

            domain = output.structures if isinstance(output, MolSys) else output
            if isinstance(output, MolSys) and output.interactions:
                from molsysmt._private.smonitor import StructuralInconsistencyError

                raise StructuralInconsistencyError(
                    reason=(
                        "Off-axis reference interaction analyses need an explicit "
                        "structure mapping; detach them or supply aligned domains "
                        "before conversion."
                    ),
                    caller="molsysmt.convert",
                )
            if isinstance(domain, Structures):
                # Discard the off-axis reference series as one complete payload.
                # On-axis contributors below supply the selected observations.
                domain._assign_frame_payload({})
                if isinstance(output, MolSys):
                    states = output.chemical_states
                    if states is not None and states.n_chemical_states > 1:
                        import pandas as pd

                        # Stage an empty association on the retired reference axis.
                        # Final reconciliation supplies unknowns on the new axis,
                        # even when its selected cardinality happens to be one.
                        output._structure_chemical_state_indices = pd.array(
                            [], dtype="Int64"
                        )
                    else:
                        output._structure_chemical_state_indices = None

        for aux_attribute, aux_item_form in aux_dict["set_attributes"].items():
            value_to_set = read_attribute(aux_attribute, aux_item_form)
            if _set_composed_structure_attribute(
                output,
                aux_attribute,
                value_to_set,
            ):
                continue
            set_to = _attributes[aux_attribute]["set_to"]
            set_function = getattr(
                _dict_modules[to_form], f"set_{aux_attribute}_to_{set_to}"
            )
            set_function(output, value=value_to_set)

    elif to_form == "molsysmt.MolSys" and basic_index is None:
        print("The conversion needs to include new set functions:")

        for aux_index, aux_dict in straight_conversions.items():
            print("   ")
            print("To ", aux_dict["form"], ":")
            print("   ")
            for att, mm in aux_dict["set_attributes"].items():
                set_to = _attributes[att]["set_to"]
                if not hasattr(_dict_modules[to_form], f"set_{att}_to_{set_to}"):
                    print(att, "from", mm[1], "to", set_to)

            print("   ")

        from molsysmt._private.smonitor import InternalAlgorithmError

        raise InternalAlgorithmError(
            reason="The conversion needs to include new set functions.",
            caller="molsysmt.basic.convert",
        )

    elif to_form != "molsysmt.MolSys":
        output = _convert_multiple_to_one(
            molecular_system,
            from_forms,
            to_form="molsysmt.MolSys",
            selection=selection,
            structure_indices=structure_indices,
            syntax=syntax,
            **kwargs,
        )
        if output is not None:
            output = _convert_one_to_one(output, "molsysmt.MolSys", to_form=to_form)

    if to_form == "molsysmt.MolSys" and output is not None:
        _reconcile_composed_structure_state_association(output)
        if basic_index in off_axis_items:
            from molsysmt._recorda import (
                _recorded_indices,
                captures_outputs,
                record_conversion_result,
            )

            if captures_outputs():
                states = output.chemical_states
                record_conversion_result(
                    "reference_projection",
                    inventory_form=aux_dict["form"],
                    source_atom_indices=_recorded_indices(indices_for("atom")),
                    trajectory_structure_indices=_recorded_indices(structure_indices),
                    reference_structure_count=off_axis_items[basic_index],
                    chemical_state_association=(
                        "absent"
                        if states is None or not states.n_chemical_states
                        else "implicit_single"
                        if states.n_chemical_states == 1
                        else "unknown"
                    ),
                )

    return output


def _set_composed_structure_attribute(item, attribute, value):
    """Replace one complete structure-aligned series during composition."""

    canonical_units = {
        "time": "ps",
        "coordinates": "nm",
        "velocities": "nm/ps",
        "box": "nm",
        "b_factor": "nm**2",
        "temperature": "K",
        "potential_energy": "kJ/mol",
        "kinetic_energy": "kJ/mol",
    }
    structure_attributes = {
        "structure_id",
        "time",
        "coordinates",
        "velocities",
        "box",
        "b_factor",
        "alternate_location",
        "occupancy",
        "temperature",
        "potential_energy",
        "kinetic_energy",
    }
    if attribute not in structure_attributes:
        return False
    if value is None:
        return False

    from molsysmt.native import Structures

    if isinstance(item, Structures):
        structures = item
    elif hasattr(item, "structures") and isinstance(item.structures, Structures):
        structures = item.structures
    else:
        return False

    if attribute in canonical_units:
        from molsysmt.native.structures import _raw_value

        value = _raw_value(value, canonical_units[attribute])

    candidate = structures._frame_payload()
    candidate[attribute] = value
    n_structures = len(value)
    for name, current in candidate.items():
        if current is not None and len(current) != n_structures:
            candidate[name] = None
    structures._assign_frame_payload(candidate)
    return True


def _reconcile_composed_structure_state_association(item):
    """Align explicit chemical-state associations after composite conversion."""

    explicit = item._structure_chemical_state_indices
    if explicit is None:
        return

    n_structures = item.structures.n_structures
    if len(explicit) == n_structures:
        return

    if item.chemical_states is not None and item.chemical_states.n_chemical_states == 1:
        item._structure_chemical_state_indices = None
    else:
        import pandas as pd

        item._structure_chemical_state_indices = pd.array(
            [pd.NA] * n_structures,
            dtype="Int64",
        )


def _convert_to_h5msm(
    molecular_system,
    from_form,
    output_filename,
    selection,
    structure_indices,
    syntax,
    kwargs,
):
    """Write an explicitly selected modular schema through its owned codec."""
    from molsysmt import h5msm

    if output_filename is None:
        raise ValueError("output_filename is required for H5MSM conversion.")
    if from_form == "file:h5msm":
        from pathlib import Path

        source_path = Path(molecular_system)
        target_path = Path(output_filename)
        if target_path.exists() and source_path.samefile(target_path):
            from molsysmt._private.smonitor import ArgumentError

            raise ArgumentError(
                "output_filename",
                value=output_filename,
                caller="molsysmt.convert",
            )

    options = dict(kwargs)
    from molsysmt._private.h5msm_storage.versions import (
        DEFAULT_WRITE_VERSION,
        write_version,
    )

    version = write_version(options.pop("format_version", DEFAULT_WRITE_VERSION))
    for name in ("int_precision", "float_precision"):
        if name in options:
            from molsysmt._private.smonitor import ArgumentConflictError

            raise ArgumentConflictError(
                name,
                "format_version",
                reason=(
                    f"H5MSM {version} uses field-specific stored dtypes and does "
                    "not implement legacy global precision overrides. Omit "
                    f"{name}; structural floating series use float64 and typed "
                    "domain data keep their declared encoding."
                ),
                caller="molsysmt.convert",
            )
    for name, default in (
        ("compression", "gzip"),
        ("compression_opts", 4),
    ):
        value = options.pop(name, default)
        if value != default:
            raise ValueError(
                f"H5MSM {version} does not support the {name} conversion option yet."
            )

    if (
        version == "1.0"
        and from_form == "file:h5msm"
        and is_all(selection)
        and is_all(structure_indices)
        and not options
    ):
        from molsysmt._private.h5msm_storage.modular import rewrite_as_v1

        if rewrite_as_v1(molecular_system, output_filename):
            return output_filename

    target = h5msm_input_form(from_form)
    if target == "molsysmt.MolecularMechanics":
        from molsysmt._private.smonitor import ArgumentError

        mechanics = convert(
            molecular_system,
            to_form=target,
            selection=selection,
            structure_indices=structure_indices,
            syntax=syntax,
            **options,
        )
        if mechanics._atom_count() is None:
            raise ArgumentError(
                "molecular_system",
                caller="molsysmt.convert",
                message="Settings without atom vectors need an explicit atom count. "
                "Use h5msm.write_layers with mechanics_n_atoms or supply a MolSys.",
            )
        return h5msm.write_layers(
            output_filename,
            molecular_mechanics=mechanics,
            mechanics_n_atoms=mechanics._atom_count(),
            format_version=version,
        )

    if (
        from_form == target
        and is_all(selection)
        and is_all(structure_indices)
        and not options
    ):
        native = molecular_system
    else:
        native = convert(
            molecular_system,
            to_form=target,
            selection=selection,
            structure_indices=structure_indices,
            syntax=syntax,
            skip_digestion=True,
            **options,
        )
    structures = (
        native
        if target == "molsysmt.Structures"
        else getattr(native, "structures", None)
    )
    selected_assembly = (
        not is_all(selection)
        and structures is not None
        and structures.bioassembly is not None
    )
    # A single native projection with topology remaps assembly operations
    # during extraction. Independent providers cannot certify a shared chain axis.
    if selected_assembly and (
        not isinstance(from_form, str) or getattr(native, "topology", None) is None
    ):
        raise ValueError(
            f"H5MSM {version} cannot write an atom selection with bioassembly "
            "without a single source supplying the chain mapping."
        )
    if target == "molsysmt.Structures":
        return h5msm.write_layers(
            output_filename, structures=native, format_version=version
        )
    if target == "molsysmt.ChemicalStates":
        return h5msm.write_layers(
            output_filename, chemical_states=native, format_version=version
        )
    result = h5msm.write(native, output_filename, format_version=version)
    if selected_assembly:
        from molsysmt._recorda import captures_outputs

        if captures_outputs():
            record_execution(
                "h5msm_selected_assembly",
                format_version=version,
                n_chains=len(native.topology.chains),
                n_assemblies=len(structures.bioassembly),
                n_operations=sum(
                    len(entry["rotations"]) for entry in structures.bioassembly.values()
                ),
            )
    return result


# Keep the decorator import beside the public conversion boundary.
from smonitor import signal  # noqa: E402


@signal(tags=["api", "conversion"])
@recorded_call(
    "molsysmt.convert", "molecular_conversion", rejection=_conversion_rejection
)
@with_pdb_readers
@with_query_readers
@arg_digest()
def convert(
    molecular_system,
    to_form="molsysmt.MolSys",
    selection="all",
    structure_indices="all",
    syntax="MolSysMT",
    strict=False,
    return_report=False,
    skip_digestion=False,
    *,
    from_naming_scheme=None,
    cif_block_index=None,
    cif_split_models=False,
    return_recorda=False,
    **kwargs,
):
    """
    Converting a molecular system into another form or set of forms.

    This function converts a molecular system from its current form into one target form, or into
    multiple target forms. Optionally, a subset of atoms and/or structures can be selected using
    `selection` and `structure_indices` before the conversion takes place.


    Parameters
    ----------
    molecular_system : molecular system
        Molecular system in any supported MolSysMT format.
    to_form : str, list of str, or None, default='molsysmt.MolSys'
        Target form or forms for the conversion output.
    selection : str, list, tuple, or numpy.ndarray, default='all'
        Selection string or boolean/integer array specifying elements.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Structure indices (0-based) to include or process.
    syntax : str, default='MolSysMT'
        Selection syntax used to evaluate `selection` (e.g., 'MolSysMT', 'MDTraj').
    strict : bool, default=False
        Whether conversion warnings and fidelity losses are promoted to errors.
    return_report : bool, default=False
        Whether to return the conversion report together with the converted system.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.
    from_naming_scheme : str or none, default=None
        Explicit source group vocabulary: 'sequence', 'amber', 'ccd' or 'legacy'.
        None uses stored declarations and assessed unambiguous names. An explicit
        convention must agree with known declarations in the selected groups.
        Topology, MolSys, their typed dictionaries and H5MSM outputs retain the
        declaration; the input is unchanged.
        Native GRO and PDB readers apply an explicit declaration before initial group
        classification and candidate bond inference. This supplies reading
        context, not a chemical-state assignment or force-field validation.
        Semantic selections on these readers use that interpreted inventory;
        existing native types are not recomputed merely by adding metadata.
    cif_block_index : int, 'all', or none, default=None
        Zero-based data block position in one CIF or BinaryCIF file,
        optionally gzip-compressed, converted to ``molsysmt.Structures``,
        ``molsysmt.MolSys`` or ``molsysmt.Topology``.
        None keeps the standard file route. Atom selections and structure
        indices refer to the chosen block. Explicit atom indices and the full
        atom selection use the native Rust reader when no conversion audit
        or naming override is requested. This materialized reader accepts
        up to 512 MiB after decompression. Topology-dependent selections
        and conversion audits use the installed mmCIF provider on that block.
        With 'all', return a dictionary keyed by the original names of blocks
        containing atom sites, in file order. Apply each selection within
        each block.
    cif_split_models : bool, default=False
        Return the selected models of each CIF block as separate
        objects of the requested native form in selection order. Each object
        has its own atom axis. Without an explicit block position, read the
        first block. For all blocks, each dictionary value is a list.
    return_recorda : bool, default=False
        Return ``(native_result, operation_record)``. The first element includes
        the conversion report when ``return_report=True``.

    Returns
    -------
    molecular system or list of molecular systems or tuple
        The converted molecular system in the requested `to_form`. If `to_form` is a list,
        a list of converted systems is returned. With `return_report=True`, returns
        ``(output, report)`` or ``(outputs, reports)`` for multiple targets.
        CIF block dictionaries and separate-model lists have matching
        dictionary or list reports.


    Raises
    ------
    FormatError
        If a modular H5MSM 0.5/0.6 file is requested as
        ``molsysmt.H5MSMFileHandler``. This handler supports only 0.3/0.4;
        load modular files as resident MolSys objects.
    NotSupportedFormError
        If the input system or the requested target form is not supported.
    NotCompatibleConversionError
        If `strict=True` and the preflight classifies the conversion as lossy.
    ArgumentError
        If any input argument is invalid or inconsistent, including an
        out-of-range structure index.
    ArgumentConflictError
        If a legacy global int_precision or float_precision override is
        supplied for modular H5MSM 0.5/0.6. These schemas use field-specific
        encodings; omit those overrides rather than requesting a global cast.
    MolecularSystemVerificationError
        If form loading, detection or complementary-system inspection cannot
        finish because of an operational failure. The original exception chain
        is retained; this does not declare the molecular input malformed.


    Notes
    -----
    - Supported molecular-system forms are summarized in :ref:`Introduction_Forms`.
    - Selection strings must follow one of the syntaxes described in
      :ref:`Introduction_Selection`.
    - Explicit structure indices are validated before a conversion adapter is called.
    - Mechanical companions must agree with the complete atom count before
      selection. Match their atom order before composition. For an OpenMM
      constructor, Recorda output capture identifies the populated sources
      of each supported setting in 'control_providers'. Explicit arguments
      take precedence over the last populated source.
    - A UniProt accession provides one FASTA record and a sequence topology
      without atoms. Select groups on the resulting topology.
    - An AlphaFold DB identifier selects its fragment and optional advertised
      model version. The amino acid string comes from the matching descriptor.
      Its sequence positions do not establish a map to coordinate groups.
      Use a native projection to subset the structure. Raw PDB and BinaryCIF
      downloads and the parsed document require the complete model.
      Use ``get_missing_bonds=False`` on native and aligned topology routes to
      disable inference during selection and projection.
    - For PDB identifiers, raw files and parsed containers represent complete
      entries. Convert to MolSys for a subset. MDTraj and OpenMM topology
      exports use the aligned native inventory. On CIF inputs and PDB IDs,
      ``get_missing_bonds=False`` also disables inference during selection.
      PDBFixer reads the deposited PDB file and uses the first model unless
      a single model position is supplied.
    - For a PDB path or PDB text, OpenMM PDBFile preserves model order and repetitions.
      Modeller and Simulation use the first selected model. PDBFixer reads
      model zero by default or a single explicit position. The direct readers
      require ordered atom records across models. A native MolSys can instead
      match reordered records by site when the site identities are consistent.
      Direct OpenMM readers assign standard bonds. For declared bonds alone,
      read a MolSys with get_missing_bonds=False before exporting to OpenMM.
      To retain that graph in PDBFixer, export the OpenMM Modeller to
      PDBFixer. The direct MolSys to PDBFixer route uses the PDB reader.
      Supply coordinates when exporting an OpenMM Topology to a coordinate
      carrier. A bare MDTraj Topology lacks the force-field parameters needed
      for a GROMACS topology export.
    - PDB and OpenMM Modeller inputs to OpenMM System accept the configured
      solvent model and nonbonded options. Only these two System adapters
      expose rigid_water, flexible_constraints and hydrogen_mass together.
    - When importing an OpenMM Topology and a companion coordinate source
      into PDBFixer, the first selected pose supplies the coordinates. A
      periodic cell resolved from the companion follows that same selection.
      The imported topology keeps unique atoms in source order.
    - A matching PDB and XTC may be supplied together. Static atom selections
      use the PDB inventory. Coordinates, simulation step IDs, times and boxes
      follow the selected XTC positions, including repetitions.
    - Converting an AMBER parameter file to an OpenMM AmberPrmtopFile requires
      the full inventory in source order. A subset or reordering raises
      NotImplementedMethodError.
    - When constructing an OpenMM System, Context or Simulation from
      MolSys or OpenMM Topology, each selected atom occurs once in source
      order. A System stores force parameters and default box vectors.
      A Context can also receive one set of positions. A Simulation keeps
      an independent topology and uses the first selected structure for
      positions and box. Supply coordinates alongside a bare topology for
      a Simulation. The report flags omitted atom labels in System and
      Context, omitted native observations and extra Simulation poses.
      Request a periodic method explicitly. A box alone does not select one.
    - For OpenMM Context construction, supply OpenMM device options with
      platform_properties. Property values are strings. Query effective values
      with context.getPlatform().getPropertyValue(context, name).
    - OpenFF Topology supplies at most one position set to native Structures
      and MolSys. Pass ``use_first_conformers=True`` for multiple molecules
      only when their first conformers share a coordinate system. The box
      travels independently. Use OpenFF Molecule to keep all conformers.
      MolSys retains supplied partial charges and leaves gaps for molecules
      without assignments. Formal charges must be integer counts of elementary
      charge. Check the report for selected OpenFF atom map labels omitted
      from native inventories and partial charges omitted by topology exports.
      Native OpenFF import uses contiguous residue names and numbers within
      a molecule to declare groups. Insertion codes separate groups and are
      omitted from the native fields. Export to OpenMM from MolSys requires
      declared groups on the selected atoms.
    - SMILES text and files retain written hydrogen atoms. Select positions
      on the original graph. For an RDKit comparison, pass ``remove_hs=True``
      to convert ordinary hydrogens to counts after selection. Atom maps,
      isotopes, hydrides, molecular hydrogen and stereo-defining hydrogen
      atoms are protected. Use ``return_report=True`` to check for a changed
      atom inventory. Native imports omit map numbers and record names.
      OpenFF cannot retain isotope labels and rejects them.
    - RDKit export from MolSys and OpenFF Molecule keeps unique atoms in
      request order and carries independent fractional bond orders. The
      direct OpenFF route also keeps atom map numbers on their atoms.
    - MDTraj and ParmEd exchange selected segment IDs, coordinates and
      cell lengths and angles. ParmEd requires numeric orders for retained
      bonds. The report identifies missing orders, generated identifiers
      and times omitted from a trajectory. Strict conversion rejects
      these losses. The return to MDTraj cannot recover the original times.
    - A ParmEd Structure supplies atom type labels and assigned partial
      charges to MolSys. The structural import omits the effective potential.
      Inspect the report before reusing the result for mechanics. Direct
      export to OpenMM Topology or Modeller retains insertion codes.
      Automatic OpenMM model construction rejects detected force-field
      assignments on the source, including explicit zero interactions.
      Atomic masses alone do not prevent on-demand parameterization.
      Direct ParmEd PDB, MOL2 and PSF exports require new file paths.
      They write distinct atoms in source order. PDB keeps insertion
      codes and formal charges. MOL2 writes one structure. PSF needs
      assigned charges and force-field types and omits coordinates.
      A bare native or OpenMM topology cannot write a PSF. Read either
      a PSF file or an OpenMM CharmmPsfFile into MolSys to keep working
      charges and types. Native PSF output uses the reference covalent
      graph and element masses. Keep the original file for custom masses.
    - For a single source, a registered direct adapter takes priority over
      a fallback through MolSys. On that fallback, select on the source
      once. The final writer receives the selected native inventory and
      the requested output path. Check the report for OpenFF and RDKit
      map labels lost on import and for partial charges omitted by the
      destination, for example MolSysBuilder. Recorda captures the axes
      used by each adapter in the executed conversion path.
    - Converting a MolSysBuilder to another builder applies the atom and
      structure selections to an independent editable copy. Pending component
      reconstruction stays pending. Converting the builder to MolSys first
      finalizes its inventory on a copy and then extracts the selection.
    - In a reference-plus-trajectory composition, structure indices address the
      trajectory axis. The off-axis reference contributes inventory, not
      broadcast observations; its own representative is never indexed using
      the requested trajectory positions.
      Multiple chemical states acquire unknown trajectory associations. Named
      analyses on that reference require an explicit structure mapping and
      otherwise reject; matching selected counts do not establish correspondence.
    - Writing a MolSys to a new .cif, .bcif or gzip path exports a primary
      coordinate inventory, a shared cell when present, assembly operations
      on retained chains and typed covalent connections. Use
      ``return_report=True`` to inspect field losses. Keep the original
      ModelCIF for its quality tables. Read with ``get_missing_bonds=False``
      to keep only declared connectivity.
    - Reading mmCIF or BinaryCIF into MolSys retains explicit formal zero
      separately from missing charge. Aligned models share their atom
      inventory. Distinct deposited chemical assignments or bond tables
      become separate states associated with their structures. Query the
      native result with ``chemical_state="structure"`` and a homogeneous
      structure selection. Native PDB writers use the reference chemical
      state and leave zero formal charges blank. Use H5MSM to retain both
      distinctions on export.
    - Selections from XTC or DCD that mix structures with and without cells
      retain the coordinates and omit the box series. The conversion report
      identifies this loss and strict conversion rejects the selection.
    - An OpenMM State can supply its captured coordinates and velocities to
      native Structures, together with its time and box. Conversion reports
      list omitted observations, including the simulation step and any
      captured forces or energies. XYZ also omits time, box and velocities.
      Imports of OpenMM inventories into native Topology or MolSys report
      insertion codes on the selected groups that the native inventory omits.
      For Topology, Modeller, Simulation and PDBFixer sources, set
      ``get_missing_bonds=False`` to suppress template inference when the
      source has no bonds. Any declared bonds take precedence.
    - MDAnalysis inventories use explicit elements before atom types.
      Nonblank chain IDs identify chains within each segment. Native
      chain names keep segment labels, which MDTraj stores on groups.
      Reports flag omitted insertion codes, distinct residue numbers and
      separate type labels. MDTraj rejects a retained group spanning
      multiple chains. AtomGroup inventory conversions keep unique parent
      atoms in parent order.
    - Reports for MDAnalysis trajectories check optional fields on the
      selected source structures. They flag dropped forces, incomplete series
      and positional times assigned by the destination. Materializing an
      independent MDAnalysis inventory requires unique parent atom positions.
    - Whole-inventory OpenFF Molecule copies and conformer selections retain
      the provider's metadata. RDKit to OpenFF refuses selected explicit
      isotopes that the destination cannot represent. SMILES exports serialize
      the selected graph and report omitted conformers and assigned charges.
    - MDTraj HDF5 paths and readers can project selected positions directly
      to an MDTraj Trajectory, including files without an embedded topology.
      The report identifies stored velocities, temperature and energies that
      the target omits, and identifies position-based times when the file
      omits its time series. Use Structures or H5MSM to keep the stored fields.
    - The native GRO route reads the first entry, including an available
      title time in ps and step label. It reads variable fixed-width coordinates
      and keeps missing velocity vectors separate from explicit zero vectors.
    - For declared mechanical arguments, explicit conversion keywords take
      precedence over supported stored source settings, then library defaults.
      Explicit None remains an override, for example to disable a stored
      implicit-solvent request. Newly read source settings pass the adapter's
      argument boundary. This neither edits the source nor certifies support
      for arbitrary mechanics fields absent from that adapter's signature.
      With a separate MolecularMechanics or MolecularMechanicsDict provider,
      supported OpenMM constructors receive these settings at construction.
      The last provider of each stored setting wins. Unsupported fields
      and ambiguous constructor inputs are rejected.
    - Standalone mechanics selections use caller order. A MolSys projection
      follows the selected inventory. Changing the atom inventory drops
      whole-system particle tables and saved parameter sets, even for a
      MolSys-to-MolSys conversion or H5MSM output. A flat mechanics dictionary
      also omits named reports. Use ``strict=True`` to reject detected losses
      before writing or ``return_report=True`` to inspect them. For mechanics-only H5MSM output
      supply an atom vector or use ``h5msm.write_layers`` with ``mechanics_n_atoms``.
    - Conversion reports audit stored and explicitly supplied group-name
      declarations as topology metadata. Targets that retain labels alone report
      this loss; strict=True rejects it before creating or replacing a target.
      Default conversion retains its existing policy of permitting detected loss.
      Reports also expose omitted named analyses and invalidated evaluated
      interaction coverage when a source declaration is added to the result.
    - A native MolSys or Structures exported to XYZ retains the requested
      coordinates in their selected order, including repeated positions.
      Missing coordinates prevent conversion. An explicit empty selection
      retains its empty axis. The scoped report identifies selected atom
      IDs, names and elements, stored step IDs, times, boxes and named
      structure columns that the coordinate array cannot carry. Alternate
      locations count as a loss only at requested atoms and structures.
      Strict mode refuses a reported loss.
    - Source naming interpretation never renames groups or changes their chemical
      state. Explicit declarations are checked on selected groups before writing
      a target. Native one-letter projection reads topology directly without
      copying coordinates. Explicit group_indices preserve order/repetitions for
      that projection and new group construction from sequence text. Existing
      group-only inventories retain the unique-index extraction contract. These
      indices cannot compete with a non-all selection; no atomic axis is invented.
    - A PRMTOP file or OpenMM AmberPrmtopFile supplies molecule boundaries
      through ``ATOMS_PER_MOLECULE`` when present. Native conversion checks
      the full particle inventory and group boundaries before selection.
      Without the table, the native hierarchy uses its usual inference.
      A standalone OpenMM Topology lacks the PRMTOP molecule table.
    - Sequence text selections use original group positions. One-letter
      projection omits terminal caps after selection. FASTA, PIR and SeqRecord
      sources require complete records. Biopython Seq selections retain
      undefined positions in memory. FASTA and PIR export requires a letter
      at every selected position and replaces the destination only after
      successful serialization. Sequence inputs have no coordinate
      structures. A file with multiple records produces one result per record
      for one-letter text, Seq and SeqRecord destinations. Projecting a native
      inventory to a single sequence concatenates its contributing groups.
      FASTA and PIR protein files produce an atom-free Topology or MolSys
      with a chain, molecule and entity for each record, even when empty.
      The native hierarchy assigns local entity IDs and keeps PIR IDs as
      chain labels. Keep SeqRecord output to retain PIR type annotations.
      Native conversion rejects gaps, stops and explicit nucleotide records.
      With Recorda output capture, the conversion leg includes record and
      group counts and label conventions in ``sequence_inventory``.
    - MDTraj PDB, GRO and HDF5 readers can supply an inventory and structures.
      A native MolSys keeps each selected atom once in topology order.
      Structures keeps repeated positions and omits the inventory.
      The report identifies this loss when a topology is present. Strict
      conversion rejects it. On GRO, the reader graph has partial coverage
      and unknown bond provenance. An explicit MDTraj topology can accompany
      the reader in either order when their atom labels match.
    - For MDTraj inventories, the report flags nonblank segment IDs on
      retained groups. Native Topology omits retained bonds and formal
      charges. MolSys keeps the supplied integer order and reports a bond
      label that cannot be recovered from the native fields. For example,
      a Double label alone does not supply an integer order. Strict mode
      rejects these losses before conversion.
    - From MDTraj to OpenMM, Topology keeps the selected inventory and
      omits the trajectory. Modeller takes positions and the periodic cell
      from the first selected structure. The report identifies omitted
      times, extra structures and nonblank segment IDs. For a bare MDTraj
      topology, supply coordinates on the full or retained atom axis in
      source order. The direct OpenMM inventory preserves typed bonds
      independently of their integer order.
    - Reports classify semantics only within their ``audited_scopes``. Inspect
      ``is_exhaustive`` before treating an ``equivalent`` outcome as a claim
      about the complete represented source state. Strict lossy conversions
      are rejected before target creation.
    - Missing source information is not a loss. A report issue is created only
      for an attribute available on the source instance or for an audited
      adapter limitation.
    - Ordinary conversions do not construct a preflight report. This keeps the
      reporting layer opt-in when neither `strict` nor `return_report` is used.
    - Converting native mechanics to ``molsysmt.MolecularMechanicsDict``
      projects working values to a plain dictionary by default. Use
      ``format_version="1.0"`` to preserve typed columns, named assignments
      and saved parameter sets, including mapped particle parameters. Flat
      projection omits these tables. OpenMM construction from settings and
      ParmEd structural export reject an explicit working particle table.
      Converting a dictionary to the same form
      retains its representation unless an upgrade is requested.
    - Convert MolSys or an H5MSM trajectory to ``molsysmt.StructuresDict``
      through Structures. Only the structural series are projected. The
      dictionary cannot carry the topology or chemical states. Use
      ``strict=True`` to reject detected losses.
    - To read AMBER MDCRD, supply the matching topology's ``n_atoms`` and
      ``box_shape="none"`` or ``"orthorhombic"``. The latter asserts right
      angles from an independent source. Target ``molsysmt.MDCRDFileHandler``
      for repeated queries and bounded iteration. Target ``molsysmt.Structures``
      with positional selections for a resident array. Only the reader or a
      complete file copy retains the title. Convert the reader to MolSys to
      obtain a coordinate-only system.
    - Native GROMACS TOP import expands the molecule list in order. ParmEd
      preprocesses includes with ``FLEXIBLE`` defined. MolSys keeps a partial
      explicit graph, force-field type labels and available charges. Topology
      keeps the stable inventory. Preserve the source files for parameters.
    - ViewerJSON projects positions in nm and optional times in ps and box
      vectors in nm. It omits the molecule hierarchy and observations such
      as velocities and occupancies. Inspect the scoped report before using
      this projection. Converting a loaded molsysviewer.View to MolSys
      returns an independent molecular snapshot without presentation state.
    - MolSysMT coordinate dumps (``file:xyz``) and ``file:xyznpy`` reach
      Structures and MolSys through ``XYZ``. The file reader applies both
      selections once. ASCII reads into XYZ sort atom positions, while
      binary reads retain request order. Same-format subsets retain
      request order on both axes. Stored coordinates use nm.
    - Converting to ``file:h5msm`` writes H5MSM 1.0 by default and preserves
      stored mechanics without recalculating or rebinding assignments.
      Explicit ``format_version="0.5"`` selects the mechanics-free schema;
      ``format_version="0.6"`` selects the experimental schema. With a single
      modular source file, all atoms and structures, and ordinary conversion
      options, writing 1.0 re-encodes independent layers directly. It retains
      absent and present-empty layers, axis links, and the original 0.5/0.6
      root metadata. Use a new destination. This migration loads the stored
      layers into memory. Legacy 0.3 and 0.4 files remain readable and can be
      converted to a new H5MSM path. Version-specific migration helpers keep
      their named 0.5 destination.
    - When a single source projects to MolSys with topology, H5MSM can
      store a selected atom inventory and its remapped biological assemblies.
      Each retained operation requires all its referenced chains. Structures
      alone cannot supply this mapping. A selection that retains assembly
      metadata from independent providers also requires a single aligned
      MolSys before writing.
    - Modular H5MSM writing uses field-specific stored dtypes. Structural
      floating series use float64; typed chemistry/mechanics payloads retain
      their declared encodings. Explicit ``int_precision`` or
      ``float_precision`` controls are rejected before file publication,
      including their legacy 'single'/'double' values. Omitting those controls
      preserves the default codec and does not round stored assignments.
    - Loading one H5MSM 0.5 path as one MolSys uses the reader's fresh resident
      graph without a second eager snapshot by default. Repeated loads remain
      independent; explicit ``copy_if_all=True`` still requests that snapshot.
      Existing resident inputs retain their independent-copy default. This
      optimization does not provide lazy or selective file-backed coordinates.
    - Converting a single H5MSM 0.5 path to ``molsysmt.Topology`` reads only
      its stored Topology layer with all atoms/structures, default MolSysMT
      syntax and no strict/report, source-naming or extra converter options.
      The result is an independent resident inventory. Static tables may load
      in full; unrequested layers are neither loaded nor fully validated.
      Other conversion contexts retain their existing loading behavior.
    - When a one-pose native or PDB inventory accompanies a longer
      coordinate series, the selected atoms follow inventory order in the
      assembled MolSys. The series supplies structure order and repetitions.
      A reference pose cannot assign a state to a multi-state trajectory.
    - Native MolSys exports to OpenMM Topology or Modeller and MDTraj
      Topology or Trajectory accept ``chemical_state="reference"`` (default),
      a state index, or ``"structure"``. The last requires one known state
      shared by the selected structures. Bonds and formal charges come from
      the same state. The report identifies that state and flags collapse
      of a multi-state inventory. Modeller carries the first selected pose.
    - A CHARMM PSF and CRD can be supplied in either order as paths or OpenMM
      objects. The PSF supplies the inventory, bonds, charges, force-field
      labels and optional box. The CRD supplies coordinates in atom order.
      Before selection, both sources must agree on atom counts, names and
      group boundaries, with increasing CRD serials. Segment labels can
      differ. The native result omits PSF particle masses.
    - A native Topology and Structures pair accepts explicit ``copy_if_all``.
      Topology always detaches; False can adopt unowned Structures for an all-axis
      request, while an already owned Structures still detaches. Subsets use the
      same ascending source atom order for inventory and coordinates; structure
      order/repetitions remain unchanged. Missing chemical states stay absent.
    - A native ChemicalStates (or ChemicalStatesDict) and Structures pair can
      compose a topology-free MolSys, in either item order. Supplying the pair
      declares that their atom indices correspond; full axis counts must agree.
      Atom and structure index selections remap the two domains together.
      The reference chemical state is preserved, but multiple states acquire
      no inferred per-structure assignment. The default result is independent;
      ``copy_if_all=False`` shares native domains only for full-axis conversion.
    - Standalone native Topology, ChemicalStates (or ChemicalStatesDict),
      Structures and MolecularMechanics (or MolecularMechanicsDict)
      providers can compose one system.
      The chemical provider owns all states; pure Topology supplies stable
      inventory only. Complete atom axes must agree before selection, and
      repeated explicit domains are rejected. Mechanical values,
      settings and assignment provenance are transported without recalculation
      or certification. Existing stale assignments stay stale on projection.
      Structures receive no inferred assignment when several chemical states
      exist. The default output is independent. ``copy_if_all=False`` suppresses
      the final full-axis snapshot, but existing single-owner rules still detach
      attached Topology, ChemicalStates and Structures domains; unowned structures
      and the supplied mechanics can be shared. Selections produce a new subset.
    - An explicit ChemicalStates (or ChemicalStatesDict) provider can also join
      standalone native domains and one coordinate-only source, such as a DCD.
      Only requested structures are loaded before assembling the common atom
      axis and applying atom selection. Sources that also declare inventory or
      chemistry are not silently projected to coordinates by this route.
    - Complementary partial MolSys objects or H5MSM 0.5 files are composed
      before selections. Supplying their list declares positional atom and
      structure correspondence; matching counts do not establish origin.
      Each topology, chemistry and Structures domain must have one provider;
      interaction names must be distinct and full axes must agree. Missing
      domains and unknown structure-to-state assignments stay absent/unknown.
      The default output is independent. Topology is always copied for its
      single-owner contract, even with ``copy_if_all=False``. This route loads
      stored arrays and permits one nonempty mechanical provider with matching
      atom rows. Original reports, including report-only storage, are preserved
      without recalculation. Repeated nonempty mechanical providers are refused.


    See Also
    --------
    :func:`molsysmt.basic.select`
        Select elements of a molecular system.
    :func:`molsysmt.basic.get_form`
        Retrieve the form of a molecular system.
    :func:`molsysmt.basic.extract`
        Extract a subset of a molecular system.


    Examples
    --------
    >>> import molsysmt as msm
    >>> molsys_A = msm.systems['T4 lysozyme L99A']['181l.bcif.gz']
    >>> msm.get_form(molsys_A)
    'file:bcif.gz'
    >>> molsys_B = msm.convert(molsys_A, to_form='molsysmt.MolSys')
    >>> msm.get_form(molsys_B)
    'molsysmt.MolSys'
    >>> _, report = msm.convert(molsys_B, to_form='molsysmt.Topology', return_report=True)
    >>> report.outcome in {'exact', 'equivalent', 'lossy'}
    True

    Interpreting source group names without changing their chemical state:

    >>> msm.convert('amino_acids_3:GlhHid', to_form='string:amino_acids_1',
    ...             from_naming_scheme='amber')
    'EH'

    Composing separately held chemical and structural domains:

    >>> import numpy as np
    >>> from molsysmt.native import ChemicalStates, Structures
    >>> states = ChemicalStates(n_atoms=2)
    >>> states.append_state()
    0
    >>> structures = Structures()
    >>> structures.append(coordinates=msm.pyunitwizard.quantity(np.zeros((1, 2, 3)), 'nm'))
    >>> partial = msm.convert([states, structures], selection=[1, 0])
    >>> partial.topology is None
    True
    >>> msm.get(partial, n_atoms=True, n_structures=True)
    [2, 1]

    Migrating a modular file with a present-empty interaction layer:

    >>> from pathlib import Path
    >>> from tempfile import TemporaryDirectory
    >>> with TemporaryDirectory() as directory:
    ...     source = Path(directory) / 'analysis_05.h5msm'
    ...     target = Path(directory) / 'analysis_10.h5msm'
    ...     _ = msm.h5msm.write_layers(source, interactions={})
    ...     _ = msm.convert(source, to_form=target, format_version='1.0')
    ...     msm.h5msm.read_layers(target, layers='interactions')
    {'interactions': {}}

    Reading the coordinate block of a CIF file:

    >>> with TemporaryDirectory() as directory:
    ...     source = Path(directory) / 'pose.cif'
    ...     _ = source.write_text(
    ...         "data_notes\\n_entry.id notes\\n"
    ...         "data_pose\\n_atom_site.id 1\\n_atom_site.label_asym_id A\\n"
    ...         "_atom_site.label_alt_id .\\n_atom_site.Cartn_x 1\\n"
    ...         "_atom_site.Cartn_y 2\\n_atom_site.Cartn_z 3\\n")
    ...     molsys = msm.convert(source, to_form='molsysmt.Structures', cif_block_index=1)
    ...     molsys.coordinates.shape
    ...     blocks = msm.convert(source, to_form='molsysmt.Structures',
    ...                          cif_block_index='all', cif_split_models=True)
    ...     [(name, len(models)) for name, models in blocks.items()]
    (1, 1, 3)
    [('pose', 1)]

    Reading selected atom positions from a compressed BinaryCIF block.

    >>> source = msm.systems["chicken villin HP35"]["1vii.bcif.gz"]
    >>> molsys = msm.convert(source, to_form="molsysmt.Structures",
    ...                      cif_block_index=0, selection=[5, 0, 5])
    >>> molsys.coordinates.shape
    (1, 3, 3)


    .. admonition:: Tutorial with more examples

       See the following tutorial for a practical demonstration of how to use this function,
       along with additional examples:
       :ref:`Tutorial_Convert`.

    .. versionadded:: 1.0.0
    """

    from molsysmt._private.conversion_shortcuts import _multiple_conversion_shortcuts
    from molsysmt._private.h5msm import (
        has_h5msm_path,
        maybe_read_modular_h5msm,
        validate_h5msm_handler_target,
    )
    from molsysmt._private.h5msm_storage.versions import DEFAULT_WRITE_VERSION

    from . import get_form

    output = None

    incoming_system = molecular_system
    validate_h5msm_handler_target(molecular_system, to_form)
    # A complete static target needs neither trajectory payloads nor joins to
    # other stored axes. Context-sensitive selections/reports keep their route.
    topology_only = (
        to_form == "molsysmt.Topology"
        and not isinstance(molecular_system, (list, tuple))
        and is_all(selection)
        and is_all(structure_indices)
        and syntax == "MolSysMT"
        and not strict
        and not return_report
        and from_naming_scheme is None
        and not kwargs
    )
    mechanics_target = to_form in (
        "molsysmt.MolecularMechanics",
        "molsysmt.MolecularMechanicsDict",
    ) and not isinstance(molecular_system, (list, tuple))
    mechanics_only = (
        mechanics_target
        and is_all(selection)
        and is_all(structure_indices)
        and syntax == "MolSysMT"
        and not strict
        and not return_report
        and from_naming_scheme is None
        and not kwargs
    )
    # A whole-file rewrite can preserve independent layers and their maps even
    # when no single native MolSys can represent the stored composition.
    independent_h5msm_write = (
        kwargs.get("format_version", DEFAULT_WRITE_VERSION) == "1.0"
        and not isinstance(to_form, (list, tuple))
        and (to_form == "file:h5msm" or has_h5msm_path(to_form))
        and not isinstance(molecular_system, (list, tuple))
        and has_h5msm_path(molecular_system)
        and is_all(selection)
        and is_all(structure_indices)
        and from_naming_scheme is None
        and not strict
        and not return_report
        and kwargs.keys()
        <= {"format_version", "output_filename", "compression", "compression_opts"}
    )
    if not independent_h5msm_write:
        molecular_system = maybe_read_modular_h5msm(
            molecular_system,
            topology_only=topology_only,
            mechanics_only=mechanics_only,
            allow_standalone_mechanics=mechanics_target,
        )
    fresh_file_result = molecular_system is not incoming_system and not isinstance(
        incoming_system, (list, tuple)
    )
    from molsysmt._private.native_composition import compose_partial_molsys

    molecular_system = compose_partial_molsys(molecular_system)
    from_form = get_form(molecular_system)

    if isinstance(from_form, (list, tuple)):
        if len(from_form) == 1:
            molecular_system = molecular_system[0]
            from_form = from_form[0]

    record_execution("source", forms=from_form, materialized_h5msm=fresh_file_result)
    if fresh_file_result:
        record_conversion("file:h5msm", from_form, maybe_read_modular_h5msm, {})

    cif_source_form = None
    if cif_block_index is not None or cif_split_models:
        from molsysmt._private.smonitor import ArgumentError
        from molsysmt.form.file_cif._structures import (
            read_block_as_container,
            read_structures,
        )

        if from_form not in (
            "file:cif",
            "file:cif.gz",
            "file:bcif",
            "file:bcif.gz",
        ) or to_form not in (
            "molsysmt.Structures",
            "molsysmt.MolSys",
            "molsysmt.Topology",
        ):
            raise ArgumentError(
                "cif_block_index"
                if cif_block_index is not None
                else "cif_split_models",
                caller="molsysmt.convert",
                message="Block and model selection requires one CIF or BinaryCIF input and a native Structures, MolSys or Topology target.",
            )
        if "atom_indices" in kwargs and not is_all(selection):
            raise ArgumentError(
                "atom_indices",
                caller="molsysmt.convert",
                message="Use either selection or explicit element indices, not both.",
            )
        indexed_selection = isinstance(selection, (list, tuple, np.ndarray)) and all(
            isinstance(value, (int, np.integer))
            and not isinstance(value, (bool, np.bool_))
            for value in selection
        )
        if (
            to_form == "molsysmt.Structures"
            and (is_all(selection) or indexed_selection)
            and not strict
            and not return_report
            and from_naming_scheme is None
            and kwargs.keys() <= {"atom_indices"}
        ):
            atoms = kwargs.get("atom_indices", selection)
            record_conversion(
                from_form,
                to_form,
                read_structures,
                {"atom_indices": atoms, "structure_indices": structure_indices},
            )
            return read_structures(
                molecular_system,
                atoms,
                structure_indices,
                block_index=cif_block_index,
                split_models=cif_split_models,
            )

        if (
            to_form != "molsysmt.Structures"
            or cif_block_index == "all"
            or cif_split_models
        ):
            from molsysmt.form.file_cif._structure_collection import (
                convert_cif_collection,
            )

            return convert_cif_collection(
                molecular_system,
                from_form,
                cif_block_index,
                cif_split_models,
                selection,
                structure_indices,
                syntax,
                strict,
                return_report,
                from_naming_scheme,
                indexed_selection,
                kwargs,
                target=to_form,
            )

        cif_source_form = from_form
        from_form = "mmcif.PdbxContainers.DataContainer"
        record_conversion(cif_source_form, from_form, read_block_as_container, {})
        molecular_system = read_block_as_container(molecular_system, cif_block_index)

    if from_form in ("string:pdb_id", "string:alphafold_id"):
        from molsysmt.form._structure_entry import unsupported_entry_axis

        # Counting structures can itself fetch the entry.
        for target in to_form if isinstance(to_form, (list, tuple)) else (to_form,):
            if problem := unsupported_entry_axis(
                from_form, target, selection, structure_indices, kwargs
            ):
                raise NotImplementedMethodError(
                    method=from_form, arguments=[problem[0]], message=problem[2]
                )

    from ._index_validation import validate_structure_indices

    count_getter = None
    if from_form == "openff.Topology" and kwargs.get("use_first_conformers") is True:
        from molsysmt.form.openff_Topology._geometry import describe_geometry

        # The caller has identified the first conformers as one common pose.
        def count_getter(_element):
            return describe_geometry(
                molecular_system, use_first_conformers=True
            ).n_structures

    structure_indices = validate_structure_indices(
        molecular_system,
        structure_indices,
        "molsysmt.convert",
        count_getter=count_getter,
    )

    # If to_form is a list, convert is invoked iteratively

    if isinstance(to_form, (list, tuple)):
        output = []
        reports = []
        for item_out in to_form:
            converted = convert(
                molecular_system,
                to_form=item_out,
                selection=selection,
                structure_indices=structure_indices,
                syntax=syntax,
                strict=strict,
                return_report=return_report,
                skip_digestion=True,
                from_naming_scheme=from_naming_scheme,
                **kwargs,
            )
            if return_report:
                item_output, item_report = converted
                output.append(item_output)
                reports.append(item_report)
            else:
                output.append(converted)
        return (output, reports) if return_report else output

    from molsysmt._private.mechanical_model import (
        CONSTRUCTION_TARGETS,
        MECHANICS_FORMS,
        SUPPORTED,
        construction_carrier,
        reject_unsupported,
    )

    supplied_integrator = kwargs.get("integrator")
    if supplied_integrator is not None and not isinstance(supplied_integrator, str):
        from molsysmt._private.smonitor import ArgumentConflictError, ArgumentError

        if to_form != "openmm.Context":
            raise ArgumentError(
                "integrator",
                caller="molsysmt.convert",
                message="A configured OpenMM Integrator is supported for openmm.Context.",
            )
        for option in ("temperature", "friction", "time_step"):
            if option in kwargs:
                raise ArgumentConflictError(
                    "integrator",
                    option,
                    caller="molsysmt.convert",
                    reason="Set integration parameters on the supplied integrator.",
                )

    composite_forms = None
    model_controls = None
    if to_form in CONSTRUCTION_TARGETS:
        supported = SUPPORTED
        if to_form == "openmm.System" and from_form in ("file:pdb", "openmm.Modeller"):
            # These two adapters explicitly forward the legacy createSystem controls.
            supported += ("rigid_water", "hydrogen_mass", "flexible_constraints")
        controls = reject_unsupported(
            molecular_system,
            caller="molsysmt.basic.convert",
            overrides=kwargs,
            supported=supported,
        )
        if isinstance(from_form, (list, tuple)) and MECHANICS_FORMS.intersection(
            from_form
        ):
            # Physical controls are inputs to the constructor. The output System
            # has no setters for applying them after the generic attribute join.
            carrier = construction_carrier(from_form, to_form)
            composite_forms = tuple(from_form)
            molecular_system, from_form = molecular_system[carrier], from_form[carrier]
            model_controls = controls
            record_execution(
                "mechanics_composition",
                source_forms=list(composite_forms),
                carrier_index=carrier,
                origins={key: control["origin"] for key, control in controls.items()},
            )

    # A one-pose reader cannot supply the trajectory's selected structure
    # links, cell or position series. Build those axes before the engine
    # resolves a state, and audit exactly the inventory the engine receives.
    if isinstance(from_form, (list, tuple)):
        from molsysmt._private.native_composition import (
            compose_mechanics,
            needs_reference_projection,
        )

        assembled = compose_mechanics(molecular_system, from_form, to_form)
        if assembled is not None:
            composite_forms = tuple(from_form)
            record_conversion(from_form, "molsysmt.MolSys", compose_mechanics, {})
            molecular_system, from_form = assembled, "molsysmt.MolSys"

        if isinstance(from_form, (list, tuple)) and needs_reference_projection(
            molecular_system, from_form, to_form
        ):
            composite_forms = tuple(from_form)
            molecular_system = _convert_multiple_to_one(
                molecular_system,
                from_form,
                selection=selection,
                structure_indices=structure_indices,
                syntax=syntax,
            )
            from_form = "molsysmt.MolSys"
            selection = structure_indices = "all"

    if from_form != "file:mdcrd" and ("n_atoms" in kwargs or "box_shape" in kwargs):
        from molsysmt._private.smonitor import ArgumentError

        raise ArgumentError(
            "n_atoms" if "n_atoms" in kwargs else "box_shape",
            caller="molsysmt.convert",
            message="Supply the MDCRD layout only when opening the original file.",
        )

    if isinstance(from_form, str) and from_form in SEQUENCES:
        if problem := unsupported_axis(from_form, selection, structure_indices, kwargs):
            reject_axis(from_form, canonical_target_form(to_form), problem)

    if isinstance(from_form, str) and from_form in SMILES:
        target = canonical_target_form(to_form)
        if problem := unsupported_smiles_axis(
            from_form, target, selection, structure_indices, kwargs
        ):
            reject_smiles_axis(from_form, target, problem)

    report = None
    if strict or return_report:
        from molsysmt._private.conversion_report import build_conversion_report

        report = build_conversion_report(
            molecular_system,
            from_form,
            to_form,
            selection=selection,
            structure_indices=structure_indices,
            syntax=syntax,
            converter_options=kwargs,
            from_naming_scheme=from_naming_scheme,
        )
        if composite_forms is not None or cif_source_form is not None:
            from dataclasses import replace

            report = replace(report, from_form=cif_source_form or composite_forms)
        domain = (
            "mdtraj_reader" if mdtraj_reader_projection(from_form, to_form) else None
        )
        if isinstance(from_form, str):
            if from_form in {
                "MDAnalysis.Topology",
                "MDAnalysis.Universe",
                "MDAnalysis.AtomGroup",
            } and to_form in {
                "molsysmt.MolSys",
                "molsysmt.Topology",
                "mdtraj.Trajectory",
                "file:h5msm",
            }:
                domain = "mdanalysis"
            elif from_form in SEQUENCES:
                domain = "sequence"
            elif from_form in (*SMILES, "rdkit.Mol", "openff.Molecule"):
                domain = "graph"
            elif (
                from_form in {"molsysmt.MolSys", "molsysmt.Structures"}
                and to_form == "XYZ"
            ):
                domain = "xyz"
            elif from_form in (
                "molsysmt.ViewerJSON",
                "molsysviewer.View",
            ) or to_form in ("molsysmt.ViewerJSON", "molsysviewer.View"):
                domain = "graphics"
            elif (
                from_form in {"molsysmt.MolSys", "openmm.Topology"}
                and to_form in CONSTRUCTION_TARGETS
            ):
                domain = "openmm"
        if domain is not None:
            facts = dict(
                source=report.from_form,
                target=report.to_form,
                outcome=report.outcome,
                fields=sorted({issue.attribute for issue in report.issues}),
                scopes=list(report.audited_scopes),
            )
            record_execution(f"{domain}_preflight", **facts)
        if report.outcome == "rejected" and any(
            issue.kind == "unsupported_input" for issue in report.issues
        ):
            error = NotCompatibleConversionError(
                report.from_form,
                report.to_form,
                {
                    issue.attribute
                    for issue in report.issues
                    if issue.kind == "unsupported_input"
                },
                caller="molsysmt.convert",
                message=" ".join(
                    issue.reason
                    for issue in report.issues
                    if issue.kind == "unsupported_input"
                ),
            )
            if domain is not None:
                error.extra[f"{domain}_loss"] = dict(
                    reason="unsupported_input", **facts
                )
            raise error
        if strict and report.is_lossy:
            error = NotCompatibleConversionError(
                report.from_form,
                report.to_form,
                {issue.attribute for issue in report.issues},
                caller="molsysmt.convert",
                message=(
                    "Strict conversion rejected supplied semantics that the target "
                    f"cannot preserve: {[issue.attribute for issue in report.issues]}"
                ),
            )
            if domain is not None:
                error.extra[f"{domain}_loss"] = dict(reason="strict_loss", **facts)
            raise error

    if from_naming_scheme is not None:
        from molsysmt._private.naming_conversion import (
            convert_with_source_scheme,
            source_reader_accepts_scheme,
        )

        if source_reader_accepts_scheme(from_form, to_form) and (
            not isinstance(selection, str) or is_all(selection)
        ):
            # Preserve the reader's coordinate/selection route while supplying
            # naming context before any source chemistry is reconstructed.
            # Semantic selections below instead need that context on native
            # inventory before they can choose the source atom population.
            kwargs = {**kwargs, "from_naming_scheme": from_naming_scheme}
        else:
            record_conversion(
                from_form,
                to_form,
                convert_with_source_scheme,
                {"structure_indices": structure_indices},
            )
            output = convert_with_source_scheme(
                molecular_system,
                from_form,
                to_form,
                selection,
                structure_indices,
                syntax,
                from_naming_scheme,
                kwargs,
            )
            if isinstance(output, (list, tuple)) and len(output) == 1:
                output = output[0]
            return (output, report) if return_report else output

    if cif_source_form is not None and kwargs.keys() <= {"atom_indices"}:
        from molsysmt.form.file_cif._structures import project_block_structures

        from .select import select

        if is_all(selection) or indexed_selection:
            atoms = kwargs.get("atom_indices", selection)
        else:
            atoms = select(
                molecular_system,
                selection=selection,
                structure_indices=structure_indices,
                element="atom",
                syntax=syntax,
                skip_digestion=True,
            )
        record_conversion(
            from_form,
            to_form,
            project_block_structures,
            {"atom_indices": atoms, "structure_indices": structure_indices},
        )
        output = project_block_structures(molecular_system, atoms, structure_indices)
        return (output, report) if return_report else output

    if to_form == "file:h5msm" or str(to_form).endswith(".h5msm"):
        options = dict(kwargs)
        output_filename = options.pop("output_filename", None)
        if to_form != "file:h5msm":
            output_filename = to_form
        record_conversion(
            from_form,
            "file:h5msm",
            _convert_to_h5msm,
            {"structure_indices": structure_indices},
        )
        output = _convert_to_h5msm(
            molecular_system,
            from_form,
            output_filename,
            selection,
            structure_indices,
            syntax,
            options,
        )
        return (output, report) if return_report else output

    # If one to one
    if not isinstance(from_form, (list, tuple)):
        conversion_options = kwargs
        if (
            fresh_file_result
            and from_form == "molsysmt.MolSys"
            and to_form == "molsysmt.MolSys"
        ):
            # The reader already owns this new resident graph. Preserve explicit
            # copy choices while avoiding a second full snapshot by default.
            conversion_options = {"copy_if_all": False, **kwargs}
        output = _convert_one_to_one(
            molecular_system,
            from_form,
            to_form=to_form,
            selection=selection,
            structure_indices=structure_indices,
            syntax=syntax,
            skip_digestion=True,
            _model_controls=model_controls,
            **conversion_options,
        )

    # If multiple to one

    else:
        # conversions in private shortcuts
        if tuple(sorted(from_form)) in _multiple_conversion_shortcuts:
            output = _convert_multiple_to_one_with_shortcuts(
                molecular_system,
                from_form,
                to_form=to_form,
                selection=selection,
                structure_indices=structure_indices,
                syntax=syntax,
                skip_digestion=True,
                **kwargs,
            )

        # general conversion
        if output is None:
            output = _convert_multiple_to_one(
                molecular_system,
                from_form,
                to_form=to_form,
                selection=selection,
                structure_indices=structure_indices,
                syntax=syntax,
                skip_digestion=True,
                **kwargs,
            )

    # Returning the output

    if output is None:
        from_form = get_form(molecular_system)
        if len(from_form) == 1:
            from_form = from_form[0]
        raise NotImplementedConversionError(from_form, to_form)

    if isinstance(output, (list, tuple)):
        if len(output) == 1:
            output = output[0]

    return (output, report) if return_report else output
