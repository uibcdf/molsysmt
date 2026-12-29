"""Private stable-topology layer probe for H5MSM 0.5."""

import json

import h5py
import numpy as np
import pandas as pd

from molsysmt._private.hdf5_validation import integer_metadata, schema_version
from molsysmt.native.chemical_states_dict import _decode_series, _encode_series
from molsysmt.native.topology import Topology

_TABLES = {
    "atoms": (
        "atom_id",
        "atom_name",
        "atom_type",
        "isotope",
        "group_index",
        "chain_index",
    ),
    "groups": ("group_id", "group_name", "group_type", "molecule_index"),
    "molecules": ("molecule_id", "molecule_name", "molecule_type", "entity_index"),
    "entities": ("entity_id", "entity_name", "entity_type"),
    "chains": ("chain_id", "chain_name", "chain_type"),
}


def validate_independent_topology(topology):
    """Validate the stable topology tables before creating a file."""
    if not isinstance(topology, Topology):
        raise TypeError("The topology layer requires native Topology.")
    from molsysmt.native._atom_molecules import stored

    stored(topology)
    from molsysmt.native._group_naming import stored as stored_naming

    stored_naming(topology)
    if getattr(topology, "_chain_group_membership", None) is not None:
        from molsysmt.native._chain_groups import by_chain, pack

        pack(topology, by_chain(topology))
    for name, columns in _TABLES.items():
        if set(getattr(topology, name).columns) != set(columns):
            raise ValueError(f"Topology table {name!r} has a noncanonical schema.")


def write_independent_topology(root, topology, *, compression="gzip"):
    """Write only stable inventory and hierarchy, without covalent records."""
    if "topology" in root:
        raise ValueError("The topology layer already exists.")
    validate_independent_topology(topology)

    group = root.create_group("topology")
    membership = getattr(topology, "_chain_group_membership", None)
    from molsysmt.native._atom_molecules import stored

    atom_molecules = stored(topology)
    from molsysmt.native._group_naming import encode as encode_naming

    naming = encode_naming(topology)
    if (
        atom_molecules is None
        and topology.n_atoms
        and topology.n_molecules
        and not topology.n_groups
    ):
        # A new unknown declaration must not look like the legacy implicit
        # reference-component encoding when both domains are loaded together.
        atom_molecules = np.full(topology.n_atoms, -1, dtype=np.int64)
    group.attrs["schema_version"] = (
        4
        if naming is not None
        else 3
        if atom_molecules is not None
        else 1
        if membership is None
        else 2
    )
    for name, columns in _TABLES.items():
        table = getattr(topology, name)
        table_group = group.create_group(name)
        table_group.attrs["n_rows"] = len(table)
        for column in columns:
            payload = _encode_series(table[column])
            column_group = table_group.create_group(column)
            column_group.attrs["dtype"] = payload["dtype"]
            values = payload["values"]
            options = {"compression": compression} if compression is not None else {}
            if values.dtype.kind in "USO":
                column_group.create_dataset(
                    "values",
                    data=values.astype(object),
                    dtype=h5py.string_dtype(),
                    **options,
                )
            else:
                column_group.create_dataset("values", data=values, **options)
            column_group.create_dataset(
                "null_mask", data=payload["null_mask"], **options
            )
    if membership is not None:
        from molsysmt.native._chain_groups import by_chain

        by_chain(topology)
        packed = group.create_group("chain_groups")
        packed.create_dataset("offsets", data=membership[0], dtype="i8")
        packed.create_dataset("indices", data=membership[1], dtype="i8")
    if atom_molecules is not None:
        options = {"compression": compression} if compression is not None else {}
        group.create_dataset(
            "atom_molecules", data=atom_molecules, dtype="i8", **options
        )
    if naming is not None:
        declared = group.create_group("group_naming_schemes")
        declared.attrs["schema_version"] = naming["schema_version"]
        declared.attrs["profiles"] = json.dumps(naming["profiles"])
        options = {"compression": compression} if compression is not None else {}
        declared.create_dataset("codes", data=naming["codes"], dtype="u1", **options)


