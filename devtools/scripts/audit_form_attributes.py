"""Inventory single-field query paths and candidate gaps for every registered form.

Use --form openmm.Simulation for attribute and element detail. An unadvertised
getter is a review candidate. It can be a stub or have a narrower contract.
The graph alone cannot confirm any value on an actual object.
"""

import argparse
import ast
import csv
import inspect
import json
import sys
import textwrap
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


def main():
    from molsysmt.attribute import attributes
    from molsysmt.form import _dict_modules

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--form", action="append", choices=sorted(_dict_modules))
    parser.add_argument(
        "--json", action="store_true", help="Show every element and route."
    )
    parser.add_argument(
        "--access",
        action="store_true",
        help="List conversion targets, read routes, setter candidates and iterator factories. No molecular data are executed.",
    )
    args = parser.parse_args()
    forms = args.form or sorted(_dict_modules)
    if args.access:
        from molsysmt import configure

        with configure.context(show_all_capabilities=True):
            inventory = [
                describe_access(form, _dict_modules, attributes) for form in forms
            ]
        print(json.dumps({"scope": "static_candidates", "forms": inventory}, indent=2))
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
