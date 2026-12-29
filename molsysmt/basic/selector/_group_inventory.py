"""Evaluate known native group hierarchy without manufacturing an atomic view."""

import io
import tokenize

import numpy as np

from molsysmt._private.smonitor import StructuralInconsistencyError

from ._query_rows import query_rows as filter_rows


def _sequence_positions(item, form, selection, element):
    """Evaluate group expressions on the original letters without guessing a polymer."""
    import pandas as pd

    from molsysmt._private.smonitor import NotWithThisFormError
    from molsysmt.basic import get

    if element != "group":
        raise NotWithThisFormError(form=form, requested_attribute=f"{element}_index")
    length = get(item, n_groups=True)
    if length is None:
        raise NotWithThisFormError(form=form, requested_attribute="n_groups")
    rows = pd.DataFrame({"group_index": range(length)})
    if "group_name" in selection:
        names = get(item, element="group", group_name=True)
        if names is None:
            raise NotWithThisFormError(form=form, requested_attribute="group_name")
        rows["group_name"] = names
    return filter_rows(rows, selection).index.to_list()


def select_inventory(molecular_system, selection, element):
    from molsysmt._private.h5msm import query_inventory_candidates
    from molsysmt.native import MolSys, Topology
    from molsysmt.native._chain_groups import uses_declared_hierarchy
    from molsysmt.native._group_hierarchy import query_rows

    # The query dispatcher wraps a single provider for attribute resolution.
    if isinstance(molecular_system, (tuple, list)) and len(molecular_system) == 1:
        molecular_system = molecular_system[0]
    candidates, file_context = query_inventory_candidates(molecular_system)
    topologies = [
        item.topology if isinstance(item, MolSys) else item
        for item in candidates
        if isinstance(item, (MolSys, Topology))
    ]
    if file_context and topologies:
        topology = topologies[-1]
    elif len(topologies) != 1:
        from molsysmt._private.sequence_conversion import SEQUENCE_FILES
        from molsysmt.basic import convert, get, get_form, has_attribute

        if has_attribute(molecular_system, "n_atoms", include_none=True):
            count = get(molecular_system, n_atoms=True)
            if count is not None and count > 0:
                return None
        form = get_form(molecular_system)
        if form in ("biopython.Seq", "biopython.SeqRecord"):
            return _sequence_positions(molecular_system, form, selection, element)
        if isinstance(form, str) and form in SEQUENCE_FILES:
            from molsysmt.form._sequence_records import source_hierarchy

            topology = source_hierarchy(molecular_system, form.split(":")[1])
        else:
            topology = convert(molecular_system, to_form="molsysmt.Topology")
    else:
        topology = topologies[0]
    if not uses_declared_hierarchy(topology):
        return None
    tokens = list(tokenize.generate_tokens(io.StringIO(selection).readline))
    names = [
        token.string
        for index, token in enumerate(tokens)
        if token.type == tokenize.NAME
        and not (index and tokens[index - 1].string == "@")
    ]
    atomic_query = any(
        name.startswith(("atom_", "component_", "bond_"))
        or name in ("within", "bonded")
        for name in names
    )
    if atomic_query:
        if topology.n_atoms:
            return None
        raise StructuralInconsistencyError(
            reason="This selection needs an atomic inventory; only group hierarchy is represented."
        )
    from molsysmt.configure import selection_shortcuts

    expression = selection
    lines = selection.splitlines(keepends=True)
    offsets = np.concatenate(([0], np.cumsum([len(line) for line in lines])))
    shortcuts = selection_shortcuts["MolSysMT"]
    replacements = []
    for index, token in enumerate(tokens):
        if token.type != tokenize.NAME or token.string not in shortcuts:
            continue
        if index and tokens[index - 1].string == "@":
            continue
        start = int(offsets[token.start[0] - 1]) + token.start[1]
        end = int(offsets[token.end[0] - 1]) + token.end[1]
        replacements.append((start, end, "(" + shortcuts[token.string] + ")"))
    for start, end, expanded in reversed(replacements):
        expression = expression[:start] + expanded + expression[end:]
    selected = filter_rows(query_rows(topology), expression)
    return np.unique(selected[f"{element}_index"].dropna().astype(np.int64)).tolist()
