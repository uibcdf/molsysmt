"""Experimental CIF text route for building Structures directly."""

from operator import index

import numpy as np

from molsysmt import pyunitwizard as puw
from molsysmt._private.smonitor import FormatError
from molsysmt._private.variables import is_all
from molsysmt._recorda import (
    _recorded_indices,
    captures_outputs,
    record_conversion_result,
)
from molsysmt.form.mmcif_PdbxContainers_DataContainer._model_axis import model_axis
from molsysmt.form.mmcif_PdbxContainers_DataContainer._quality import projection_facts
from molsysmt.form.mmcif_PdbxContainers_DataContainer._structure_metadata import (
    read_bioassembly,
    read_cell,
)
from molsysmt.form.mmcif_PdbxContainers_DataContainer._structure_observations import (
    alternate_payload,
    alternate_site_facts,
    atom_site_name,
    author_group_id,
    b_factor_facts,
    choose_primary_sites,
    read_observations,
    retained_site_indices,
)
from molsysmt.native import Structures
from molsysmt.native.cif_file_handler import (
    CifFileHandler,
    first_cif_container,
    select_cif_container,
)

_CALLER = "molsysmt.form.file_cif._structures.read_structures"

_STRUCTURE_FIELDS = {
    "ma_qa_metric": ("id", "type", "mode"),
    "ma_qa_metric_local": ("metric_id",),
    "atom_site": (
        "id",
        "Cartn_x",
        "Cartn_y",
        "Cartn_z",
        "label_alt_id",
        "occupancy",
        "B_iso_or_equiv",
        "pdbx_PDB_model_num",
        "label_atom_id",
        "auth_atom_id",
        "auth_seq_id",
        "pdbx_PDB_ins_code",
        "label_asym_id",
        "auth_asym_id",
        "label_seq_id",
        "label_entity_id",
        "label_comp_id",
        "auth_comp_id",
        "type_symbol",
        "pdbx_formal_charge",
    ),
    "cell": (
        "length_a",
        "length_b",
        "length_c",
        "angle_alpha",
        "angle_beta",
        "angle_gamma",
    ),
    "exptl": ("method",),
    "pdbx_struct_assembly_gen": ("assembly_id", "asym_id_list", "oper_expression"),
    "pdbx_struct_oper_list": (
        "id",
        *(f"matrix[{row}][{column}]" for row in (1, 2, 3) for column in (1, 2, 3)),
        "vector[1]",
        "vector[2]",
        "vector[3]",
    ),
}
_ITEMS = {
    f"_{category}.{name}".lower(): (category, name)
    for category, names in _STRUCTURE_FIELDS.items()
    for name in names
}
_SITE_IDENTITY_FIELDS = (
    "label_asym_id",
    "auth_asym_id",
    "label_atom_id",
    "label_comp_id",
    "label_seq_id",
    "auth_seq_id",
    "label_entity_id",
    "pdbx_PDB_ins_code",
    "pdbx_formal_charge",
)


def _value(lexeme):
    if lexeme[0] in {"'", '"'}:
        return lexeme[1:-1]
    if lexeme[0] == ";" and lexeme.endswith(("\n;", "\r;")):
        return lexeme[1:-3] if lexeme.endswith("\r\n;") else lexeme[1:-2]
    return lexeme


def _projected_container(block):
    """Materialize only the structural categories for the shared table readers."""
    from mmcif.api.DataCategory import DataCategory
    from mmcif.api.PdbxContainers import DataContainer

    name, items = block
    container = DataContainer(name)
    pairs = {}
    for is_loop, tags, values in items:
        names = [_ITEMS[tag.lower()] for tag in tags]
        category = names[0][0]
        if any(name != category for name, _ in names):
            raise FormatError(
                "A structural CIF loop spans multiple categories.", caller=_CALLER
            )
        attributes = [attribute for _, attribute in names]
        if is_loop:
            if container.exists(category) or category in pairs:
                raise FormatError(f"Split CIF category {category!r}.", caller=_CALLER)
            width = len(attributes)
            rows = [
                [_value(value) for value in values[start : start + width]]
                for start in range(0, len(values), width)
            ]
            container.append(
                DataCategory(
                    category,
                    attributeNameList=attributes,
                    rowList=rows,
                    copyInputData=False,
                )
            )
        else:
            if container.exists(category):
                raise FormatError(f"Split CIF category {category!r}.", caller=_CALLER)
            pairs.setdefault(category, {})[attributes[0]] = _value(values[0])
    for category, fields in pairs.items():
        container.append(
            DataCategory(
                category,
                attributeNameList=list(fields),
                rowList=[list(fields.values())],
                copyInputData=False,
            )
        )
    return container


