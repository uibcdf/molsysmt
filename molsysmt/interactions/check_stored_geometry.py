"""Replay saved participants in an explicitly mapped nonperiodic model."""

from collections import defaultdict
from collections.abc import Mapping

import numpy as np
from smonitor import signal

from molsysmt import pyunitwizard as puw
from molsysmt._private.argdigest import arg_digest
from molsysmt._private.smonitor import StructuralInconsistencyError
from molsysmt._recorda import recorded_call

from ._page_evidence import (
    DIGEST,
    HBOND,
    IONIC,
    WATER,
    PageProblem,
    count,
    finish,
    indices,
    read_observations,
    require,
    source_axis,
)

_ATOL = {"nm": 1e-6, "radians": 1e-6, "e": 0.0}


def _mapped(source, mapping, bound, field):
    require(
        mapping is not None
        and all(i >= 0 and i in mapping and 0 <= mapping[i] < bound for i in source),
        field,
        "unavailable",
    )
    return [int(mapping[i]) for i in source]


def _catalog(page, data, atom_map, n_atoms):
    keys = indices(page, "relation_catalog_indices").tolist()
    require(
        len(set(keys)) == len(keys)
        and set(keys) == {row["relation_index"] for row in data.rows},
        "relation_catalog_indices",
    )
    relation_type = {IONIC: "ionic_contact", HBOND: "hbond", WATER: "water_bridge"}[
        data.method
    ]
    kinds = page.get("relation_types")
    require(
        isinstance(kinds, (tuple, list))
        and all(type(k) is str for k in kinds)
        and list(kinds) == [relation_type] * len(keys),
        "relation_types",
    )
    expected = (
        ["positive", "negative"]
        if data.method == IONIC
        else [
            prefix + role
            for prefix in data.prefixes
            for role in ("donor", "hydrogen", "acceptor")
        ]
    )
    roles = page.get("participant_roles")
    require(
        isinstance(roles, (tuple, list))
        and all(type(role) is str for role in roles)
        and list(roles) == expected * len(keys),
        "participant_roles",
    )
    starts = indices(page, "relation_participant_offsets", size=len(keys) + 1)
    require(
        np.array_equal(starts, np.arange(len(keys) + 1) * len(expected)),
        "relation_participant_offsets",
    )
    atoms = indices(page, "participant_atoms", bound=count(page, "n_atoms"))
    offsets = indices(page, "participant_atom_offsets", size=len(roles) + 1)
    require(
        offsets[0] == 0
        and offsets[-1] == len(atoms)
        and (offsets[1:] > offsets[:-1]).all(),
        "participant_atom_offsets",
    )
    source = source_axis(page, "atom", atoms)
    target = _mapped(source.tolist(), atom_map, n_atoms, "atom_map")
    catalog = {}
    for index, key in enumerate(keys):
        participants = {}
        for k in range(int(starts[index]), int(starts[index + 1])):
            sl = slice(offsets[k], offsets[k + 1])
            participants[roles[k]] = dict(
                atom_indices=atoms[sl].tolist(),
                source_atom_indices=source[sl].tolist(),
                model_atom_indices=target[sl],
            )
        catalog[key] = participants
    return catalog


def _check_model(model, page, data, state, structure_map):
    from molsysmt import get
    from molsysmt.native import MolSys

    require(isinstance(model, MolSys), "molecular_system", "unsupported")
    require(
        model.structures is not None
        and model.topology is not None
        and model.chemical_states is not None
        and model.structures.coordinates is not None,
        "model_domains",
        "unavailable",
    )
    require(
        state is not None and state < model.chemical_states.n_chemical_states,
        "chemical_state_index",
        "unavailable",
    )
    declarations = [data.parameters]
    if data.method == WATER:
        declarations.append(data.parameters["hbond_parameters"])
    for params in declarations:
        require(
            type(params.get("chemical_state_index")) is int
            and params["chemical_state_index"] == state,
            "chemical_state_index",
            "unavailable",
        )
        require(type(params.get("pbc")) is bool, "pbc", "unavailable")
        require(not params["pbc"], "pbc", "unsupported")
    require(
        "image_vectors" in page and "image_offsets" in page,
        "image_evidence",
        "unavailable",
    )
    require(
        page["image_vectors"] is None and page["image_offsets"] is None,
        "image_evidence",
        "unsupported",
    )
    require(
        len({r["structure_index"] for r in data.rows})
        == len({r["source_structure_index"] for r in data.rows}),
        "ambiguous_structure_map",
        "unavailable",
    )
    frames = _mapped(
        [r["source_structure_index"] for r in data.rows],
        structure_map,
        model.structures.n_structures,
        "structure_map",
    )
    by_frame = defaultdict(list)
    for i, frame in enumerate(frames):
        data.rows[i]["model_structure_index"] = frame
        by_frame[frame].append(i)
    assignments = get(
        model, structure_indices=list(by_frame), structure_chemical_state_index=True
    )
    require(
        assignments is not None
        and len(assignments) == len(by_frame)
        and all(isinstance(v, (int, np.integer)) and v == state for v in assignments),
        "structure_chemical_state_index",
        "unavailable",
    )
    return by_frame


