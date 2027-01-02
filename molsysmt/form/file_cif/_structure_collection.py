"""Converting independent CIF blocks and models with block-local selection."""

from dataclasses import replace

import numpy as np

from molsysmt._private.smonitor import FormatError, NotCompatibleConversionError
from molsysmt._private.variables import is_all
from molsysmt._recorda import (
    _recorded_indices,
    captures_outputs,
    projected_conversion_facts,
    record_conversion,
    record_conversion_result,
)
from molsysmt.basic._index_validation import validate_structure_indices
from molsysmt.form.mmcif_PdbxContainers_DataContainer._model_axis import model_axis
from molsysmt.native.cif_file_handler import (
    _ProjectionBlock,
    first_cif_container,
    select_cif_container,
)

from ._structures import _group_model_rows, _handler, _read_block

_CALLER = "molsysmt.convert"
_CONTAINER_FORM = "mmcif.PdbxContainers.DataContainer"
_TARGET_FORM = "molsysmt.Structures"
_SUMMARY_LIMIT = 16


def _model_container(item, source_rows):
    """Supply the full topology context for one model without modifying the input."""
    native = isinstance(item, _ProjectionBlock)
    if native:
        tables = []
    else:
        from mmcif.api.DataCategory import DataCategory
        from mmcif.api.PdbxContainers import DataContainer

        model = DataContainer(item.getName())
    site = item.getObj("atom_site")
    rows = (
        site.data.take(source_rows)
        if native and hasattr(site.data, "columns")
        else [site.data[position] for position in source_rows]
    )
    attributes = site.getAttributeList()
    chain_column = attributes.index("label_asym_id")
    chains = {row[chain_column] for row in rows}

    for name in item.getObjNameList():
        category = item.getObj(name)
        columns = category.getAttributeList()
        data = rows if name == "atom_site" else category.data
        if name == "pdbx_struct_assembly_gen":
            chain_list = columns.index("asym_id_list")
            generators = [
                row
                for row in category.data
                if chains.issuperset(
                    name.strip() for name in row[chain_list].split(",")
                )
            ]
            if not generators:
                continue
            data = generators
        if native:
            tables.append((name, True, columns, data))
        else:
            if data is not category.data:
                category = DataCategory(
                    name, attributeNameList=columns, rowList=data, copyInputData=False
                )
            model.append(category)
    return _ProjectionBlock(item.getName(), tables) if native else model


def _select_atoms(
    item, selection, structure_indices, syntax, options, indexed_selection
):
    from molsysmt.basic.select import select

    if is_all(selection) or indexed_selection:
        return options.get("atom_indices", selection)
    return select(
        item,
        selection=selection,
        structure_indices=structure_indices,
        syntax=syntax,
        element="atom",
        skip_digestion=True,
    )


def _report(item, source_form, atoms, structure_indices, strict, return_report):
    if not (strict or return_report):
        return None

    from molsysmt._private.conversion_report import build_conversion_report

    report = build_conversion_report(
        item,
        _CONTAINER_FORM,
        _TARGET_FORM,
        selection=atoms,
        structure_indices=structure_indices,
    )
    report = replace(report, from_form=source_form)
    if strict and report.is_lossy:
        attributes = {issue.attribute for issue in report.issues}
        raise NotCompatibleConversionError(
            source_form,
            _TARGET_FORM,
            attributes,
            caller=_CALLER,
            message=f"Strict conversion rejected supplied semantics: {sorted(attributes)}.",
        )
    return report


