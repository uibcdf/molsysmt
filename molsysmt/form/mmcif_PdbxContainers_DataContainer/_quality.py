"""Identify unprojected ModelCIF evidence without assigning a meaning to B."""


def local_plddt(item):
    """Count local rows linked by metric ID within this source block."""
    if not (item.exists("ma_qa_metric") and item.exists("ma_qa_metric_local")):
        return None
    definitions = item.getObj("ma_qa_metric")
    scores = item.getObj("ma_qa_metric_local")
    names = definitions.getAttributeList()
    fields = scores.getAttributeList()
    if not {"type", "mode", "id"}.issubset(names) or "metric_id" not in fields:
        return None
    kind, mode, identifier = map(names.index, ("type", "mode", "id"))
    keys = {
        str(row[identifier]).strip()
        for row in definitions.data
        if str(row[kind]).strip().lower() == "plddt"
        and str(row[mode]).strip().lower() == "local"
        and row[identifier] is not None
    } - {"", ".", "?"}
    if not keys:
        return None
    key = fields.index("metric_id")
    count = sum(str(row[key]).strip() in keys for row in scores.data)
    if not count:
        return None
    sites = item.getObj("atom_site")
    has_b = sites is not None and sites.hasAttribute("B_iso_or_equiv")
    return {
        "metric": "pLDDT",
        "scope": "source_block",
        "local_row_count": count,
        "projection": "omitted",
        "b_iso_or_equiv": "semantics_unverified" if has_b else "absent",
    }


def projection_facts(item):
    """Warn only when the deposited block also supplies a B column."""
    evidence = local_plddt(item)
    if evidence and evidence["b_iso_or_equiv"] == "semantics_unverified":
        from smonitor.integrations import context_extra, emit_from_catalog

        from molsysmt._private.smonitor import CATALOG

        emit_from_catalog(
            CATALOG["warnings"]["ModelCIFConfidenceWarning"],
            extra=context_extra(caller="molsysmt.convert", operation="parse"),
        )
    return evidence


def audit_source(item, source):
    """Inspect the same block as the adapter, only on explicit report requests."""
    if source in ("file:cif", "file:cif.gz"):
        from molsysmt.native.cif_file_handler import CifFileHandler

        containers = CifFileHandler(item).read_containers()
    elif source in ("file:bcif", "file:bcif.gz"):
        from molsysmt.native.bcif_file_handler import BinaryCifFileHandler

        containers = BinaryCifFileHandler(item).read_containers()
    else:
        return local_plddt(item)
    return local_plddt(containers[0]) if containers else None
