"""Resolving requested insertions against one unchanged input hierarchy."""

from collections.abc import Mapping
from dataclasses import dataclass

import numpy as np
import pandas as pd

from molsysmt import pyunitwizard as puw
from molsysmt._private.amino_acid_templates import family
from molsysmt._private.residue_templates import load_residue_template
from molsysmt._private.smonitor import ArgumentError, StructuralInconsistencyError

from ._peptide_junctions import valid_index

CALLER = "molsysmt.build.add_missing_residues"


@dataclass
class Residue:
    name: str
    label: str
    coordinates: dict
    bonds: list
    template: dict


@dataclass
class Insertion:
    chain: int
    position: int
    previous: int | None
    next: int | None
    molecule: int | None
    residues: list

    @property
    def slot(self):
        return self.next if self.next is not None else self.previous + 1


def _key(value):
    return (
        isinstance(value, tuple)
        and len(value) == 2
        and all(valid_index(index) and index >= 0 for index in value)
    )


def reported_sites(report, *, caller=CALLER):
    if report is None:
        return {}
    try:
        if report["schema"] != "molsysmt.missing_residue_report@1":
            raise ValueError("Unsupported missing-residue report schema.")
        sites = {}
        for chain in report["chains"]:
            for gap in chain["gaps"]:
                key = (chain["chain_index"], gap["insertion_position"])
                if not _key(key) or key in sites:
                    raise ValueError("Detection report has ambiguous positions.")
                sites[key] = (chain, gap)
        return sites
    except (AttributeError, KeyError, TypeError, ValueError) as error:
        raise ArgumentError("detection_report", caller=caller, cause=error) from error


def _label(value):
    return None if pd.isna(value) else str(value)


def resolve_site(topology, chains, key, names, report, sites, *, caller=CALLER):
    if not _key(key) or not isinstance(names, (list, tuple)) or not names:
        raise ArgumentError("missing_residues", caller=caller, value=key)
    if report is None:
        chain, position = key
        if chain >= len(chains) or not chains[chain] or position > len(chains[chain]):
            raise ArgumentError("missing_residues", caller=caller, value=key)
        return int(chain), int(position), [None] * len(names)

    try:
        declaration, gap = sites[key]
        chain = declaration["source_chain_index"]
        if not valid_index(chain) or not 0 <= chain < len(chains):
            raise ValueError("Invalid input chain index.")
        if (
            declaration["status"] != "evaluated"
            or declaration["selection_covers_source_groups"] is not True
            or declaration["chain_id"] != _label(topology.chains["chain_id"].iat[chain])
            or [row["name"] for row in gap["residues"]] != names
        ):
            raise ValueError(
                "The report must identify an evaluated complete input chain and gap."
            )

        def anchor(field):
            row = gap[field]
            if row is None:
                return None
            index = row["source_group_index"]
            if not valid_index(index) or index not in chains[chain]:
                raise ValueError("A gap anchor is outside its input chain.")
            if row["group_id"] != _label(topology.groups["group_id"].iat[index]):
                raise ValueError("A gap anchor label disagrees with the input.")
            return index

        previous, following = anchor("previous_group"), anchor("next_group")
        members = chains[chain]
        position = members.index(following) if following is not None else len(members)
        expected_previous = members[position - 1] if position else None
        if previous != expected_previous:
            raise ValueError("The report anchors must be adjacent on the input chain.")
        labels = []
        for row in gap["residues"]:
            label = row["author_sequence_id"] or row["pdb_sequence_id"]
            code = row["insertion_code"]
            if label is not None:
                label = str(label) + (str(code) if code is not None else "")
            labels.append(label)
        return int(chain), position, labels
    except (AttributeError, KeyError, TypeError, ValueError) as error:
        raise ArgumentError("detection_report", caller=caller, cause=error) from error


