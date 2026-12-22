"""Experimental CIF text route for building Structures directly."""

from pathlib import Path

import numpy as np

from molsysmt import pyunitwizard as puw
from molsysmt._private.smonitor import FormatError
from molsysmt._private.variables import is_all
from molsysmt._recorda import record_conversion_result
from molsysmt.form.mmcif_PdbxContainers_DataContainer._model_axis import model_axis
from molsysmt.form.mmcif_PdbxContainers_DataContainer._structure_metadata import (
    read_bioassembly,
    read_cell,
)
from molsysmt.form.mmcif_PdbxContainers_DataContainer._structure_observations import (
    alternate_payload,
    atom_site_name,
    author_group_id,
    choose_primary_sites,
    read_observations,
    record_alternate_sites,
    record_b_factors,
    retained_site_indices,
)
from molsysmt.native import Structures
from molsysmt.native.cif_file_handler import CifFileHandler

_CALLER = "molsysmt.form.file_cif._structures.read_structures"

_STRUCTURE_FIELDS = {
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


def _read_with_provider(filename, atom_indices, structure_indices, reason):
    if Path(filename).suffix == ".gz":
        from molsysmt.form.file_cif_gz.to_molsysmt_Structures import (
            to_molsysmt_Structures,
        )
    else:
        from .to_molsysmt_Structures import to_molsysmt_Structures

    record_conversion_result("cif_reader", engine="py-mmcif", reason=reason)
    return to_molsysmt_Structures(
        filename,
        atom_indices=atom_indices,
        structure_indices=structure_indices,
        skip_digestion=True,
    )


def read_structures(filename, atom_indices="all", structure_indices="all"):
    """Build a single deposited model from selected CIF columns.

    Multiple deposited models use the established converter, which compares
    their topologies and chemical components before sharing a structure axis.
    """
    blocks = CifFileHandler(filename).read_document(tags=list(_ITEMS))
    if len(blocks) > 1:
        return _read_with_provider(
            filename, atom_indices, structure_indices, "multiple_blocks"
        )

    item = _projected_container(blocks[0])
    if not item.exists("atom_site"):
        raise FormatError("CIF contains no atom-site observations.", caller=_CALLER)
    _, model_labels = model_axis(item)
    if len(model_labels) > 1:
        return _read_with_provider(
            filename, atom_indices, structure_indices, "multiple_models"
        )

    site = item.getObj("atom_site")
    rows = site.data
    columns = {name: i for i, name in enumerate(site.getAttributeList())}
    observations = read_observations(rows, columns)
    atom_ids, coordinates, occupancy, alternate_ids, b_factor = observations

    chain_ids = np.asarray(
        [row[columns["label_asym_id"]] for row in rows], dtype=object
    )
    source_chain_indices = {name: i for i, name in enumerate(dict.fromkeys(chain_ids))}
    alternate = None
    variant_indices = np.flatnonzero(~np.isin(alternate_ids, [".", "?", ""]))
    if variant_indices.size:
        groups, inserted = zip(*(author_group_id(row, columns) for row in rows))
        groups = np.asarray(groups, dtype=object if any(inserted) else int)
        keys = (
            (
                atom_site_name(rows[index], columns, "atom_id", atom_ids[index]),
                groups[index],
                chain_ids[index],
            )
            for index in variant_indices
        )
        primary_sites = choose_primary_sites(
            variant_indices, keys, occupancy, alternate_ids
        )
        retained, _ = retained_site_indices(len(rows), primary_sites)
        alternate = alternate_payload(primary_sites, retained, observations)
        coordinates = coordinates[:, retained, :]
        occupancy = occupancy[retained]
        b_factor = b_factor[:, retained]
        chain_ids = chain_ids[retained]
        record_alternate_sites(primary_sites)

    model_label = next(iter(model_labels.values()), None)
    has_b_factor = "B_iso_or_equiv" in columns
    if has_b_factor:
        record_b_factors(b_factor)
    structures = Structures()
    structures.append(
        structure_id=None
        if model_label is None
        else np.asarray([model_label], dtype=object),
        coordinates=puw.standardize(puw.quantity(coordinates, "angstroms")),
        box=read_cell(item),
        occupancy=None if np.isnan(occupancy).all() else occupancy[np.newaxis, :],
        alternate_location=alternate,
        b_factor=(
            puw.quantity(b_factor, "angstroms**2", standardized=True)
            if has_b_factor
            else None
        ),
        skip_digestion=True,
    )
    structures.bioassembly = read_bioassembly(item, source_chain_indices.keys())
    if not is_all(atom_indices):
        atom_indices = np.sort(np.asarray(atom_indices, dtype=int))
        if structures.bioassembly is not None:
            from molsysmt.native._bioassembly import restrict

            kept_chains = dict.fromkeys(chain_ids[atom_indices])
            structures.bioassembly = restrict(
                structures.bioassembly,
                {source_chain_indices[name]: i for i, name in enumerate(kept_chains)},
            )
    record_conversion_result("cif_reader", engine="rust", data_block_index=0)
    return structures.extract(
        atom_indices=atom_indices,
        structure_indices=structure_indices,
        copy_if_all=False,
        skip_digestion=True,
    )
