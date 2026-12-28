"""Inventory single-field query paths and candidate gaps for every registered form.

Use --form openmm.Simulation for attribute and element detail. An unadvertised
getter is a review candidate. It can be a stub or have a narrower contract.
The graph alone cannot confirm any value on an actual object.
Use --consolidation to join the conversion and access inventories. Add
--form to inspect specific sources or --json for all underlying rows.
"""

import argparse
import ast
import csv
import inspect
import json
import sys
import textwrap
from collections import Counter
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from devtools.scripts.validate_form_adapters import attribute_route


def describe(form, modules, catalog):
    """Keep unsupported levels distinct from a wholly unreachable declaration."""
    module = modules[form]
    declared = {}
    unadvertised = {}
    for name, spec in sorted(catalog.items()):
        if module.attributes.get(name):
            declared[name] = {
                element: attribute_route(form, name, element, modules, catalog)
                for element in spec["get_from"]
            }
        else:
            found = [
                element
                for element in spec["get_from"]
                if callable(getattr(module, f"get_{name}_from_{element}", None))
            ]
            if found:
                unadvertised[name] = found
    return {"form": form, "declared": declared, "unadvertised_getters": unadvertised}


def summarize(detail):
    """Count each declaration once and list gaps at finer element granularity."""
    fields = detail["declared"]
    result = dict(
        form=detail["form"],
        declared=len(fields),
        direct=0,
        derived=0,
        pipe_only=0,
        unreachable=0,
        partial_levels=0,
        unadvertised_getters=len(detail["unadvertised_getters"]),
    )
    for levels in fields.values():
        paths = [path for path in levels.values() if path]
        if not paths:
            result["unreachable"] += 1
            continue
        if len(paths) < len(levels):
            result["partial_levels"] += 1
        if any(len(path) == 2 and path[-1] == "getter" for path in paths):
            result["direct"] += 1
        elif any(len(path) == 2 for path in paths):
            result["derived"] += 1
        else:
            result["pipe_only"] += 1
    return result


def _implementation(function):
    """Separate obvious refusal or empty bodies from methods requiring execution."""
    if not callable(function):
        return "missing"
    try:
        code = textwrap.dedent(inspect.getsource(inspect.unwrap(function)))
        definition = ast.parse(code).body[0]
    except (OSError, SyntaxError, TypeError, ValueError):
        return "opaque"
    if not isinstance(definition, ast.FunctionDef):
        return "opaque"
    body = [
        stmt
        for stmt in definition.body
        if not (
            isinstance(stmt, (ast.Pass, ast.Import, ast.ImportFrom))
            or (isinstance(stmt, ast.Expr) and isinstance(stmt.value, ast.Constant))
        )
    ]
    if not body:
        return "empty"
    if isinstance(body[0], ast.Raise):
        return "refusal"
    return "candidate"


def _iterator_route(factory):
    if not callable(factory):
        return "missing"
    methods = [
        _implementation(getattr(factory, name, None))
        for name in ("__init__", "__next__")
    ]
    for status in ("refusal", "empty", "missing", "opaque"):
        if status in methods:
            return status
    return "candidate"


def describe_access(form, modules, catalog):
    """Describe separate routes for a single item, without asserting runtime success."""
    from molsysmt.form._declarative import EDIT_TARGETS, ITERATION_TARGETS

    source = modules[form]
    edit_form = EDIT_TARGETS.get(form, form)
    cursor_form = ITERATION_TARGETS.get(form, form)
    edits = {}
    for method, function in sorted(vars(modules[edit_form]).items()):
        if (
            not method.startswith("set_")
            or "_to_" not in method
            or not callable(function)
        ):
            continue
        name, element = method[4:].rsplit("_to_", 1)
        if name not in catalog:
            continue
        edits[method] = {
            "declared": bool(source.attributes.get(name)),
            "default_element": element == catalog[name]["set_to"],
            "implementation": _implementation(function),
        }
    cursors = {
        axis: _iterator_route(getattr(modules[cursor_form], factory, None))
        for axis, factory in (
            ("inventory", "TopologyIterator"),
            ("structures", "StructuresIterator"),
        )
    }
    return {
        "form": form,
        "conversion_targets": sorted(source._convert_to),
        "get": summarize(describe(form, modules, catalog)),
        "set": {"owner": edit_form, "methods": edits},
        "iterator": {"owner": cursor_form, **cursors},
    }


