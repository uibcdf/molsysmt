"""Select the deposited fields used by the shared molecular projection."""

from molsysmt._private.smonitor import FormatError
from molsysmt._private.variables import is_all
from molsysmt.basic._index_validation import validate_element_indices

from ._structures import _ITEMS

_FIELDS = {
    "entity": ("id", "type", "pdbx_description"),
    "entity_poly": ("entity_id", "type"),
    "entity_poly_seq": ("entity_id", "num", "mon_id"),
    "chem_comp": ("id", "type"),
    "pdbx_entity_nonpoly": ("entity_id", "comp_id"),
    "pdbx_nonpoly_scheme": ("entity_id", "mon_id"),
    "chem_comp_bond": (
        "comp_id",
        "atom_id_1",
        "atom_id_2",
        "value_order",
        "pdbx_aromatic_flag",
    ),
    "struct_conn": (
        "conn_type_id",
        "pdbx_value_order",
        *(
            pattern.format(i)
            for i in (1, 2)
            for pattern in (
                "ptnr{}_label_asym_id",
                "ptnr{}_auth_seq_id",
                "pdbx_ptnr{}_PDB_ins_code",
                "ptnr{}_label_atom_id",
                "ptnr{}_label_comp_id",
                "pdbx_ptnr{}_label_alt_id",
            )
        ),
    ),
}
_INVENTORY_ITEMS = _ITEMS | {
    f"_{category}.{field}".lower(): (category, field)
    for category, fields in _FIELDS.items()
    for field in fields
}


def read_inventory_blocks(handler):
    """Decode columns with the bundled codecs and keep the provider independent."""
    document = handler.read_document(tags=list(_INVENTORY_ITEMS))
    return [
        handler._projection_block(block, fields=_INVENTORY_ITEMS) for block in document
    ]


def project_inventory(item, target, positions, atoms, get_missing_bonds):
    """Keep the reference chemistry and validate subsets on the retained site axis."""
    from molsysmt.form.mmcif_PdbxContainers_DataContainer._model_axis import (
        require_shared_inventory,
    )
    from molsysmt.form.mmcif_PdbxContainers_DataContainer.to_molsysmt_MolSys import (
        _project_molsys,
    )

    required = {
        "atom_site": (
            "label_asym_id",
            "auth_asym_id",
            "label_entity_id",
            "type_symbol",
        ),
        "entity": ("id", "type", "pdbx_description"),
        "chem_comp": ("id", "type"),
    }
    if item.exists("entity_poly"):
        required["entity_poly"] = ("entity_id", "type")
        required["entity_poly_seq"] = ("entity_id", "num", "mon_id")
    for name, fields in required.items():
        if not item.exists(name):
            raise FormatError(
                f"CIF block {item.getName()!r} lacks the {name} category required for molecular inventory.",
                caller="molsysmt.convert",
            )
        for field in fields:
            if not item.getObj(name).hasAttribute(field):
                raise FormatError(
                    f"CIF block {item.getName()!r} lacks _{name}.{field} required for molecular inventory.",
                    caller="molsysmt.convert",
                )
    result = _project_molsys(
        item, "all", positions, get_missing_bonds, inspection=False
    )
    # Match the per-item normalization applied by basic.convert to adapters.
    if isinstance(result, list) and len(result) == 1:
        result = result[0]
    if target == "molsysmt.Topology":
        result = require_shared_inventory(result)
    if atoms is not None and not is_all(atoms):

        def subset(model):
            selected = validate_element_indices(
                model, atoms, "atom", "atom_indices", "molsysmt.convert"
            )
            return model.extract(atom_indices=selected, skip_digestion=True)

        result = (
            [subset(model) for model in result]
            if isinstance(result, list)
            else subset(result)
        )
    return result.topology if target == "molsysmt.Topology" else result
