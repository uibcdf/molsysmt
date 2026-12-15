"""Describe the single position set exposed by OpenFF without reading arrays."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Geometry:
    position_source: str
    has_box: bool
    n_omitted_conformers: int

    @property
    def has_positions(self):
        return self.position_source == "get_positions"

    @property
    def n_structures(self):
        return int(self.has_positions or self.has_box)


def describe_geometry(item, use_first_conformers=False):
    counts = [molecule.n_conformers for molecule in item.molecules]
    if not any(counts):
        source = "absent"
    elif not all(counts):
        source = "incomplete"
    elif len(counts) > 1 and not use_first_conformers:
        source = "independent_molecules"
    else:
        source = "get_positions"
    omitted = sum(counts) - (len(counts) if source == "get_positions" else 0)
    return Geometry(source, item.box_vectors is not None, omitted)