def _bound_collection(
    item,
    source_form,
    selection,
    structure_indices,
    syntax,
    strict,
    return_report,
    naming_scheme,
    indexed_selection,
    options,
    split_models,
    target,
):
    """Run atom selection and audits on the inventory each result will represent."""
    from molsysmt.basic.convert import convert

    model_numbers, labels = model_axis(item)
    model_count = len(labels)
    selected = validate_structure_indices(
        None, structure_indices, _CALLER, count_getter=lambda _: model_count
    )
    delegate = (
        target != _TARGET_FORM
        or naming_scheme is not None
        or bool(options.keys() - {"atom_indices"})
    )

    def convert_item(source, positions):
        if isinstance(source, _ProjectionBlock):
            from ._inventory import project_inventory

            atoms = options.get("atom_indices", selection)
            with projected_conversion_facts() as facts:
                result = project_inventory(
                    source,
                    target,
                    positions,
                    atoms,
                    options.get("get_missing_bonds", True),
                )
            if captures_outputs():
                facts["atom_indices"] = _recorded_indices(atoms)
            return result, None, facts
        value = convert(
            source,
            to_form=target,
            selection=selection,
            structure_indices=positions,
            syntax=syntax,
            strict=strict,
            return_report=return_report,
            from_naming_scheme=naming_scheme,
            **options,
        )
        if return_report:
            result, report = value
            return result, replace(report, from_form=source_form), {}
        return value, None, {}

    if not split_models:
        if delegate:
            output, report, facts = convert_item(item, selected)
            if captures_outputs():
                facts["models"] = {
                    "source_count": model_count,
                    "indices": _recorded_indices(
                        range(model_count)
                        if selected is None or is_all(selected)
                        else selected
                    ),
                    "axis": "deposited_atom_sites",
                }
            return output, report, facts
        atoms = _select_atoms(
            item, selection, selected, syntax, options, indexed_selection
        )
        report = _report(item, source_form, atoms, selected, strict, return_report)
        output, facts = _read_block(item, atoms, selected, split_models=False)
        if captures_outputs():
            facts["atom_indices"] = _recorded_indices(atoms)
        return output, report, facts

    positions = (
        list(range(model_count)) if selected is None or is_all(selected) else selected
    )
    _, model_rows = _group_model_rows(model_numbers, np.arange(model_numbers.size))
    if delegate:
        outputs, reports = [], []
        summaries = []
        for position in positions:
            model = _model_container(item, model_rows[position])
            output, report, facts = convert_item(model, "all")
            outputs.append(output)
            reports.append(report)
            if captures_outputs() and facts and len(summaries) < _SUMMARY_LIMIT:
                summaries.append({"structure_index": int(position), **facts})
        return (
            outputs,
            reports,
            {
                "models": {
                    "source_count": model_count,
                    "indices": _recorded_indices(positions),
                    "axis": "independent",
                },
                **(
                    {
                        "projections": summaries,
                        "omitted_projection_count": len(outputs) - len(summaries),
                    }
                    if summaries
                    else {}
                ),
            },
        )

    atoms_by_model = {}
    report_by_model = {}
    for position in dict.fromkeys(positions):
        model = _model_container(item, model_rows[position])
        atoms = _select_atoms(
            model, selection, "all", syntax, options, indexed_selection
        )
        atoms_by_model[position] = atoms
        report_by_model[position] = _report(
            model, source_form, atoms, "all", strict, return_report
        )
    output, facts = _read_block(
        item, "all", positions, split_models=True, model_atom_indices=atoms_by_model
    )
    if captures_outputs():
        facts["model_atom_indices"] = [
            {
                "structure_index": position,
                "atom_indices": _recorded_indices(atoms_by_model[position]),
            }
            for position in list(atoms_by_model)[:_SUMMARY_LIMIT]
        ]
        facts["omitted_atom_selection_count"] = max(
            0, len(atoms_by_model) - _SUMMARY_LIMIT
        )
    return output, [report_by_model[position] for position in positions], facts


def convert_cif_collection(
    filename,
    source_form,
    block_index,
    split_models,
    selection,
    structure_indices,
    syntax,
    strict,
    return_report,
    naming_scheme,
    indexed_selection,
    options,
    *,
    target=_TARGET_FORM,
):
    """Parse each provider block once and keep result and report shapes aligned."""
    handler = _handler(filename)
    record_conversion(
        source_form,
        target,
        convert_cif_collection,
        {"structure_indices": structure_indices},
    )
    if (
        target != _TARGET_FORM
        and (is_all(selection) or indexed_selection)
        and not strict
        and not return_report
        and naming_scheme is None
        and options.keys() <= {"atom_indices", "get_missing_bonds"}
    ):
        from molsysmt._private.argdigest.argument.get_missing_bonds import (
            digest_get_missing_bonds,
        )

        from ._inventory import read_inventory_blocks

        digest_get_missing_bonds(options.get("get_missing_bonds", True), caller=_CALLER)
        blocks = read_inventory_blocks(handler)
        engine = "rust"
    else:
        blocks = handler.read_containers()
        engine = "py-mmcif"

    def convert_block(item):
        return _bound_collection(
            item,
            source_form,
            selection,
            structure_indices,
            syntax,
            strict,
            return_report,
            naming_scheme,
            indexed_selection,
            options,
            split_models,
            target,
        )

    if block_index == "all":
        outputs, reports = {}, {}
        summaries, skipped = [], []
        seen = set()
        for position, item in enumerate(blocks):
            name = item.getName()
            identity = name.lower()
            if identity in seen:
                raise FormatError(f"Duplicate CIF data block {name!r}.", caller=_CALLER)
            seen.add(identity)
            if not item.exists("atom_site"):
                skipped.append(position)
                continue
            output, report, facts = convert_block(item)
            outputs[name], reports[name] = output, report
            if captures_outputs() and len(summaries) < _SUMMARY_LIMIT:
                summaries.append({"data_block_index": position, **facts})
        if not outputs:
            raise FormatError("CIF contains no blocks with atom sites.", caller=_CALLER)
        if captures_outputs():
            record_conversion_result(
                "cif_reader",
                engine=engine,
                data_block_count=len(blocks),
                skipped_block_indices=_recorded_indices(skipped),
                blocks=summaries,
                omitted_summary_count=len(outputs) - len(summaries),
            )
        return (outputs, reports) if return_report else outputs

    if block_index is None:
        position = 0
        item = first_cif_container(
            blocks,
            file_format=handler.file_format,
            caller=_CALLER,
        )
    else:
        position = block_index
        item = select_cif_container(blocks, position, caller=_CALLER)
    if not item.exists("atom_site"):
        raise FormatError(
            f"Block {item.getName()!r} contains no atom-site observations.",
            caller=_CALLER,
        )
    output, report, facts = convert_block(item)
    record_conversion_result(
        "cif_reader", engine=engine, data_block_index=position, **facts
    )
    return (output, report) if return_report else output
