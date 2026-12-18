"""Resolve nonbonded atom partitions against a validated mechanical table."""

from collections import defaultdict

from molsysmt._private.mechanical_identity import json_sha256
from molsysmt._private.smonitor import ArgumentConflictError
from molsysmt._recorda import captures_outputs, record_execution


def axis_summary(partitions, field="particle_indices"):
    if partitions is None:
        return None
    count = sum(map(len, partitions))
    summary = dict(
        n_partitions=len(partitions), n_indices=count, sha256=json_sha256(partitions)
    )
    if len(partitions) <= 32 and count <= 256:
        summary[field] = [list(map(int, row)) for row in partitions]
    else:
        summary["status"] = "omitted_by_size"
    return summary


def _dependent_sites(block):
    """Index only sites without a selectable atom of their own."""
    children = defaultdict(list)
    mapping = block["atom_to_particle"]
    if len(mapping) == len(block["mass"]):
        return children
    mapped = set(mapping)
    for group in block.get("virtual_sites", ()):
        for site, parents in zip(
            group["site_indices"], group["parent_indices"], strict=True
        ):
            if site not in mapped:
                for parent in parents:
                    children[parent].append((int(site), len(parents)))
    return children


def particle_partitions(block, facts, rows, columns, *, caller):
    """Include extra sites with all their parents, independently in each set."""
    mapping = block["atom_to_particle"]
    children = _dependent_sites(block)
    if captures_outputs():
        axes = dict(
            policy="all_parents_for_unmapped_sites",
            rows=axis_summary(rows, "atom_indices"),
            columns=axis_summary(columns, "atom_indices"),
        )
        record_execution("particle_partitions", **axes)
        # Failed queries publish only their bounded rejection evidence.
        facts = dict(facts, particle_partitions=axes)

    def expand(partitions, argument):
        result = []
        for index, atoms in enumerate(partitions):
            particles = mapping[atoms].tolist()
            remaining = {}
            # Each selected particle contributes once. Appended sites can in
            # turn complete other sites, regardless of table order.
            for parent in particles:
                for site, count in children.get(parent, ()):
                    missing = remaining.get(site, count) - 1
                    if missing:
                        remaining[site] = missing
                    else:
                        del remaining[site]
                        particles.append(site)
            if remaining:
                site = next(iter(remaining))
                source = (
                    "parameter_set_index"
                    if "parameter_set_index" in facts
                    else "particle_parameters"
                )
                error = ArgumentConflictError(
                    argument,
                    source,
                    caller=caller,
                    reason=f"{argument} partition {index} selects only some parents of virtual site {site}. "
                    "Select all or none of its parents in each partition.",
                )
                error.extra["particle_selection"] = dict(
                    reason="partial_virtual_site",
                    argument=argument,
                    partition_index=index,
                    site_particle_index=site,
                    n_missing_parents=remaining[site],
                    **facts,
                )
                raise error
            result.append(particles)
        return result

    return expand(rows, "selection"), None if columns is None else expand(
        columns, "selection_2"
    )
