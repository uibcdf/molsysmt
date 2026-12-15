"""Join the native deletion and heavy-atom reconstruction axes."""

from copy import deepcopy
from hashlib import sha256

import numpy as np

from molsysmt._private.smonitor import StructuralInconsistencyError
from molsysmt._recorda import captures_outputs, record_execution, record_selection

_CALLER = "molsysmt.build.mutate"


def _verify_retained(source, output, forward, keep, policy):
    from molsysmt import pyunitwizard as puw

    mapped = forward[keep]
    fields = ["group_index", "atom_name", "atom_id"]
    # Extraction can change NumPy int64 to nullable Int64. Compare the
    # actual values and normalize missing markers without coercing labels.
    original = source.topology.atoms.iloc[keep][fields].to_numpy(
        dtype=object, na_value=None
    )
    final = output.topology.atoms.iloc[mapped][fields].to_numpy(
        dtype=object, na_value=None
    )
    if len(source.topology.groups) != len(output.topology.groups) or not np.array_equal(
        original, final
    ):
        raise StructuralInconsistencyError(
            "Retained atom identities or group occurrences changed during mutation.",
            caller=_CALLER,
        )
    selected = list(policy) if isinstance(policy, dict) else []
    for name in ["coordinates", *selected]:
        before = getattr(source.structures, name)
        after = getattr(output.structures, name)
        if before is None and after is None:
            continue
        if before is None or after is None:
            raise StructuralInconsistencyError(
                f"Mutation changed the availability of {name}.", caller=_CALLER
            )
        if name != "occupancy":
            unit = "nm" if name == "coordinates" else "nm**2"
            before = puw.get_value(before, to_unit=unit)
            after = puw.get_value(after, to_unit=unit)
        if not np.array_equal(before[:, keep], after[:, mapped], equal_nan=True):
            raise StructuralInconsistencyError(
                f"Mutation changed retained {name}.", caller=_CALLER
            )
        if name in selected:
            generated = np.ones(output.get_n_atoms(), dtype=bool)
            generated[mapped] = False
            if not np.isnan(after[:, generated]).all():
                raise StructuralInconsistencyError(
                    f"Generated atoms acquired {name} observations.", caller=_CALLER
                )


def record_mutation(engine, targets, policy, report=None, *, with_hydrogens=False):
    if not captures_outputs():
        return
    record_selection("mutation_targets", source_group_indices=[i for i, _ in targets])
    facts = dict(
        engine=engine,
        n_targets=len(targets),
        targets=[
            {"source_group_index": int(index), "target_group_name": name}
            for index, name in targets[:32]
        ],
        targets_truncated=len(targets) > 32,
        attribute_policy=policy,
        hydrogen_completion=with_hydrogens,
        status="unchanged" if not targets else "executed",
        map_available=report is not None,
    )
    if report is not None:
        facts.update(
            {
                key: report[key]
                for key in (
                    "method",
                    "schema",
                    "n_source_atoms",
                    "n_output_atoms",
                    "structural_attributes",
                    "status",
                    "reconstruction_history_index",
                )
            }
        )
        facts.update(
            n_removed=len(report["removed_source_atom_indices"]),
            n_generated=len(report["generated_output_atom_indices"]),
            n_unassessed=len(report["unassessed"]),
            output_to_source_int64_le_sha256=sha256(
                report["output_to_source_atom_indices"].astype("<i8").tobytes()
            ).hexdigest(),
        )
    record_execution("mutation", **facts)


def mapped_mutation(source, output, targets, keep, policy, reconstruction=None):
    from molsysmt._private.preparation_history import append_report
    from molsysmt.build.get_missing_heavy_atoms import get_missing_heavy_atoms
    from molsysmt.element.atom import compose_atom_maps
    from molsysmt.native._atom_attribute_projection import measurement_coverage

    n = source.get_n_atoms()
    if keep is None:
        keep = np.arange(n)
    forward = np.full(n, -1, dtype=np.int64)
    forward[keep] = np.arange(len(keep))
    stages = [
        dict(
            schema="molsysmt.atom_map@1",
            method="remove_mutation_side_chains",
            n_source_atoms=n,
            n_output_atoms=len(keep),
            source_to_output_atom_indices=forward,
            output_to_source_atom_indices=keep,
        )
    ]
    state = output.chemical_states._states[0]
    history_index = None
    unassessed = []
    if reconstruction is not None:
        stages.append(reconstruction)
        history_index = len(state._preparation_history) - 1
        unassessed = deepcopy(reconstruction["unassessed"])
    report = compose_atom_maps(stages)
    _verify_retained(
        source, output, report["source_to_output_atom_indices"], keep, policy
    )
    groups = np.arange(len(source.topology.groups))
    missing = (
        get_missing_heavy_atoms(output, selection=[i for i, _ in targets])
        if targets
        else {}
    )
    report.update(
        method="native_mutation",
        engine="MolSysMT",
        status="incomplete"
        if unassessed or missing
        else "changed"
        if targets
        else "unchanged",
        chemical_state_index=0,
        attribute_policy=deepcopy(policy),
        removed_source_atom_indices=np.flatnonzero(forward < 0),
        source_to_output_group_indices=groups,
        output_to_source_group_indices=groups.copy(),
        substitutions=[
            dict(
                source_group_index=int(index),
                output_group_index=int(index),
                source_group_name=str(source.topology.groups.at[index, "group_name"]),
                target_group_name=name,
                remaining_missing_heavy_atoms=missing.get(index, []),
            )
            for index, name in targets
        ],
        unassessed=unassessed,
        dropped_attributes=[]
        if reconstruction is None
        else list(reconstruction["dropped_attributes"]),
        reconstruction_history_index=history_index,
        structural_attributes=measurement_coverage(output.structures),
    )
    append_report(state, report, 0)
    record_mutation("MolSysMT", targets, policy, report)
    return dict(molecular_system=output, report=report)
