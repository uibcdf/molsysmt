"""Read GROMACS particle occurrences without assigning force constants."""

from collections import OrderedDict, defaultdict
from contextlib import closing
from dataclasses import dataclass, field

import numpy as np
from depdigest import dep_digest

from molsysmt._private.query_readers import read_input
from molsysmt._private.smonitor import FormatError
from molsysmt._recorda import record_conversion_result

# These are the text counterparts of chemical interactions in tpr_body.rs.
# A distance restraint, an exclusion or a special pair need not be a bond.
_BOND_FUNCTIONS = {1, 2, 3, 4, 5, 7, 8}
_INVENTORY = {
    "moleculetype",
    "atoms",
    "bonds",
    "constraints",
    "settles",
    "molecules",
    "atomtypes",
}


@dataclass
class _Template:
    ids: list = field(default_factory=list)
    names: list = field(default_factory=list)
    types: list = field(default_factory=list)
    charges: list = field(default_factory=list)
    groups: list = field(default_factory=list)
    group_ids: list = field(default_factory=list)
    group_names: list = field(default_factory=list)
    bonds: set = field(default_factory=set)

    def atom(self, fields):
        serial, kind, group, name, atom, _ = fields[:6]
        if int(serial) != len(self.ids) + 1:
            raise ValueError(
                "atom numbers must start at one in each molecule and be consecutive"
            )
        if len(fields) > 8:
            raise ValueError("dual-state [ atoms ] rows require a compiled TPR")
        if not self.group_ids or (self.group_ids[-1], self.group_names[-1]) != (
            group,
            name,
        ):
            self.group_ids.append(group)
            self.group_names.append(name)
        self.groups.append(len(self.group_ids) - 1)
        self.ids.append(serial)
        self.types.append(kind)
        self.names.append(atom)
        self.charges.append(_charge(fields[6]) if len(fields) > 6 else None)

    def edge(self, a, b, chemical):
        if a == b or min(a, b) < 1 or max(a, b) > len(self.ids):
            raise ValueError("invalid local endpoints")
        if chemical:
            self.bonds.add((min(a, b) - 1, max(a, b) - 1))


def _charge(text):
    value = float(text)
    if not np.isfinite(value):
        raise ValueError("nonfinite charge")
    return value


def _parse(lines):
    templates = {}
    composition = []
    atom_types = {}
    section = current = None
    for line in lines:
        row = line.strip()
        if not row:
            continue
        if row.startswith("["):
            if not row.endswith("]"):
                raise FormatError("Invalid GROMACS TOP section header.")
            section = row[1:-1].strip().lower()
            if section == "intermolecular_interactions":
                raise FormatError("Use a compiled TPR for intermolecular interactions.")
            if section in {"system", "molecules", "moleculetype"}:
                current = None
            continue
        if section not in _INVENTORY:
            continue
        fields = row.split()
        try:
            if section == "atomtypes":
                # [ name [bond_type] [atomic_number] mass charge ptype v w ]
                if len(fields) not in (6, 7, 8):
                    raise ValueError("invalid atom type fields")
                number = (
                    int(fields[-6]) if len(fields) > 6 and fields[-6].isdigit() else 0
                )
                atom_types[fields[0]] = (number, _charge(fields[-4]))
            elif section == "moleculetype":
                name, _ = fields
                if name in templates:
                    raise ValueError("duplicate molecule definition")
                current = templates[name] = _Template()
            elif section == "molecules":
                name, count = fields
                count = int(count)
                if count < 0 or name not in templates or not templates[name].ids:
                    raise ValueError("invalid molecule name or count")
                if count:
                    composition.append((name, count))
            elif current is None:
                raise ValueError("missing molecule definition")
            elif section == "atoms":
                current.atom(fields)
            elif section == "settles":
                first, kind = map(int, fields[:2])
                if kind != 1:
                    raise ValueError("unsupported SETTLE function")
                for other in (first + 1, first + 2):
                    current.edge(first, other, True)
            else:
                a, b, kind = map(int, fields[:3])
                if section == "constraints":
                    if kind not in (1, 2):
                        raise ValueError("unsupported constraint function")
                    current.edge(a, b, kind == 1)
                else:
                    if kind not in range(1, 11):
                        raise ValueError("unsupported bond function")
                    current.edge(a, b, kind in _BOND_FUNCTIONS)
        except (ValueError, IndexError) as exc:
            raise FormatError(f"Invalid GROMACS [ {section} ] row ({exc}).") from exc
    if not composition:
        raise FormatError("A GROMACS TOP requires a nonempty [ molecules ] inventory.")
    return templates, composition, atom_types


