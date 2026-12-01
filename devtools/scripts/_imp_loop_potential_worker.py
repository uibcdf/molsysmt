"""Score loop coordinates in an isolated IMP interpreter."""

import argparse
import json
from hashlib import file_digest
from math import isfinite
from pathlib import Path
from time import perf_counter

PAIR_CUTOFF_ANGSTROM = 15.0


def checksum(path):
    with Path(path).open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def score(batch):
    import IMP
    import IMP.algebra
    import IMP.atom
    import IMP.container
    import IMP.core
    import IMP.score_functor

    if batch.get("schema") != "molsysmt.loop_potential_input@1":
        raise ValueError("Expected a staged loop scoring input.")
    start = perf_counter()
    model = IMP.Model()
    chain = IMP.atom.Chain.setup_particle(IMP.Particle(model), "A")
    observed = batch["observed_groups"]
    position = batch["insertion_position"]
    candidates = batch["candidates"]
    loop = [
        dict(name=name, atoms=atoms)
        for name, atoms in zip(
            batch["loop_group_names"], candidates[0]["atoms"], strict=True
        )
    ]
    if not 0 < position < len(observed):
        raise ValueError("Expected two observed flanks for the loop.")
    groups = observed[:position] + loop + observed[position:]
    fixed, moving, inventory, identities = [], [], [], {}
    for index, row in enumerate(groups):
        residue = IMP.atom.Residue.setup_particle(
            IMP.Particle(model), IMP.atom.ResidueType(row["name"]), index + 1
        )
        chain.add_child(residue)
        particle_indexes = []
        for name, xyz in row["atoms"].items():
            atom = IMP.atom.Atom.setup_particle(
                IMP.Particle(model), IMP.atom.AtomType(name)
            )
            residue.add_child(atom)
            IMP.core.XYZ.setup_particle(atom.get_particle(), IMP.algebra.Vector3D(*xyz))
            label = atom.get_particle_index()
            particle_indexes.append(label)
            identities[int(label)] = [index + 1, row["name"], name]
        if position <= index < position + len(loop):
            moving.extend(particle_indexes)
            inventory.append(dict(zip(row["atoms"], particle_indexes, strict=True)))
        else:
            fixed.extend(particle_indexes)

    IMP.atom.add_dope_score_data(chain)
    IMP.atom.add_loop_statistical_score_data(chain)
    keys = {
        "dope": IMP.score_functor.Dope.get_dope_type_key(),
        "fiser_melo": IMP.score_functor.LoopStatistical.get_loop_type_key(),
    }
    untyped = {
        method: [
            p
            for p in moving + fixed
            if not model.get_has_attribute(key, p) or model.get_attribute(key, p) < 0
        ]
        for method, key in keys.items()
    }
    missing = {int(p) for particles in untyped.values() for p in particles}
    if any(int(p) in missing for p in moving):
        raise ValueError(
            "A generated loop atom is missing a statistical-potential type."
        )
    shared_fixed = [p for p in fixed if int(p) not in missing]
    mobile = IMP.container.ListSingletonContainer(model, moving)
    environment = IMP.container.ListSingletonContainer(model, shared_fixed)
    within = IMP.container.ClosePairContainer(mobile, PAIR_CUTOFF_ANGSTROM, 0.0)
    within.add_pair_filter(IMP.atom.SameResiduePairFilter())
    across = IMP.container.CloseBipartitePairContainer(
        mobile, environment, PAIR_CUTOFF_ANGSTROM, 0.0
    )
    scores = {
        "dope": IMP.atom.DopePairScore(PAIR_CUTOFF_ANGSTROM),
        "fiser_melo": IMP.atom.LoopStatisticalPairScore(PAIR_CUTOFF_ANGSTROM),
    }
    terms = {
        method: (
            IMP.container.PairsRestraint(potential, within),
            IMP.container.PairsRestraint(potential, across),
        )
        for method, potential in scores.items()
    }
    rows = []
    for candidate in candidates:
        for atoms, mapping in zip(candidate["atoms"], inventory, strict=True):
            if atoms.keys() != mapping.keys():
                raise ValueError("Loop atom inventories differ between candidates.")
            for name, label in mapping.items():
                IMP.core.XYZ(model, label).set_coordinates(
                    IMP.algebra.Vector3D(*atoms[name])
                )
        row = {"candidate_id": candidate["candidate_id"]}
        for method, (internal, external) in terms.items():
            loop_loop = internal.evaluate(False)
            loop_environment = external.evaluate(False)
            total = loop_loop + loop_environment
            if not isfinite(total):
                raise ValueError(f"{method} returned a nonfinite candidate score.")
            row[method] = dict(
                loop_loop=loop_loop, loop_environment=loop_environment, total=total
            )
        rows.append(row)

    return dict(
        schema="molsysmt.loop_potential_scores@1",
        case=batch["case"],
        source_sha256=batch["source_sha256"],
        imp_version=IMP.get_module_version(),
        cutoff_angstrom=PAIR_CUTOFF_ANGSTROM,
        context="same-chain heavy atoms; same-group and observed-observed pairs excluded",
        tables_sha256={
            name: checksum(IMP.score_functor.get_data_path(name))
            for name in ("dope_score.lib", "melo_score.lib")
        },
        observed_system_atoms=batch["observed_system_atoms"],
        observed_chain_heavy_atoms=len(fixed),
        scored_observed_chain_heavy_atoms=len(shared_fixed),
        scored_loop_heavy_atoms=len(moving),
        untyped_observed_atoms={
            method: [identities[int(p)] for p in labels]
            for method, labels in untyped.items()
        },
        elapsed_seconds=perf_counter() - start,
        scores=rows,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    result = score(json.loads(args.input.read_text()))
    result["score_input_sha256"] = checksum(args.input)
    with args.output.open("x") as stream:
        json.dump(result, stream, indent=2, allow_nan=False)
        stream.write("\n")


if __name__ == "__main__":
    main()