def _charge_centers(model, state, params):
    from molsysmt.physchem import get_charge_centers

    evidence = params.get("charge_evidence")
    require(
        isinstance(evidence, Mapping)
        and type(evidence.get("assume_complete_connectivity")) is bool,
        "charge_evidence",
        "unavailable",
    )
    try:
        centers = get_charge_centers(
            model,
            chemical_state=state,
            assume_complete_connectivity=evidence["assume_complete_connectivity"],
        )
    except StructuralInconsistencyError as exc:
        raise PageProblem("charge_evidence", "unavailable") from exc
    for parameter, field in (
        ("charge_source", "charge_source"),
        ("participant_definition", "definition"),
        ("recognition_rule_version", "rule_version"),
    ):
        require(
            type(params.get(parameter)) is str and params[parameter] == centers[field],
            parameter,
            "unsupported",
        )
    require(
        centers["chemical_state_index"] == state, "chemical_state_index", "unavailable"
    )

    def members(i, prefix):
        start, end = centers[prefix + "atom_offsets"][i : i + 2]
        return centers[prefix + "atom_indices"][start:end].tolist()

    return {
        tuple(sorted(members(i, ""))): (float(charge), members(i, "geometry_"))
        for i, charge in enumerate(puw.get_value(centers["charges"], to_unit="e"))
    }


def _ionic(model, rows, catalog, centers):
    from molsysmt.structure import get_minimum_distances

    for row in rows:
        roles = catalog[row["relation_index"]]
        references, back = [], {}
        actual = row["recomputed"]
        for role in ("positive", "negative"):
            part = roles[role]
            ids = part["model_atom_indices"]
            key = tuple(sorted(ids))
            require(key in centers, "charge_center_membership", "unavailable")
            charge, atoms = centers[key]
            actual[role + "_charge"] = charge
            references.append(atoms)
            back.update(zip(ids, part["source_atom_indices"], strict=True))
        a, b = references
        require(set(a).isdisjoint(b), "charge_center_membership")
        xyz = model.structures.get_coordinates(
            indices=a + b, structure_indices=[row["model_structure_index"]]
        )
        require(
            np.isfinite(puw.get_value(xyz, to_unit="nm")).all(),
            "coordinates",
            "unavailable",
        )
        pair, distance = get_minimum_distances(
            model,
            selection=a,
            selection_2=b,
            structure_indices=[row["model_structure_index"]],
            pbc=False,
        )
        i, j = pair[0]
        chosen = [int(a[i]), int(b[j])]
        row["minimum_pair"] = dict(
            model_atom_indices=chosen, source_atom_indices=[back[x] for x in chosen]
        )
        actual["distance"] = float(puw.get_value(distance, to_unit="nm")[0])


def _triplets(roles, prefixes, elements):
    previous = set()
    heavy = set()
    shared = set()
    triples = []
    for prefix in prefixes:
        parts = [
            roles[prefix + name]["model_atom_indices"]
            for name in ("donor", "hydrogen", "acceptor")
        ]
        require(all(len(part) == 1 for part in parts), "singleton_role")
        d, h, a = [part[0] for part in parts]
        require(len({d, h, a}) == 3, "triplet")
        require(
            elements[h] == "H"
            and elements[d] in ("N", "O")
            and elements[a] in ("N", "O"),
            "participant_elements",
            "unavailable",
        )
        if previous:
            common = previous & {d, a}
            require(len(common) == 1 and not common & shared, "water_path")
            require(elements[next(iter(common))] == "O", "water_oxygen", "unavailable")
            shared.update(common)
        heavy.update((d, a))
        previous = {d, a}
        triples.append((d, h, a))
    require(len(heavy) == len(triples) + 1, "water_path")
    return triples


def _legs(model, data, catalog, by_frame):
    from molsysmt.structure._triplet_geometry import triplet_geometry

    elements = model.topology.atoms["atom_type"].astype(str).tolist()
    triples = {
        k: _triplets(roles, data.prefixes, elements) for k, roles in catalog.items()
    }
    # Use the detector's vertex order and numerical geometry without searching.
    for frame, indices_in_frame in by_frame.items():
        rows = [data.rows[i] for i in indices_in_frame]
        axis = np.asarray([triples[r["relation_index"]] for r in rows]).reshape(-1, 3)
        xyz = model.structures.get_coordinates(
            indices=axis.ravel(), structure_indices=[frame]
        )
        observed = puw.get_value(xyz, to_unit="nm").reshape(-1, 3, 3)
        require(np.isfinite(observed).all(), "coordinates", "unavailable")
        dh, da, ha, hda, dha = triplet_geometry(observed)
        for j, row in enumerate(rows):
            for leg, prefix in enumerate(data.prefixes):
                k = j * len(data.prefixes) + leg
                row["recomputed"].update(
                    {
                        prefix + "donor_hydrogen_distance": float(dh[k]),
                        prefix + "donor_acceptor_distance": float(da[k]),
                        prefix + "hydrogen_acceptor_distance": float(ha[k]),
                        prefix + "hda_angle": float(hda[k]),
                        prefix + "dha_angle": float(dha[k]),
                    }
                )


