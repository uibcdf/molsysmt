"""Normalize mmCIF connectivity into canonical chemical-state bond rows."""

from __future__ import annotations

import pandas as pd

from molsysmt._private.smonitor import FormatError

_ORDER_CODES = {
    "SING": {"bond_order": 1},
    "DOUB": {"bond_order": 2},
    "TRIP": {"bond_order": 3},
    "QUAD": {"bond_order": 4},
    "AROM": {"is_aromatic": True},
    "DELO": {"is_conjugated": True},
}
_MERGED_FIELDS = (
    "bond_order",
    "fractional_bond_order",
    "bond_type",
    "is_aromatic",
    "is_conjugated",
    "evidence",
)


def covalent_pairs_from_struct_conn(container, model_indices):
    """Join admitted covalent declarations to source atoms within each model.

    Index only endpoints requested by struct_conn. Keep author sequence labels,
    insertion codes and label atom names in their original source namespaces;
    native numeric group IDs and author atom names are not lookup keys.
    """
    if not container.exists("struct_conn"):
        return []
    connections = container.getObj("struct_conn")
    fields = {name: i for i, name in enumerate(connections.getAttributeList())}
    records = [
        row for row in connections.data if row[fields["conn_type_id"]] == "covale"
    ]
    if not records:
        return []
    atoms = container.getObj("atom_site")
    atom_fields = {name: i for i, name in enumerate(atoms.getAttributeList())}

    def optional(row, columns, name):
        value = row[columns[name]] if name in columns else None
        return "" if value is None or str(value) in {"", ".", "?"} else str(value)

    def partner_key(row, partner):
        return (
            str(row[fields[f"ptnr{partner}_label_asym_id"]]),
            str(row[fields[f"ptnr{partner}_auth_seq_id"]]),
            optional(row, fields, f"pdbx_ptnr{partner}_PDB_ins_code"),
            str(row[fields[f"ptnr{partner}_label_atom_id"]]),
        )

    requested = {partner_key(row, p) for row in records for p in (1, 2)}
    candidates = {key: [] for key in requested}
    for index, (row, model) in enumerate(zip(atoms.data, model_indices, strict=True)):
        key = (
            str(row[atom_fields["label_asym_id"]]),
            str(row[atom_fields["auth_seq_id"]]),
            optional(row, atom_fields, "pdbx_PDB_ins_code"),
            str(row[atom_fields["label_atom_id"]]),
        )
        if key in candidates:
            candidates[key].append(
                (
                    index,
                    int(model),
                    optional(row, atom_fields, "label_alt_id"),
                    optional(row, atom_fields, "label_comp_id"),
                )
            )

    def resolve(row, partner):
        alternate = optional(row, fields, f"pdbx_ptnr{partner}_label_alt_id")
        component = optional(row, fields, f"ptnr{partner}_label_comp_id")
        by_model = {}
        for index, model, atom_alternate, atom_component in candidates[
            partner_key(row, partner)
        ]:
            if alternate and alternate != atom_alternate:
                continue
            if component and component != atom_component:
                continue
            by_model.setdefault(model, index)
        return by_model

    pairs = []
    for row in records:
        first, second = resolve(row, 1), resolve(row, 2)
        common_models = sorted(first.keys() & second.keys())
        if not common_models:
            raise FormatError(
                "A struct_conn covalent declaration has no matching source atom endpoints in a common model.",
                caller="molsysmt.form.mmcif_PdbxContainers_DataContainer.to_molsysmt_MolSys",
            )
        order = optional(row, fields, "pdbx_value_order").strip().upper()
        metadata = _ORDER_CODES.get(order, {})
        pairs.extend(
            ([first[model], second[model]], metadata) for model in common_models
        )
    return pairs


def metadata_from_chem_comp_bond(record, attributes):
    """
    Performing metadata from chem comp bond on form mmcif.PdbxContainers.DataContainer.


    Parameters
    ----------
    record : object
        Argument record.
    attributes : object
        Argument attributes.

    Returns
    -------
    object
        Resulting object in object form.


    .. versionadded:: 1.0.0
    """

    metadata = {"bond_type": "covalent", "evidence": "explicit"}
    if "value_order" in attributes:
        value = str(record[attributes["value_order"]]).strip().upper()
        metadata.update(_ORDER_CODES.get(value, {}))
    if "pdbx_aromatic_flag" in attributes:
        value = str(record[attributes["pdbx_aromatic_flag"]]).strip().upper()
        if value == "Y":
            metadata["is_aromatic"] = True
    return metadata