@dep_digest("parmed")
def _decode(path):
    from parmed import gromacs
    from parmed.gromacs._gromacsfile import GromacsFile

    # Use the same preprocessor, include directory and default define as
    # ParmEd's GromacsTopologyFile. No external process is invoked.
    with closing(
        GromacsFile(
            str(path),
            includes=[gromacs.GROMACS_TOPDIR],
            defines=OrderedDict(FLEXIBLE=1),
        )
    ) as lines:
        templates, composition, atom_types = _parse(lines)
    arrays = defaultdict(list)
    symbols = {}
    atom_offset = group_offset = molecule_offset = 0
    for name, copies in composition:
        source = templates[name]
        n_atoms, n_groups = len(source.ids), len(source.group_ids)
        groups = np.arange(copies, dtype=np.int64)
        arrays["group_molecules"].append(np.repeat(groups + molecule_offset, n_groups))
        arrays["atom_groups"].append(
            np.tile(source.groups, copies)
            + np.repeat(groups * n_groups + group_offset, n_atoms)
        )
        arrays["molecule_names"].append(
            np.full(copies, symbols.setdefault(name, len(symbols)), dtype=np.int64)
        )
        for key, labels in (
            ("atom_names", source.names),
            ("group_names", source.group_names),
        ):
            arrays[key].append(
                np.tile([symbols.setdefault(s, len(symbols)) for s in labels], copies)
            )
        for key, values in (
            ("group_ids", source.group_ids),
            ("atom_ids", source.ids),
            ("ff_types", source.types),
        ):
            arrays[key].append(np.tile(np.asarray(values, dtype=object), copies))
        numbers, charges = [], []
        for kind, charge in zip(source.types, source.charges, strict=True):
            number, default = atom_types.get(kind, (0, None))
            numbers.append(number)
            charges.append(default if charge is None else charge)
        arrays["atomic_numbers"].append(np.tile(numbers, copies))
        arrays["charges"].append(np.tile(np.asarray(charges, dtype=object), copies))
        edges = np.asarray(sorted(source.bonds), dtype=np.int64).reshape(-1, 2)
        arrays["bonds"].append(
            (
                edges[None, :, :] + (atom_offset + groups * n_atoms)[:, None, None]
            ).reshape(-1, 2)
        )
        atom_offset += copies * n_atoms
        group_offset += copies * n_groups
        molecule_offset += copies
    data = {k: np.concatenate(v) for k, v in arrays.items()}
    data["symbols"] = list(symbols)
    return data


def read_inventory(path):
    return read_input(path, _decode)


def assignments(path):
    return _assignments(read_inventory(path))


def _assignments(data):
    from molsysmt.native import MolecularMechanics

    charges = data["charges"]
    return MolecularMechanics(
        partial_charge=charges.copy() if any(x is not None for x in charges) else None,
        atom_ff_type=data["ff_types"].copy(),
    )


def project(path, atom_indices, *, topology_only):
    from molsysmt._private.resident_inventory import retained_atoms
    from molsysmt.native import MolSys, Topology
    from molsysmt.native.tpr_file_handler import _fill_topology

    data = read_inventory(path)
    sizes = dict(
        n_atoms=len(data["atom_ids"]),
        n_groups=len(data["group_ids"]),
        n_molecules=len(data["molecule_names"]),
    )
    system = Topology(**sizes) if topology_only else MolSys(**sizes)
    top = system if topology_only else system.topology
    atom_indices = retained_atoms(top, atom_indices, project, provider="gromacs")
    _fill_topology(top, data)
    top.atoms["atom_id"] = data["atom_ids"].copy()
    if not topology_only:
        system.chemical_states._append_chemical_state_bonds(
            data["bonds"], bond_type="covalent", evidence="explicit"
        )
        system.chemical_states._states[0].connectivity_completeness = "partial"
        charges = data["charges"]
        system.molecular_mechanics = _assignments(data)
    result = system.extract(
        atom_indices=atom_indices, copy_if_all=False, skip_digestion=True
    )
    output = result if topology_only else result.topology
    record_conversion_result(
        "gromacs_top_inventory",
        preprocessor="parmed",
        defines={"FLEXIBLE": 1},
        target="molsysmt.Topology" if topology_only else "molsysmt.MolSys",
        **sizes,
        n_explicit_edges=len(data["bonds"]),
        n_selected_atoms=output.n_atoms,
        topology_only=topology_only,
        parameterized=False,
        connectivity=None if topology_only else "partial",
        n_missing_charges=sum(q is None for q in charges)
        if not topology_only
        else None,
    )
    return result
