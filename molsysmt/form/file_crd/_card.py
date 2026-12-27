"""Read one CHARMM coordinate card, retaining the row order of both domains."""

from dataclasses import dataclass

import numpy as np

from molsysmt import pyunitwizard as puw
from molsysmt._private.query_readers import read_input
from molsysmt._private.smonitor import FormatError


@dataclass
class _Card:
    # Names follow CharmmCrdFile so either source can be checked against a PSF.
    natom: int
    atomno: list
    resno: list
    resname: list
    attype: list
    segid: list
    positions: np.ndarray

    def coordinates(self):
        return puw.quantity(self.positions[None, :, :], "angstroms", standardized=True)


def _records(source):
    for row in source:
        if row.strip() and not row.lstrip().startswith("*"):
            yield row.rstrip("\r\n")


def _header(rows):
    parts = next(rows, "").split()
    try:
        count = int(parts[0])
        if count < 0:
            raise ValueError
    except (IndexError, ValueError) as exc:
        raise FormatError(
            "Expected a nonnegative atom count in the CHARMM CRD header."
        ) from exc
    return count, 2 if "EXT" in parts[1:] else 1


def count_atoms(path):
    with open(path, encoding="utf-8") as source:
        return _header(_records(source))[0]


def _fields(row, scale):
    # In EXT every field is twice as wide. Adjacent negative coordinates
    # can fill both fields completely, with no separating whitespace.
    if len(row) >= 55 * scale and all(
        row[i * scale : (i + 1) * scale].isspace() for i in (10, 15, 50)
    ):
        bounds = (
            (0, 5),
            (5, 10),
            (11, 15),
            (16, 20),
            (20, 30),
            (30, 40),
            (40, 50),
            (51, 55),
        )
        return [row[a * scale : b * scale].strip() for a, b in bounds]
    return row.split()[:8]


def _decode(path):
    with open(path, encoding="utf-8") as source:
        rows = _records(source)
        count, scale = _header(rows)
        numbers, groups, names, atoms, segments, positions = [], [], [], [], [], []
        for i, row in enumerate(rows):
            try:
                serial, group, name, atom, x, y, z, segment = _fields(row, scale)
                if not atom or not name:
                    raise ValueError
                numbers.append(int(serial))
                groups.append(int(group))
                names.append(name)
                atoms.append(atom)
                positions.append((float(x), float(y), float(z)))
                segments.append(segment)
            except ValueError as exc:
                raise FormatError(f"Invalid CHARMM CRD atom row at index {i}.") from exc
    if count != len(numbers):
        raise FormatError(
            f"CHARMM CRD declares {count} atoms but contains {len(numbers)} rows."
        )
    xyz = np.asarray(positions, dtype=float).reshape(count, 3)
    if not np.isfinite(xyz).all():
        raise FormatError("CHARMM CRD coordinates must be finite.")
    return _Card(count, numbers, groups, names, atoms, segments, xyz)


def read_card(path):
    """Share parsed rows within a query, never across independent queries."""
    return read_input(path, _decode)


def topology(card, atom_indices="all"):
    """Project stable labels without inferring chemistry from a coordinate card."""
    from molsysmt._private.name_resolution import (
        classify_group_name as get_group_type_from_group_name,
    )
    from molsysmt._recorda import record_conversion_result
    from molsysmt.element.atom import get_atom_type_from_atom_name
    from molsysmt.native.topology import Topology

    columns = (
        card.atomno,
        card.attype,
        card.resno,
        card.resname,
        card.segid,
        card.positions,
    )
    if any(len(col) != card.natom for col in columns):
        raise FormatError("The CHARMM CRD columns must share one atom count.")
    tmp_item = Topology()
    n_atoms = card.natom
    atom_id, atom_name = card.atomno, card.attype
    atom_type = [get_atom_type_from_atom_name(name) for name in atom_name]
    group_index, group_id, group_name = [], [], []
    chain_index, chain_name = [], []
    previous = None
    for segment, number, name in zip(card.segid, card.resno, card.resname, strict=True):
        current = segment, number
        if current != previous:
            group_id.append(number)
            group_name.append(name)
            previous = current
        elif name != group_name[-1]:
            raise FormatError("Inconsistent names for one CHARMM CRD group.")
        if not chain_name or chain_name[-1] != segment:
            chain_name.append(segment)
        group_index.append(len(group_name) - 1)
        chain_index.append(len(chain_name) - 1)
    group_type = [get_group_type_from_group_name(name) for name in group_name]
    record_conversion_result(
        "crd_inventory",
        n_source_atoms=n_atoms,
        n_source_groups=len(group_name),
        group_key=["segment", "residue_number"],
        inferred_bonds=False,
    )

    n_groups = len(group_name)
    n_chains = len(chain_name)

    tmp_item.reset_atoms(n_atoms=n_atoms)
    tmp_item.reset_groups(n_groups=n_groups)
    tmp_item.reset_chains(n_chains=n_chains)

    tmp_item.atoms["atom_id"] = np.array(
        [str(value) for value in atom_id], dtype=object
    )
    tmp_item.atoms["atom_name"] = np.array(atom_name, dtype=object)
    tmp_item.atoms["atom_type"] = np.array(atom_type, dtype=object)
    tmp_item.atoms["group_index"] = np.array(group_index, dtype=int)
    tmp_item.atoms["chain_index"] = np.array(chain_index, dtype=int)
    tmp_item.groups["group_id"] = np.array(
        [str(value) for value in group_id], dtype=object
    )
    tmp_item.groups["group_name"] = np.array(group_name, dtype=object)
    tmp_item.groups["group_type"] = np.array(group_type, dtype=object)
    tmp_item.chains["chain_id"] = np.array(
        [str(index) for index in range(n_chains)], dtype=object
    )
    tmp_item.chains["chain_name"] = np.array(chain_name, dtype=object)

    return tmp_item.extract(
        atom_indices=atom_indices, copy_if_all=False, skip_digestion=True
    )
