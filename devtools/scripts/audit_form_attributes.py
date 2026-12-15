"""Inventory single-field query paths and candidate gaps for every registered form.

Use --form openmm.Simulation for attribute and element detail. An unadvertised
getter is a review candidate. It can be a stub or have a narrower contract.
The graph alone cannot confirm any value on an actual object.
"""

import argparse
import csv
import json
import sys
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


def main():
    from molsysmt.attribute import attributes
    from molsysmt.form import _dict_modules

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--form", action="append", choices=sorted(_dict_modules))
    parser.add_argument(
        "--json", action="store_true", help="Show every element and route."
    )
    args = parser.parse_args()
    forms = args.form or sorted(_dict_modules)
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
