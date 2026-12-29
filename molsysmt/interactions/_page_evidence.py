"""Read the bounded native columns needed for an explicit scientific check."""

from collections.abc import Mapping
from dataclasses import dataclass

import numpy as np

from molsysmt import pyunitwizard as puw
from molsysmt._recorda import captures_outputs, record_execution, record_selection

DIGEST = dict(
    digestion_source="molsysmt._private.argdigest.interaction_checks",
    digestion_style="registry",
    strictness="error",
)
IONIC = "molsysmt.interactions.ionic.get_ionic_interactions"
HBOND = "molsysmt.interactions.hbonds.get_hbonds"
WATER = "molsysmt.interactions.water_bridges.get_water_bridges"

_ION_UNITS = {"distance": "nm", "positive_charge": "e", "negative_charge": "e"}
_LEG_UNITS = {
    "donor_hydrogen_distance": "nm",
    "donor_acceptor_distance": "nm",
    "hydrogen_acceptor_distance": "nm",
    "dha_angle": "radians",
    "hda_angle": "radians",
}


class PageProblem(Exception):
    def __init__(self, field, status="invalid"):
        self.field = field
        self.status = status


def require(condition, field, status="invalid"):
    if not condition:
        raise PageProblem(field, status)


def _matches(params, **fields):
    for key, value in fields.items():
        require(type(params.get(key)) is str and params[key] == value, key)


def _definition(parameters, family, method, profile):
    require(isinstance(parameters, Mapping), "parameters")
    for key in ("method", "profile", "method_definition"):
        require(isinstance(parameters.get(key), str) and parameters[key], key)
    require(
        (parameters["method"], parameters["profile"]) == (method, profile),
        "method_profile",
        "unsupported",
    )
    require(
        parameters["method_definition"] == f"molsysmt.{family}.{method}.{profile}@1",
        "method_definition",
        "unsupported",
    )


def _profile(page):
    require(isinstance(page.get("schema"), str), "schema")
    require(page["schema"] == "molsysmt.interactions.page@1", "schema", "unsupported")
    method = page.get("method")
    require(type(method) is str and method, "method")
    require(method in (IONIC, HBOND, WATER), "method", "unsupported")
    params = page.get("parameters")
    if method == IONIC:
        _definition(params, "ionic", "minimum_distance", "native")
        return (), dict(_ION_UNITS)
    if method == WATER:
        require(isinstance(params, Mapping), "parameters")
        name = params.get("method")
        require(isinstance(name, str), "method")
        require(
            name in ("hbond_water_path", "two_hbonds_one_water"),
            "method",
            "unsupported",
        )
        _definition(params, "water_bridges", name, "indexed_water")
        order = params.get("mediator_order")
        require(
            type(order) is int
            and order in (1, 2)
            and (name == "hbond_water_path" or order == 1),
            "mediator_order",
        )
        _matches(
            params,
            geometry_rule_version=f"hbond_water_path_order_{order}@1",
            water_definition="explicit_water_graph",
            hydrogen_policy="indexed_atoms_only",
        )
        prefixes = tuple(f"leg_{i}_" for i in range(1, order + 2))
        legs = params.get("hbond_parameters")
    else:
        prefixes = ("",)
        legs = params
    _definition(legs, "hbonds", "baker_hubbard", "nitrogen_oxygen")
    if method == WATER:
        _matches(params, hbond_method=legs["method"], hbond_profile=legs["profile"])
    _matches(
        legs,
        geometry_rule_version="baker_hubbard_hbond@1",
        site_definition="elemental_nitrogen_oxygen",
        distance_reference="hydrogen_acceptor",
        angle_reference="donor_hydrogen_acceptor",
    )
    return prefixes, {
        prefix + k: v for prefix in prefixes for k, v in _LEG_UNITS.items()
    }


def indices(page, field, *, size=None, bound=None):
    values = page.get(field)
    require(
        isinstance(values, np.ndarray)
        and values.ndim == 1
        and values.dtype.kind in "iu"
        and not np.ma.isMaskedArray(values),
        field,
    )
    require(size is None or len(values) == size, field)
    require(
        not (values < 0).any() and (bound is None or not (values >= bound).any()), field
    )
    return values


def count(page, name):
    n = page.get(name)
    require(type(n) is int and n >= 0, name)
    return n