def _primary_sites(rows, columns, observations, model_numbers, chain_ids):
    variants = np.flatnonzero(~np.isin(observations.alternate_ids, [".", "?", ""]))
    if not variants.size:
        return {}
    groups, inserted = zip(*(author_group_id(row, columns) for row in rows))
    groups = np.asarray(groups, dtype=object if any(inserted) else int)
    keys = (
        (
            model_numbers[row],
            atom_site_name(rows[row], columns, "atom_id", observations.atom_ids[row]),
            groups[row],
            chain_ids[row],
        )
        for row in variants
    )
    return choose_primary_sites(
        variants, keys, observations.occupancy, observations.alternate_ids
    )


def _check_model_axes(rows, columns, atom_ids, model_rows, labels, block_name):
    """Require the same unique deposited sites in the same order in selected models."""
    identity = [columns[name] for name in _SITE_IDENTITY_FIELDS if name in columns]
    element = columns.get("type_symbol")
    if element is None or "auth_seq_id" not in columns:
        raise FormatError(
            f"Block {block_name!r} is missing atom identity fields for a shared model axis. "
            "Read the models separately with cif_split_models=True.",
            caller=_CALLER,
        )

    def keys(indices):
        output = []
        for row_index in indices:
            row = rows[row_index]
            output.append(
                (
                    atom_site_name(row, columns, "atom_id", atom_ids[row_index]),
                    atom_site_name(row, columns, "comp_id", atom_ids[row_index]),
                    row[element].upper(),
                    *(row[column] for column in identity),
                )
            )
        return output

    reference = keys(model_rows[0])
    if len(set(reference)) != len(reference):
        raise FormatError(
            f"Block {block_name!r} has nonunique deposited sites in model {labels[0]!r}. "
            "Read the models separately with cif_split_models=True.",
            caller=_CALLER,
        )
    for label, indices in zip(labels[1:], model_rows[1:], strict=True):
        if keys(indices) != reference:
            raise FormatError(
                f"Block {block_name!r} has different deposited atom axes in models "
                f"{labels[0]!r} and {label!r}. Read the models separately with cif_split_models=True.",
                caller=_CALLER,
            )


def _group_model_rows(model_numbers, retained):
    numbers = model_numbers[retained]
    models, counts = np.unique(numbers, return_counts=True)
    if len(models) == 1:
        return models, [retained]
    ordered = retained[np.argsort(numbers, kind="stable")]
    return models, np.split(ordered, np.cumsum(counts[:-1]))


def _read_block(
    item, atom_indices, structure_indices, split_models, *, model_atom_indices=None
):
    from molsysmt.basic._index_validation import (
        validate_element_indices,
        validate_structure_indices,
    )
    from molsysmt.native._bioassembly import restrict

    site = item.getObj("atom_site")
    rows = site.data
    if not rows:
        raise FormatError(
            f"Block {item.getName()!r} contains no atom-site observations.",
            caller=_CALLER,
        )
    columns = {name: i for i, name in enumerate(site.getAttributeList())}
    model_numbers, model_labels = model_axis(item)
    observations = read_observations(rows, columns)
    chain_ids = np.asarray(
        [row[columns["label_asym_id"]] for row in rows], dtype=object
    )
    chain_index = {name: i for i, name in enumerate(dict.fromkeys(chain_ids))}
    primary = _primary_sites(rows, columns, observations, model_numbers, chain_ids)
    retained = (
        retained_site_indices(len(rows), primary)[0]
        if primary
        else np.arange(len(rows))
    )

    models, model_rows = _group_model_rows(model_numbers, retained)

    axis = np.arange(len(models))
    structure_indices = validate_structure_indices(
        None,
        structure_indices,
        _CALLER,
        count_getter=lambda _: len(models),
    )
    positions = (
        axis
        if structure_indices is None or is_all(structure_indices)
        else np.asarray(structure_indices, dtype=int)
    )
    box = read_cell(item)
    bioassembly = read_bioassembly(item, chain_index.keys())
    has_occupancy = not np.isnan(observations.occupancy[retained]).all()
    has_b_factor = "B_iso_or_equiv" in columns

    def build(selected, selection):
        row_indices = [model_rows[position] for position in selected]
        labels = [model_labels[int(models[position])] for position in selected]
        if len(set(selected)) > 1:
            _check_model_axes(
                rows,
                columns,
                observations.atom_ids,
                row_indices,
                labels,
                item.getName(),
            )
        atoms = "all"
        if selection is not None and not is_all(selection):
            atoms = np.asarray(
                validate_element_indices(
                    None,
                    selection,
                    "atom",
                    "selection",
                    _CALLER,
                    count_getter=lambda _: len(row_indices[0]),
                ),
                dtype=int,
            )
        model_atoms = np.stack(row_indices)

        alternate = None
        if primary:
            alternate = []
            for source_rows in row_indices:
                sites = {row: primary[row] for row in source_rows if row in primary}
                if sites:
                    alternate.extend(
                        alternate_payload(sites, source_rows, observations)
                    )
                else:
                    alternate.append({})

        result = Structures()
        result.append(
            structure_id=None
            if labels[0] is None
            else np.asarray(labels, dtype=object),
            coordinates=puw.standardize(
                puw.quantity(observations.coordinates[0, model_atoms, :], "angstroms")
            ),
            box=None if box is None else box[np.zeros(len(selected), dtype=int)],
            occupancy=observations.occupancy[model_atoms] if has_occupancy else None,
            alternate_location=alternate,
            b_factor=puw.quantity(
                observations.b_factor[0, model_atoms], "angstroms**2", standardized=True
            )
            if has_b_factor
            else None,
            skip_digestion=True,
        )
        if bioassembly and (len(models) > 1 or not is_all(atoms)):
            first_rows = row_indices[0] if is_all(atoms) else row_indices[0][atoms]
            kept_chains = dict.fromkeys(chain_ids[first_rows])
            result.bioassembly = restrict(
                bioassembly,
                {chain_index[name]: i for i, name in enumerate(kept_chains)},
            )
        else:
            result.bioassembly = bioassembly
        return result.extract(
            atom_indices=atoms, copy_if_all=False, skip_digestion=True
        )

    if split_models:
        result = [
            build(
                [position],
                atom_indices
                if model_atom_indices is None
                else model_atom_indices[position],
            )
            for position in positions
        ]
    elif positions.size:
        result = build(positions, atom_indices)
    else:
        result = build([0], atom_indices).extract(
            structure_indices=positions, skip_digestion=True
        )

    quality = projection_facts(item)
    facts = {}
    if captures_outputs():
        if quality:
            facts["modelcif_quality"] = quality
        if len(models) > 1 or split_models:
            facts["models"] = {
                "source_count": int(len(models)),
                "indices": _recorded_indices(positions),
                "axis": "independent" if split_models else "deposited_atom_sites",
            }
        if primary:
            facts["alternate_sites"] = alternate_site_facts(primary)
        if has_b_factor:
            facts["cif_b_factor"] = b_factor_facts(observations.b_factor[:, retained])
    return result, facts


