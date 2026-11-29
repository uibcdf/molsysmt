"""Exercise a presence fraction with three structures using the public API."""

import argparse
import json
from math import fsum
from pathlib import Path

import numpy as np

import molsysmt as msm
from molsysmt.native import MolSys, Structures

ANALYSIS = "temporal_presence_reference"


def reference_system():
    participants = [
        {"role": "donor", "atom_indices": [0]},
        {"role": "hydrogen", "atom_indices": [1]},
        {"role": "acceptor", "atom_indices": [2]},
    ]
    analysis = msm.Interactions.from_records(
        [
            dict(
                structure_index=0,
                interaction_type="hbond",
                participants=participants,
                measurements={"hydrogen_acceptor_distance": 0.19},
                evidence=evidence,
            )
            for evidence in ("synthetic_observation_a", "synthetic_observation_b")
        ],
        n_atoms=3,
        n_structures=3,
        evaluated_structure_indices=[0, 1],
        method="three_structure_synthetic_reference",
        parameters={"pbc": False},
        measure_units={"hydrogen_acceptor_distance": "nm"},
        software={"molsysmt": msm.__version__},
        source_id="temporal_presence_source",
        atom_source_indices=[7, 8, 12],
        structure_source_indices=[4, 9, 18],
        source_n_atoms=13,
        source_n_structures=19,
    )
    coordinates = np.zeros((3, 3, 3))
    coordinates[:, 1, 0] = 0.10
    coordinates[:, 2, 0] = [0.29, 0.65, 0.29]
    system = MolSys(n_atoms=3)
    system.structures = Structures(
        coordinates=msm.pyunitwizard.quantity(coordinates, "nm")
    )
    system.interactions = {ANALYSIS: analysis}
    return system


def describe(analysis):
    # The unit of sampling is a distinct structure in one named analysis.
    requested = [2, 0, 1, 0]
    sampled = list(dict.fromkeys(requested))
    view = analysis.query(structure_indices=sampled)
    evaluated = set(view.evaluated_structure_indices.tolist())

    observations = {i: [] for i in sampled}
    presence = {}
    offset = 0
    while offset is not None:
        page = view.to_page(offset=offset, limit=1)
        for structure, relation, occurrence in zip(
            page["structure_indices"].tolist(),
            page["relation_indices"].tolist(),
            page["occurrence_indices"].tolist(),
            strict=True,
        ):
            observations[structure].append(occurrence)
            presence.setdefault(relation, set()).add(structure)
        offset = page["next_offset"]

    def fraction(structures, weights):
        denominator = fsum(weights[i] for i in sampled if i in evaluated)
        numerator = fsum(weights[i] for i in sampled if i in structures)
        return dict(
            numerator=numerator,
            denominator=denominator,
            fraction=numerator / denominator if denominator else None,
        )

    weights = dict(zip(range(3), (2.0, 1.0, 50.0), strict=True))
    structures = []
    for index in sampled:
        status = "unevaluated"
        if index in evaluated:
            status = "with_occurrences" if observations[index] else "evaluated_empty"
        structures.append(
            dict(
                structure_index=index,
                source_structure_index=int(analysis.structure_source_indices[index]),
                status=status,
                weight=weights[index],
                occurrence_indices=observations[index],
            )
        )

    relations = []
    for index, present in sorted(presence.items()):
        relation = analysis.relation(index)
        participants = []
        for participant in relation["participants"]:
            atoms = participant["atom_indices"]
            participants.append(
                dict(
                    role=participant["role"],
                    atom_indices=atoms.tolist(),
                    source_atom_indices=analysis.atom_source_indices[atoms].tolist(),
                )
            )
        relations.append(
            dict(
                relation_index=index,
                interaction_type=relation["interaction_type"],
                participants=participants,
                presence_structure_indices=[i for i in sampled if i in present],
                uniform=fraction(present, dict.fromkeys(sampled, 1.0)),
                weighted=fraction(present, weights),
            )
        )

    scope = analysis.evaluation_scope
    return dict(
        analysis=ANALYSIS,
        source_id=analysis.source_id,
        method=analysis.method,
        parameters=analysis.parameters,
        units=analysis.measure_units,
        software=analysis.software,
        requested_structure_indices=requested,
        evaluated_structure_indices=[i for i in sampled if i in evaluated],
        evaluation_mode=scope["mode"],
        evaluated_atom_indices=scope["atom_indices"].tolist(),
        structures=structures,
        relations=relations,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="New H5MSM output path")
    args = parser.parse_args()
    system = reference_system()
    report = describe(system.interactions[ANALYSIS])
    (relation,) = report["relations"]
    assert report["evaluated_structure_indices"] == [0, 1]
    assert [row["status"] for row in report["structures"]] == [
        "unevaluated",
        "with_occurrences",
        "evaluated_empty",
    ]
    assert report["structures"][1]["occurrence_indices"] == [0, 1]
    assert relation["presence_structure_indices"] == [0]
    assert relation["uniform"] == dict(numerator=1, denominator=2, fraction=0.5)
    assert relation["weighted"] == dict(numerator=2, denominator=3, fraction=2 / 3)

    msm.h5msm.write(system, args.output)
    recovered = msm.h5msm.read(args.output).interactions[ANALYSIS]
    assert describe(recovered) == report
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