def source_axis(page, kind, local):
    axis = page.get(kind + "_source_indices")
    require(
        isinstance(axis, np.ndarray)
        and not np.ma.isMaskedArray(axis)
        and axis.dtype.kind in "iu"
        and axis.shape == (count(page, "n_" + kind + "s"),),
        kind + "_source_indices",
    )
    selected = axis[local]
    require(
        (selected >= -1).all()
        and (selected < count(page, "source_n_" + kind + "s")).all(),
        kind + "_source_indices",
    )
    if kind == "atom":
        known = local[selected >= 0]
        require(
            len(np.unique(known)) == len(np.unique(axis[known])), "atom_source_indices"
        )
    return selected


def _column(values, units, name, target, size):
    raw, unit = values.get(name), units.get(name)
    require(
        isinstance(raw, np.ndarray)
        and raw.shape == (size,)
        and not np.ma.isMaskedArray(raw)
        and raw.dtype.kind in "iuf"
        and np.isfinite(raw).all(),
        name,
    )
    require(isinstance(unit, str) and 0 < len(unit) <= 64, name)
    try:
        q = puw.quantity(
            np.asarray(raw, dtype=np.float64), unit, form="pint", parser="pint"
        )
        if target == "radians" and not (
            puw.has_unit(q, "radian") or puw.has_unit(q, "degree")
        ):
            raise ValueError("An angle unit is required")
        canonical = np.asarray(puw.get_value(q, to_unit=target), dtype=np.float64)
    except Exception as exc:
        raise PageProblem(name) from exc
    require(np.isfinite(canonical).all(), name)
    if target == "nm":
        require((canonical >= 0).all(), name)
    elif target == "radians":
        require(((canonical >= 0) & (canonical <= np.pi)).all(), name)
    else:
        require(
            (canonical > 0).all()
            if name == "positive_charge"
            else (canonical < 0).all(),
            name,
        )
    return canonical


@dataclass
class Observations:
    method: str
    parameters: Mapping
    prefixes: tuple
    units: dict
    values: dict
    rows: list


def read_observations(page):
    prefixes, units = _profile(page)
    occurrences = indices(page, "occurrence_indices")
    size = len(occurrences)
    require(len(np.unique(occurrences)) == size, "occurrence_indices")
    structures = indices(
        page, "structure_indices", size=size, bound=count(page, "n_structures")
    )
    source = source_axis(page, "structure", structures)
    relations = indices(page, "relation_indices", size=size)
    measurements = page.get("measurements")
    declared = page.get("measure_units")
    require(
        isinstance(measurements, Mapping) and set(measurements) == units.keys(),
        "measurements",
    )
    require(
        isinstance(declared, Mapping) and set(declared) == units.keys(), "measure_units"
    )
    values = {k: _column(measurements, declared, k, v, size) for k, v in units.items()}
    rows = [
        dict(
            occurrence_index=int(i),
            structure_index=int(s),
            relation_index=int(r),
            source_structure_index=int(t),
        )
        for i, s, r, t in zip(occurrences, structures, relations, source, strict=True)
    ]
    return Observations(
        page["method"], page["parameters"], prefixes, units, values, rows
    )


def finish(check, result):
    if captures_outputs():
        rows = result["rows"]
        record_selection(
            "page_indices",
            occurrence_indices=[r["occurrence_index"] for r in rows],
            relation_indices=[r["relation_index"] for r in rows],
            structure_indices=[r["structure_index"] for r in rows],
            source_structure_indices=[r["source_structure_index"] for r in rows],
            model_structure_indices=[r.get("model_structure_index") for r in rows],
        )
        facts = {k: v for k, v in result.items() if k not in {"rows", "participants"}}
        if "participants" in result:
            facts["n_relations"] = len(result["participants"])
            for axis in ("atom_indices", "source_atom_indices", "model_atom_indices"):
                record_selection(
                    "participants_" + axis,
                    **{
                        axis: [
                            i
                            for roles in result["participants"].values()
                            for participant in roles.values()
                            for i in participant[axis]
                        ]
                    },
                )
        facts["n_rows"] = len(rows)
        from itertools import islice

        facts["discrepancies"] = list(
            islice((r for r in rows if r.get("differences")), 4)
        )
        record_execution(check, **facts)
    return result