def read_block_as_container(filename, cif_block_index):
    """Bind topology-dependent selections and audits to one provider data block."""
    blocks = CifFileHandler(filename).read_containers()
    item = select_cif_container(blocks, cif_block_index, caller="molsysmt.convert")
    if not item.exists("atom_site"):
        raise FormatError(
            f"Block {item.getName()!r} contains no atom-site observations.",
            caller="molsysmt.convert",
        )
    record_conversion_result(
        "cif_reader", engine="py-mmcif", data_block_index=cif_block_index
    )
    return item


def project_block_structures(item, atom_indices, structure_indices):
    """Apply the direct structure projection to a bound provider data block."""
    result, facts = _read_block(
        item, atom_indices, structure_indices, split_models=False
    )
    for category, report in facts.items():
        record_conversion_result(category, **report)
    return result


def read_structures(
    filename,
    atom_indices="all",
    structure_indices="all",
    *,
    block_index=None,
    split_models=False,
):
    """Read one CIF data block or return all coordinate blocks in source order.

    Select a data block by its zero-based index. The default takes the first
    block and retains the established multiple-block warning. With "all",
    the dictionary keys are the original names of blocks containing atom sites.
    Selections apply independently inside each block. Model indices follow the
    numeric model order. A combined result requires the same unique deposited
    sites in the same order. With split_models=True each selected model is
    returned as an independent Structures in selection order.
    """
    handler = CifFileHandler(filename)
    blocks = handler.read_document(tags=list(_ITEMS))
    if block_index == "all":
        output = {}
        summaries = []
        skipped_indices = []
        for position, block in enumerate(blocks):
            item = _projected_container(block)
            if not item.exists("atom_site"):
                skipped_indices.append(position)
                continue
            result, facts = _read_block(
                item, atom_indices, structure_indices, split_models
            )
            output[block[0]] = result
            if captures_outputs() and len(summaries) < 16:
                summaries.append({"data_block_index": position, **facts})
        if not output:
            raise FormatError("CIF contains no blocks with atom sites.", caller=_CALLER)
        if captures_outputs():
            record_conversion_result(
                "cif_reader",
                engine="rust",
                data_block_count=len(blocks),
                skipped_block_indices=_recorded_indices(skipped_indices),
                blocks=summaries,
                omitted_summary_count=len(output) - len(summaries),
            )
        return output

    if block_index is None:
        position = 0
        block = first_cif_container(
            blocks,
            file_format="CIF_GZ" if handler.compressed else "CIF",
            caller=_CALLER,
        )
    else:
        position = index(block_index)
        block = select_cif_container(blocks, position, caller=_CALLER)
    item = _projected_container(block)
    if not item.exists("atom_site"):
        raise FormatError(
            f"Block {block[0]!r} contains no atom-site observations.", caller=_CALLER
        )
    result, facts = _read_block(item, atom_indices, structure_indices, split_models)
    reader = {"engine": "rust", "data_block_index": position}
    if "models" in facts:
        reader["models"] = facts.pop("models")
    record_conversion_result("cif_reader", **reader)
    for category, report in facts.items():
        record_conversion_result(category, **report)
    return result