def has_unknown_chem_comp_bond_orders(container):
    """
    Performing has unknown chem comp bond orders on form mmcif.PdbxContainers.DataContainer.


    Parameters
    ----------
    container : object
        Argument container.

    Returns
    -------
    object
        Resulting object in object form.


    .. versionadded:: 1.0.0
    """

    if not container.exists("chem_comp_bond"):
        return False
    category = container.getObj("chem_comp_bond")
    attributes = {name: index for index, name in enumerate(category.getAttributeList())}
    if "value_order" not in attributes:
        return False
    order_index = attributes["value_order"]
    for record in category:
        value = str(record[order_index]).strip().upper()
        if value not in _ORDER_CODES and value not in {"", ".", "?"}:
            return True
    return False


def infer_tpo_bonds(molsys, bonds):
    """Apply exact heavy-atom candidates on the retained mmCIF atom axis."""
    topology = molsys.topology
    tpo_groups = topology.groups.index[topology.groups["group_name"] == "TPO"]
    if tpo_groups.empty:
        return False, None

    import numpy as np

    from molsysmt import pyunitwizard as puw
    from molsysmt._private.residue_templates import load_residue_template
    from molsysmt._private.smonitor import CIFTemplateConnectivityWarning, warn
    from molsysmt._recorda import captures_outputs
    from molsysmt.build import get_covalent_bond_candidates
    from molsysmt.element.bond import bond_length_tolerance

    atom_indices = np.flatnonzero(topology.atoms["group_index"].isin(tpo_groups))
    report = get_covalent_bond_candidates(
        molsys, selection=atom_indices, structure_indices=[0], skip_digestion=True
    )
    issues = [
        f"group {group['group_index']} (TPO {group['group_id']}): "
        f"{', '.join(group['reason_codes'])}"
        for group in report["groups"]
        if group["reason_codes"]
    ]

    pairs = report["bonded_atom_pairs"]
    template = load_residue_template("TPO")
    if len(pairs):
        reference = dict(
            zip(template["atoms"], np.asarray(template["coords_nm"]), strict=True)
        )
        atom_names = topology.atoms["atom_name"].to_numpy()
        coordinates = puw.get_value(molsys.structures.coordinates, to_unit="nm")[0]
        observed = np.linalg.norm(
            coordinates[pairs[:, 0]] - coordinates[pairs[:, 1]], axis=1
        )
        tolerance = puw.get_value(bond_length_tolerance, to_unit="nm")
        for (left, right), length in zip(pairs, observed, strict=True):
            name_left, name_right = atom_names[[left, right]]
            ideal = np.linalg.norm(reference[name_left] - reference[name_right])
            if not np.isfinite(length) or abs(length - ideal) > tolerance:
                issues.append(
                    f"atom indices {left}–{right} ({name_left}–{name_right}): "
                    f"{length:.3f} nm observed, {ideal:.3f} nm in the TPO template"
                )

    new_pairs = pairs[report["missing_mask"]]
    if len(new_pairs):
        bonds.extend(new_pairs, evidence="inferred")
        molsys.chemical_states._set_chemical_state_bonds(bonds.to_dataframe())
    if issues:
        details = ". ".join(issues[:8])
        if len(issues) > 8:
            details += f". {len(issues) - 8} additional discrepancies"
        warn(CIFTemplateConnectivityWarning(extra={"details": details}))

    summary = None
    if captures_outputs():
        from molsysmt._private.reconstruction import template_evidence

        atom_ids = topology.atoms["atom_id"].to_numpy()
        summary = {
            "method": report["method"],
            "component": "TPO",
            "reference": template_evidence("TPO", template),
            "group_count": len(tpo_groups),
            "group_statuses": [
                {
                    "group_index": group["group_index"],
                    "group_id": group["group_id"],
                    "status": group["status"],
                    "reason_codes": group["reason_codes"],
                }
                for group in report["groups"][:16]
            ],
            "added_bond_count": len(new_pairs),
            "added_atom_site_id_pairs": atom_ids[new_pairs[:32]].tolist(),
            "discrepancy_count": len(issues),
            "discrepancies": issues[:8],
        }
    incomplete = any(group["status"] != "assessed" for group in report["groups"])
    return bool(issues) or incomplete, summary


