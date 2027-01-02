"""Keep deposited model label spelling separate from the numeric model axis."""

import numpy as np

from molsysmt._private.smonitor import FormatError

CALLER = "molsysmt.form.mmcif_PdbxContainers_DataContainer"


def model_axis(item):
    """Return per-atom integer model keys and original label spelling by key."""
    from ._structure_observations import column_values

    category = item.getObj("atom_site")
    columns = category.getAttributeList()
    size = len(category.data)
    if "pdbx_PDB_model_num" not in columns:
        return np.zeros(size, dtype=np.int64), ({0: None} if size else {})
    column = columns.index("pdbx_PDB_model_num")
    rows = category.data
    if hasattr(rows, "columns"):
        from molsysmt import _rust

        # The private block is read-only and local to this conversion.
        # An older editable extension can still use the reference reader.
        if hasattr(_rust, "_cif_model_axis"):
            if rows.model_axis is None:
                try:
                    rows.model_axis = _rust._cif_model_axis(rows.columns[column])
                except ValueError as error:
                    raise FormatError(reason=str(error), caller=CALLER) from error
            return rows.model_axis
    numbers = np.zeros(size, dtype=np.int64)
    limits = np.iinfo(np.int64)
    original_labels = {}
    missing = False
    for atom_index, value in enumerate(column_values(category.data, column)):
        if value is None or str(value).strip() in {"", ".", "?"}:
            missing = True
            continue
        label = str(value)
        try:
            number = int(label)
            if not limits.min <= number <= limits.max:
                raise ValueError("model number exceeds the supported integer range")
        except (ValueError, TypeError, OverflowError) as error:
            raise FormatError(
                reason=f"Invalid mmCIF model number label {label!r}.", caller=CALLER
            ) from error
        if number in original_labels and original_labels[number] != label:
            raise FormatError(
                reason="Conflicting source spellings for one numeric mmCIF model label.",
                caller=CALLER,
            )
        original_labels[number] = label
        numbers[atom_index] = number
    if missing and original_labels:
        raise FormatError(
            reason="Partially missing mmCIF model labels cannot establish a model axis.",
            caller=CALLER,
        )
    return numbers, original_labels or ({0: None} if size else {})


def unreduced_atom_count(item):
    """Return the row count only when each row is one retained atom."""
    sites = item.getObj("atom_site")
    if sites is None or not sites.hasAttribute("label_alt_id"):
        return None
    alternate = sites.getAttributeList().index("label_alt_id")
    if any(row[alternate] not in (".", "?", "") for row in sites.data):
        return None
    _, labels = model_axis(item)
    return len(sites.data) if len(labels) == 1 else None


def project_ensemble(item, **options):
    """Require one shared atom inventory before projecting a domain or file."""
    from .to_molsysmt_MolSys import to_molsysmt_MolSys

    native = to_molsysmt_MolSys(item, skip_digestion=True, **options)
    return require_shared_inventory(native)


def require_shared_inventory(native):
    """Check the same single-inventory rule during inspection and conversion."""
    from molsysmt._private.smonitor import StructuralInconsistencyError

    if isinstance(native, list):
        if len(native) == 1:
            return native[0]
        raise StructuralInconsistencyError(
            reason="CIF models have different atom inventories. Select one model or convert to separate MolSys objects.",
            caller=CALLER,
        )
    return native