def _access_counts(rows):
    """Keep declaration, method and cursor counts on their respective axes."""
    reads = Counter()
    for row in rows:
        reads.update({k: v for k, v in row["get"].items() if k != "form"})
    return {
        "forms": len(rows),
        "reads": dict(reads),
        "declared_setter_candidates": sum(
            method["declared"] and method["implementation"] == "candidate"
            for row in rows
            for method in row["set"]["methods"].values()
        ),
        "iterator_candidates": {
            axis: sum(row["iterator"][axis] == "candidate" for row in rows)
            for axis in ("inventory", "structures")
        },
    }


def consolidation(rows, graph, planned, fidelity, *, details=False):
    """Join by ordered pair. Source filters must preserve both legs of a path."""
    from devtools.scripts.audit_native_conversion_routes import possible_hubs

    sources = {row["form"] for row in rows}
    selected = {edge for edge in graph if edge[0] in sources}
    coverage = {(e["source"], e["target"]): e["coverage"] for e in fidelity}
    paths = possible_hubs(graph)
    external = selected.intersection(paths)
    via = {edge for edge in external if paths[edge]}
    planned_paths = possible_hubs(planned)
    assigned_sources = {s for s, _ in selected} - {s for s, _ in selected - planned}

    def counts(edges):
        totals = Counter(coverage.get(edge, "outside_tier1") for edge in edges)
        return {
            "total": len(edges),
            "exhaustive_preflight": totals["exhaustive_preflight"],
            "scoped_preflight": totals["scoped_preflight"],
            "outside_tier1": totals["outside_tier1"],
        }

    report = {
        "scope": "static_candidates",
        "assigned": counts(selected & planned),
        "unassigned": counts(selected - planned),
        "external_nonidentity": {
            "total": len(external),
            "with_native_path": len(via),
            "direct_and_both_legs_assigned": sum(
                bool(planned_paths.get(edge)) for edge in via
            ),
        },
        "access": _access_counts(rows),
        "access_all_outgoing_assigned": _access_counts(
            [r for r in rows if r["form"] in assigned_sources]
        ),
    }
    if details:
        report["forms"] = rows
        report["routes"] = [
            {
                "source": s,
                "target": t,
                "assigned": (s, t) in planned,
                "coverage": coverage.get((s, t), "outside_tier1"),
                "native_paths": {
                    hub: {
                        "first_assigned": (s, hub) in planned,
                        "second_assigned": (hub, t) in planned,
                    }
                    for hub in paths[s, t]
                }
                if (s, t) in external
                else None,
            }
            for s, t in sorted(selected)
        ]
    return report


def _consolidation_report(rows, details):
    from devtools.scripts import audit_conversion_execution as execution
    from devtools.scripts import audit_conversion_fidelity as fidelity

    graph = execution.declared_edges()
    plan = execution.read_plan()
    errors = execution.audit_plan(graph, plan)["errors"]
    if errors:
        raise SystemExit("\n".join(errors))
    report = consolidation(
        rows,
        graph,
        execution.planned_edges(graph, plan),
        fidelity.build_audit()["edges"],
        details=details,
    )
    return {"profile": plan["profile"], **report}


def main():
    from molsysmt.attribute import attributes
    from molsysmt.form import _dict_modules

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--form", action="append", choices=sorted(_dict_modules))
    parser.add_argument(
        "--json",
        action="store_true",
        help="Show element routes, or include all source and target rows with --consolidation.",
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--access",
        action="store_true",
        help="List conversion targets, read routes, setter candidates and iterator factories. No molecular data are executed.",
    )
    mode.add_argument(
        "--consolidation",
        action="store_true",
        help="Compare direct routes, native paths, Tier 1 preflight and access candidates.",
    )
    args = parser.parse_args()
    forms = args.form or sorted(_dict_modules)
    if args.access or args.consolidation:
        from molsysmt import configure

        if args.consolidation:
            forms = list(dict.fromkeys(forms))
        with configure.context(show_all_capabilities=True):
            inventory = [
                describe_access(form, _dict_modules, attributes) for form in forms
            ]
            report = (
                _consolidation_report(inventory, details=bool(args.form or args.json))
                if args.consolidation
                else {"scope": "static_candidates", "forms": inventory}
            )
        print(json.dumps(report, indent=2))
        return
    entries = [describe(form, _dict_modules, attributes) for form in forms]
    if args.json or args.form:
        print(json.dumps(entries, indent=2))
    else:
        rows = [summarize(detail) for detail in entries]
        writer = csv.DictWriter(
            sys.stdout, fieldnames=list(rows[0]), lineterminator="\n"
        )
        writer.writeheader()
        writer.writerows(rows)


if __name__ == "__main__":
    main()