class BondAccumulator:
    """Keep endpoints and metadata aligned while merging duplicate sources."""

    def __init__(self):
        self._rows = {}
        self.has_inference = False
        self.has_conflict = False

    @staticmethod
    def _key(endpoints):
        atom1, atom2 = sorted((int(endpoints[0]), int(endpoints[1])))
        return atom1, atom2

    def __contains__(self, endpoints):
        return self._key(endpoints) in self._rows

    def add(self, endpoints, **metadata):
        """
        Adding elements from another item into an item of form mmcif.PdbxContainers.DataContainer.

        Parameters
        ----------
        endpoints : object
            Argument endpoints.

        Returns
        -------
        mmcif.PdbxContainers.DataContainer
            Resulting object in mmcif.PdbxContainers.DataContainer form.

        .. versionadded:: 1.0.0
        """

        key = self._key(endpoints)
        evidence = metadata.get("evidence", "inferred")
        if evidence == "inferred":
            self.has_inference = True
        incoming = {
            "atom1_index": key[0],
            "atom2_index": key[1],
            "bond_type": "covalent",
            "evidence": evidence,
        }
        incoming.update(metadata)

        current = self._rows.get(key)
        if current is None:
            self._rows[key] = incoming
            return

        current_explicit = current.get("evidence") == "explicit"
        incoming_explicit = incoming.get("evidence") == "explicit"
        for field in _MERGED_FIELDS:
            old = current.get(field, pd.NA)
            new = incoming.get(field, pd.NA)
            old_missing = pd.isna(old)
            new_missing = pd.isna(new)
            if new_missing:
                continue
            if old_missing or (incoming_explicit and not current_explicit):
                current[field] = new
            elif old != new and incoming_explicit and current_explicit:
                current[field] = pd.NA
                self.has_conflict = True

        if current_explicit or incoming_explicit:
            current["evidence"] = "explicit"

    def extend(self, endpoints, **metadata):
        """
        Performing extend on form mmcif.PdbxContainers.DataContainer.

        Parameters
        ----------
        endpoints : object
            Argument endpoints.

        Returns
        -------
        object
            Resulting object in object form.

        .. versionadded:: 1.0.0
        """

        for pair in endpoints:
            self.add(pair, **metadata)

    def remap(self, kept_indices, replacements=None):
        """
        Performing remap on form mmcif.PdbxContainers.DataContainer.

        Parameters
        ----------
        kept_indices : object
            Argument kept_indices.
        replacements : object
            Argument replacements.

        Returns
        -------
        object
            Resulting object in object form.

        .. versionadded:: 1.0.0
        """

        replacements = replacements or {}
        index_map = {old: new for new, old in enumerate(kept_indices)}
        remapped = BondAccumulator()
        remapped.has_inference = self.has_inference
        remapped.has_conflict = self.has_conflict
        for row in self._rows.values():
            atom1 = replacements.get(row["atom1_index"], row["atom1_index"])
            atom2 = replacements.get(row["atom2_index"], row["atom2_index"])
            if atom1 not in index_map or atom2 not in index_map or atom1 == atom2:
                continue
            metadata = {
                key: value
                for key, value in row.items()
                if key not in {"atom1_index", "atom2_index"}
            }
            remapped.add((index_map[atom1], index_map[atom2]), **metadata)
        remapped.has_inference |= self.has_inference
        remapped.has_conflict |= self.has_conflict
        return remapped

    @property
    def pairs(self):
        """
        Performing pairs on form mmcif.PdbxContainers.DataContainer.

        Returns
        -------
        object
            Resulting object in object form.

        .. versionadded:: 1.0.0
        """

        return [list(pair) for pair in sorted(self._rows)]

    def to_dataframe(self):
        """
        Converting from mmcif.PdbxContainers.DataContainer to dataframe.

        Returns
        -------
        dataframe
            Resulting object in dataframe form.

        .. versionadded:: 1.0.0
        """

        rows = [self._rows[key] for key in sorted(self._rows)]
        if not rows:
            return pd.DataFrame(columns=["atom1_index", "atom2_index"])
        return pd.DataFrame(rows)