def _residue(name, label, supplied, allow_oxt):
    if family(name, None, caller=CALLER, require_context=False) != "standard":
        raise ArgumentError(
            "missing_residues",
            caller=CALLER,
            value=name,
            message="Use standard amino-acid names for explicit residue insertion.",
        )
    template = load_residue_template(name)
    expected = set(template["atoms"])
    allowed = expected | ({"OXT"} if allow_oxt else set())
    if not isinstance(supplied, Mapping) or not expected <= supplied.keys() <= allowed:
        raise ArgumentError(
            "residue_coordinates",
            caller=CALLER,
            message=f"Supply all heavy atoms of {name}. OXT is allowed at the new C terminus.",
        )
    coordinates = {}
    for atom in (*template["atoms"], *(["OXT"] if "OXT" in supplied else [])):
        try:
            if not (
                puw.is_quantity(supplied[atom])
                and puw.check(supplied[atom], dimensionality={"[L]": 1})
            ):
                raise ValueError("Coordinates require length units.")
            position = np.asarray(
                puw.get_value(supplied[atom], to_unit="nm"), dtype=float
            )
            if position.shape != (3,) or not np.isfinite(position).all():
                raise ValueError("An atom requires one finite three-component vector.")
        except (TypeError, ValueError) as error:
            raise ArgumentError(
                "residue_coordinates", caller=CALLER, cause=error
            ) from error
        coordinates[atom] = position
    bonds = list(
        zip(
            template["bonds"],
            template.get("bond_orders", [None] * len(template["bonds"])),
            strict=True,
        )
    )
    if "OXT" in coordinates:
        bonds.append((("C", "OXT"), None))
    return Residue(name, label, coordinates, bonds, template)


def plan_insertions(topology, missing, coordinates, report):
    if (
        any(not _key(key) for key in list(missing) + list(coordinates))
        or missing.keys() != coordinates.keys()
    ):
        raise ArgumentError(
            "residue_coordinates",
            caller=CALLER,
            message="Use the same (chain index, insertion position) keys as missing_residues.",
        )
    chains = [list(groups) for groups in topology.chain_groups]
    sites = reported_sites(report)
    plans = []
    used_sites = set()
    used_ids = [
        set(topology.groups["group_id"].iloc[groups].dropna().astype(str))
        for groups in chains
    ]
    for key, names in missing.items():
        payload = coordinates[key]
        if (
            not isinstance(names, (list, tuple))
            or not names
            or not isinstance(payload, (list, tuple))
            or len(payload) != len(names)
        ):
            raise ArgumentError(
                "residue_coordinates",
                caller=CALLER,
                message="Supply one atom-coordinate mapping per listed residue.",
            )
        chain, position, labels = resolve_site(
            topology, chains, key, list(names), report, sites
        )
        members = chains[chain]
        if not members or (chain, position) in used_sites:
            raise ArgumentError("missing_residues", caller=CALLER, value=key)
        used_sites.add((chain, position))
        previous = members[position - 1] if position else None
        following = members[position] if position < len(members) else None
        anchors = [group for group in (previous, following) if group is not None]
        if any(
            str(topology.groups["group_type"].iat[group]) != "amino acid"
            for group in anchors
        ):
            raise StructuralInconsistencyError(
                reason="Insertion points must have observed amino-acid flanks.",
                caller=CALLER,
            )
        molecules = topology.groups["molecule_index"].iloc[anchors].dropna().unique()
        if len(molecules) > 1:
            raise StructuralInconsistencyError(
                reason="Insertion flanks declare different stable molecules.",
                caller=CALLER,
            )
        residues = []
        next_id = len(members) + 1
        for index, (name, label, supplied) in enumerate(
            zip(names, labels, payload, strict=True)
        ):
            if label is None:
                while str(next_id) in used_ids[chain]:
                    next_id += 1
                label = str(next_id)
            if label in used_ids[chain]:
                raise ArgumentError(
                    "detection_report",
                    caller=CALLER,
                    message=f"Inserted group label {label!r} already exists in chain {chain}.",
                )
            used_ids[chain].add(label)
            residues.append(
                _residue(
                    name, label, supplied, following is None and index == len(names) - 1
                )
            )
        plans.append(
            Insertion(
                chain,
                position,
                previous,
                following,
                molecules[0] if len(molecules) else None,
                residues,
            )
        )
    return sorted(plans, key=lambda item: (item.slot, item.chain, item.position))