def _topology_layout(group):
    """Check the topology schema before a resident or projected column read."""
    version = schema_version(group, (1, 2, 3, 4), "H5MSM 0.5 topology layer")
    expected = set(_TABLES) | ({"chain_groups"} if version == 2 else set())
    if version == 3:
        expected |= {"atom_molecules"}
        if "chain_groups" in group:
            expected.add("chain_groups")
    if version == 4:
        expected.add("group_naming_schemes")
        expected |= {
            name for name in ("chain_groups", "atom_molecules") if name in group
        }
    if set(group) != expected:
        raise ValueError("The topology layer has missing or unknown tables.")

    sizes = {}
    for name, columns in _TABLES.items():
        table_group = group[name]
        if set(table_group) != set(columns):
            raise ValueError(f"Topology table {name!r} has missing or unknown columns.")
        n_rows = integer_metadata(
            table_group.attrs["n_rows"], f"topology.{name}.n_rows"
        )
        if n_rows < 0:
            raise ValueError(f"Topology table {name!r} has an invalid row count.")
        sizes[name] = n_rows
    return version, sizes


def _column_datasets(group, table, column, size):
    """Check the selected column before inspecting or reading its datasets."""
    column_group = group[table][column]
    if set(column_group) != {"values", "null_mask"}:
        raise ValueError(f"Topology column {table}/{column} has an invalid schema.")
    values = column_group["values"]
    mask = column_group["null_mask"]
    if values.shape != (size,) or mask.shape != (size,):
        raise ValueError(f"Topology column {table}/{column} has the wrong length.")
    return column_group, values, mask


def _column(group, table, column, size, rows=None):
    from molsysmt._private.h5msm_storage.indexing import read_rows

    column_group, values, mask = _column_datasets(group, table, column, size)
    # h5py can decode a complete column into NumPy's variable-width UTF-8
    # storage. Give pandas the usual Python strings and keep partial reads
    # on the ordered row path, including empty and repeated selections.
    string = h5py.check_string_dtype(values.dtype)
    if (
        rows is None
        and string is not None
        and string.encoding == "utf-8"
        and string.length is None
        and h5py.version.version_tuple[:2] >= (3, 14)
        and hasattr(np.dtypes, "StringDType")
    ):
        data = values.astype("T")[:].astype(object)
    else:
        data = read_rows(values.asstr() if values.dtype.kind in "OSU" else values, rows)
    payload = {
        "dtype": column_group.attrs["dtype"],
        "values": data,
        "null_mask": read_rows(mask, rows),
    }
    return _decode_series(payload)


def _atom_molecules(group, n_atoms):
    dataset = group["atom_molecules"]
    if (
        dataset.shape != (n_atoms,)
        or dataset.dtype.kind != "i"
        or dataset.dtype.itemsize != 8
    ):
        raise ValueError("Invalid topology atom/molecule membership shape or dtype.")
    return dataset


def read_inventory_rows(root, source, fields, indices):
    """Read selected labels and their stored hierarchy on the original axes."""
    from ._h5msm_hierarchy import parent_fields, read_parents

    group = root["topology"]
    version, sizes = _topology_layout(group)
    parents = parent_fields(source).intersection(fields)
    direct = None
    if source == "atom" and any(
        key.startswith(("molecule_", "entity_")) for key in parents
    ):
        if version in (1, 2) and not sizes["groups"] and sizes["molecules"]:
            return None
        if "atom_molecules" in group:
            direct = _atom_molecules(group, sizes["atoms"])

    def selected_column(table, name, rows):
        return _column(group, table, name, sizes[table], rows)

    result = read_parents(
        source, indices, parents, sizes, selected_column, atom_molecules=direct
    )
    for name in fields:
        if name in result:
            continue
        if name == "atom_index":
            result[name] = list(indices)
            continue
        series = _column(group, "atoms", name, sizes["atoms"], indices)
        if name == "atom_id":
            series = series.astype("string")
        if name in ("atom_id", "isotope"):
            result[name] = series.to_numpy(dtype=object, na_value=None).tolist()
        else:
            result[name] = series.to_numpy().tolist()
    return result


