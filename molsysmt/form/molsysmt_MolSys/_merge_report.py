"""Track each native projection at the point where its rows are appended."""

from molsysmt._private.variables import is_all


def occurrence(
    position, source, output, starts, atoms, groups, chains, molecules, structures
):
    from molsysmt.native._atom_molecules import resolve

    topology = source.topology
    atoms = list(range(topology.n_atoms)) if is_all(atoms) else list(map(int, atoms))
    entry = {"input_index": position}
    for kind, axis in (
        ("atom", atoms),
        ("group", groups),
        ("chain", chains),
        ("molecule", molecules),
    ):
        new_rows = getattr(output, kind + "s").index[starts[kind] :]
        entry[kind + "_correspondence"] = [
            [int(original), int(new)]
            for original, new in zip(axis, new_rows, strict=True)
        ]
    indices = (
        range(source.structures.n_structures) if is_all(structures) else structures
    )
    entry["structure_correspondence"] = [
        [int(old), new] for new, old in enumerate(indices)
    ]
    missing = {}
    for kind in ("group", "chain", "molecule"):
        owners = (
            resolve(topology)
            if kind == "molecule"
            else topology.atoms[kind + "_index"].to_numpy(dtype="int64", na_value=-1)
        )
        missing[kind] = [i for i in atoms if owners[i] < 0]
    entry["unassigned_atom_indices"] = missing
    return entry


def record_merge(report):
    from molsysmt._recorda import record_execution

    entries = report["occurrences"]
    details = []
    for occurrence in entries[:32]:
        facts = {"input_index": occurrence["input_index"]}
        for key, pairs in occurrence.items():
            if key.endswith("_correspondence"):
                facts[key] = (
                    pairs
                    if len(pairs) <= 128
                    else {"count": len(pairs), "status": "omitted_by_size"}
                )
        facts["unassigned_counts"] = {
            k: len(v) for k, v in occurrence["unassigned_atom_indices"].items()
        }
        details.append(facts)
    record_execution(
        "merge",
        id_policy=report["id_policy"],
        n_inputs=len(entries),
        occurrences=details,
        omitted_occurrences=len(entries) - len(details),
    )
