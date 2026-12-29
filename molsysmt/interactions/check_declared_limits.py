"""Assess observed interaction rows against their saved detector criteria."""

from collections.abc import Mapping
from math import inf, isfinite, nextafter, pi

import numpy as np
from smonitor import signal

from molsysmt import pyunitwizard as puw
from molsysmt._private.argdigest import arg_digest
from molsysmt._recorda import recorded_call

from ._page_evidence import (
    DIGEST,
    IONIC,
    WATER,
    PageProblem,
    _matches,
    finish,
    read_observations,
    require,
)


def _threshold(parameters, name, unit):
    record = parameters.get(name)
    require(
        isinstance(record, Mapping)
        and type(record.get("unit")) is str
        and record["unit"] == unit,
        name,
    )
    value = record.get("value")
    require(
        type(value) in (float, int)
        and -np.finfo(float).max <= value <= np.finfo(float).max
        and isfinite(value),
        name,
    )
    require(value > 0 if unit == "nm" else 0 <= value <= pi, name)
    return float(value)


def _rules(data):
    params = data.parameters
    if data.method == IONIC:
        _matches(
            params,
            distance_comparison="less_than_or_equal",
            cutoff_roundoff="one_float64_ulp",
        )
        maximum = _threshold(params, "distance_threshold", "nm")
        bound = nextafter(maximum, inf)
        require(isfinite(bound), "distance_threshold")
        return {
            "distance": dict(unit="nm", comparison="<=", threshold=maximum, bound=bound)
        }
    if data.method == WATER:
        params = params["hbond_parameters"]
    _matches(params, comparisons="strict")
    distance = _threshold(params, "distance_threshold", "nm")
    angle = _threshold(params, "angle_threshold", "radians")
    return {
        "hydrogen_acceptor_distance": dict(
            unit="nm", comparison="<", threshold=distance, bound=distance
        ),
        "dha_angle": dict(unit="radians", comparison=">", threshold=angle, bound=angle),
    }


def _violations(page, data, key, rule):
    compare = {"<=": np.greater, "<": np.greater_equal, ">": np.less_equal}[
        rule["comparison"]
    ]
    failed = compare(data.values[key], rule["bound"])
    source = page["measure_units"][key]
    if source != rule["unit"]:
        # A conversion can round a value on the wrong side onto the boundary.
        bound = puw.quantity(rule["bound"], rule["unit"], form="pint", parser="pint")
        failed |= compare(
            page["measurements"][key], puw.get_value(bound, to_unit=source)
        )
    return np.flatnonzero(failed)


@signal(tags=["api", "interactions"])
@recorded_call("molsysmt.interactions.check_declared_limits", "declared_limits")
@arg_digest(**DIGEST)
def check_declared_limits(page, *, skip_digestion=False, return_recorda=False):
    """Checking recorded interaction measurements against their declared limits.

    Parameters
    ----------
    page : mapping
        A bounded native dictionary from ``Interactions.to_page()``. Preserve
        its measurement columns, units, method parameters and occurrence axes.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.
    return_recorda : bool, default=False
        Return the operation's Recorda view alongside the result.

    Returns
    -------
    dict or tuple
        Report with status, rules and rows in page order, optionally followed
        by a Recorda view. Status is ``consistent``, ``contradiction``,
        ``empty``, ``invalid`` or ``unsupported``. Each difference identifies a
        measured field and the one-based bridge leg when applicable.

    Notes
    -----
    The native ionic cutoff includes the next binary64 value above the
    threshold in nm. Baker–Hubbard nitrogen/oxygen observations require
    H–A strictly below the distance threshold and D–H–A strictly above the
    angle threshold. These checks apply to each indexed bridge leg.
    A valid empty page provides declaration evidence only. The check
    neither searches for missing observations nor verifies coordinates.

    See Also
    --------
    molsysmt.interactions.check_stored_geometry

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
    >>> msm.interactions.check_declared_limits(page)["status"]
    'consistent'
    >>> page["parameters"]["distance_threshold"]["value"] = 0.2
    >>> msm.interactions.check_declared_limits(page)["status"]
    'contradiction'

    .. admonition:: User guide

       See :ref:`Interaction results <user-tools-interactions-result>`.

    .. versionadded:: Unreleased
    """
    report = dict(schema="molsysmt.interactions.declared_limits@1", rows=[])
    try:
        data = read_observations(page)
        rules = _rules(data)
    except PageProblem as exc:
        report.update(status=exc.status, reason=exc.field)
        return finish("declared_limits", report)
    for row in data.rows:
        row["differences"] = []
    for leg, prefix in enumerate(data.prefixes or ("",), start=1):
        for field, rule in rules.items():
            key = prefix + field
            for i in _violations(page, data, key, rule):
                data.rows[i]["differences"].append(
                    dict(
                        field=key,
                        leg=leg if prefix else None,
                        value=float(data.values[key][i]),
                        **rule,
                    )
                )
    failed = sum(bool(row["differences"]) for row in data.rows)
    report.update(
        method=data.method,
        method_definition=data.parameters["method_definition"],
        rules=rules,
        rows=data.rows,
        n_contradictions=failed,
        status="empty"
        if not data.rows
        else "contradiction"
        if failed
        else "consistent",
    )
    return finish("declared_limits", report)
