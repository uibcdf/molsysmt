"""Bind the parameters and mappings of an imported AMBER model."""

from hashlib import sha256
from json import dumps


def system_sha256(system):
    from openmm import XmlSerializer

    return sha256(XmlSerializer.serialize(system).encode()).hexdigest()


def map_sha256(atom_map):
    return sha256(
        dumps(
            [
                atom_map["n_source_atoms"],
                atom_map["output_to_source_atom_indices"].tolist(),
            ]
        ).encode()
    ).hexdigest()


def carrier_sha256(atom_ids, names, elements, graph):
    """Hash the ordered atom labels and assigned bond graph without coordinates."""
    atoms = [
        (str(i), str(n), str(e))
        for i, n, e in zip(atom_ids, names, elements, strict=True)
    ]
    edges = sorted(sorted(map(int, edge)) for edge in graph.edges)
    return sha256(dumps([atoms, edges], ensure_ascii=True).encode()).hexdigest()