def read_independent_topology(root):
    """Read an optional stable topology without synthesizing chemistry."""
    if "topology" not in root:
        return None
    group = root["topology"]
    version, sizes = _topology_layout(group)
    tables = {}
    for name, columns in _TABLES.items():
        table = pd.DataFrame(index=range(sizes[name]))
        for column in columns:
            table[column] = _column(group, name, column, sizes[name])
        tables[name] = table

    topology = Topology(
        n_atoms=len(tables["atoms"]),
        n_groups=len(tables["groups"]),
        n_molecules=len(tables["molecules"]),
        n_entities=len(tables["entities"]),
        n_chains=len(tables["chains"]),
        skip_digestion=True,
    )
    for name, table in tables.items():
        target = getattr(topology, name)
        for column in table:
            target[column] = table[column]
    topology._coerce_id_columns_to_string()
    if version == 2 or version in (3, 4) and "chain_groups" in group:
        packed = group["chain_groups"]
        if set(packed) != {"offsets", "indices"}:
            raise ValueError("Invalid topology chain/group membership datasets.")
        offsets, indices = packed["offsets"][:], packed["indices"][:]
        if (
            offsets.ndim != 1
            or indices.ndim != 1
            or offsets.dtype.kind not in "iu"
            or indices.dtype.kind not in "iu"
            or len(offsets) != topology.n_chains + 1
            or offsets[0] != 0
            or np.any(offsets[1:] < offsets[:-1])
            or offsets[-1] != len(indices)
        ):
            raise ValueError("Invalid topology chain/group membership offsets.")
        try:
            topology.set_chain_groups(
                [indices[offsets[i] : offsets[i + 1]] for i in range(topology.n_chains)]
            )
        except Exception as error:
            raise ValueError("Invalid topology chain/group membership.") from error
    if version in (3, 4) and "atom_molecules" in group:
        from molsysmt.native._atom_molecules import compact, stored

        dataset = _atom_molecules(group, topology.n_atoms)
        values = np.asarray(dataset[:], dtype=np.int64)
        topology._atom_molecule_membership = values
        try:
            stored(topology)
        except Exception as error:
            raise ValueError("Invalid topology atom/molecule membership.") from error
        topology._atom_molecule_membership = compact(values)
    if version == 4:
        from molsysmt.native._group_naming import decode as decode_naming

        declared = group["group_naming_schemes"]
        if (
            not isinstance(declared, h5py.Group)
            or set(declared) != {"codes"}
            or set(declared.attrs)
            != {
                "schema_version",
                "profiles",
            }
        ):
            raise ValueError("Invalid group naming declaration datasets or metadata.")
        try:
            profiles = json.loads(declared.attrs["profiles"])
        except (TypeError, ValueError) as error:
            raise ValueError("Invalid group naming declaration registry.") from error
        schema = declared.attrs["schema_version"]
        if not isinstance(schema, (int, np.integer)) or isinstance(
            schema, (bool, np.bool_)
        ):
            raise ValueError("Invalid group naming declaration schema version.")
        codes = declared["codes"]
        if (
            not isinstance(codes, h5py.Dataset)
            or codes.dtype != np.dtype("uint8")
            or codes.shape != (topology.n_groups,)
        ):
            raise ValueError("Invalid group naming declaration dataset shape or dtype.")
        topology._group_naming_codes = decode_naming(
            {
                "schema_version": int(schema),
                "profiles": profiles,
                "codes": codes[:],
            },
            topology.n_groups,
        )
    return topology