def _compare(data):
    for i, row in enumerate(data.rows):
        row["residuals"] = {}
        row["differences"] = []
        for name, unit in data.units.items():
            actual = row["recomputed"][name]
            require(np.isfinite(actual), name, "unavailable")
            diff = actual - float(data.values[name][i])
            row["residuals"][name] = diff
            if abs(diff) > _ATOL[unit]:
                row["differences"].append(
                    dict(
                        field=name,
                        unit=unit,
                        saved=float(data.values[name][i]),
                        recomputed=actual,
                        residual=diff,
                    )
                )


@signal(tags=["api", "interactions"])
@recorded_call("molsysmt.interactions.check_stored_geometry", "stored_geometry")
@arg_digest(**DIGEST)
def check_stored_geometry(
    molecular_system,
    page,
    *,
    atom_map,
    structure_map,
    chemical_state_index,
    skip_digestion=False,
    return_recorda=False,
):
    """Checking a saved page against explicitly linked nonperiodic coordinates.

    Parameters
    ----------
    molecular_system : molecular system
        Native MolSys whose coordinates and assigned state are being checked.
    page : mapping
        Bounded native page returned by ``Interactions.to_page()``.
    atom_map : mapping or None
        Zero-based source atom indices to model atom indices. Include every
        participant atom, even when the source and model orders coincide.
    structure_map : mapping or None
        Zero-based source structure indices to model structure indices.
        Both maps must be one-to-one on the supplied indices.
    chemical_state_index : int or None
        State required in the saved declaration and each linked structure.
        Missing evidence, including a None map or state, prevents replay.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.
    return_recorda : bool, default=False
        Return the operation's Recorda view alongside the result.

    Returns
    -------
    dict or tuple
        Report with ordered rows, participants by relation, measured units,
        recomputed values and signed residuals (recomputed minus saved).
        Status is ``consistent``, ``mismatch``, ``empty``, ``unsupported``,
        ``unavailable`` or ``invalid``. Optionally return its Recorda view.

    Notes
    -----
    Only explicitly nonperiodic native ionic, Baker–Hubbard nitrogen/oxygen
    and indexed one- or two-water observations are supported. Use absolute
    tolerances of 1e-6 nm and 1e-6 radians. Formal charges must agree exactly
    in elementary charge units. The operation checks the supplied geometry
    independently of cutoffs and does not establish completeness.

    See Also
    --------
    molsysmt.interactions.check_declared_limits

    Examples
    --------
    >>> import molsysmt as msm
    >>> from molsysmt.native import MolSys
    >>> model = MolSys(n_atoms=2)
    >>> model.topology.atoms["atom_type"] = ["Na", "Cl"]
    >>> msm.set(model, element="atom", formal_charge=[1, -1])
    >>> xyz = [[[0., 0., 0.], [0.30, 0., 0.]]]
    >>> model.structures.append(coordinates=msm.pyunitwizard.quantity(xyz, "nm"))
    >>> result = msm.interactions.ionic.get_ionic_interactions(
    ...     model, "0.4 nm", pbc=False, assume_complete_connectivity=True,
    ... )
    >>> page = result.to_page(limit=1)
    >>> report = msm.interactions.check_stored_geometry(
    ...     model, page, atom_map={0: 0, 1: 1},
    ...     structure_map={0: 0}, chemical_state_index=0)
    >>> report["status"], report["rows"][0]["minimum_pair"]["source_atom_indices"]
    ('consistent', [0, 1])

    .. admonition:: User guide

       See :ref:`Interaction results <user-tools-interactions-result>`.

    .. versionadded:: Unreleased
    """
    report = dict(
        schema="molsysmt.interactions.stored_geometry@1",
        rows=[],
        absolute_tolerances=_ATOL.copy(),
        chemical_state_index=chemical_state_index,
    )
    try:
        data = read_observations(page)
        report.update(
            method=data.method,
            method_definition=data.parameters["method_definition"],
            units=data.units,
        )
        if not data.rows:
            report.update(status="empty")
        else:
            frames = _check_model(
                molecular_system, page, data, chemical_state_index, structure_map
            )
            catalog = _catalog(
                page, data, atom_map, len(molecular_system.topology.atoms)
            )
            for row in data.rows:
                row["recomputed"] = {}
            if data.method == IONIC:
                centers = _charge_centers(
                    molecular_system, chemical_state_index, data.parameters
                )
                _ionic(molecular_system, data.rows, catalog, centers)
            else:
                _legs(molecular_system, data, catalog, frames)
            _compare(data)
            failed = sum(bool(r["differences"]) for r in data.rows)
            report.update(
                status="mismatch" if failed else "consistent",
                rows=data.rows,
                participants=catalog,
                n_mismatches=failed,
                pbc=False,
            )
    except PageProblem as exc:
        report.update(status=exc.status, reason=exc.field)
    return finish("stored_geometry", report)
