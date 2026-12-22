syntax_capabilities = {
    "MolSysMT": {
        "select": True,
        "to_syntax": True,
        "scope": "Any supported form; output addresses the selected element axis",
    },
    "MDTraj": {
        "select": True,
        "to_syntax": True,
        "scope": "Inputs convertible to mdtraj.Topology; atom, group and chain output",
    },
    "MDAnalysis": {
        "select": True,
        "to_syntax": True,
        "scope": "Inputs convertible to MDAnalysis.Universe; atom, group and chain output",
    },
    "VMD": {
        "select": True,
        "to_syntax": True,
        "scope": "Atom-index lists and ranges, exact names and Boolean expressions; atom, group and chain output",
    },
}

selection_syntaxes = tuple(
    name for name, capabilities in syntax_capabilities.items() if capabilities["select"]
)
translation_syntaxes = tuple(
    name
    for name, capabilities in syntax_capabilities.items()
    if capabilities["to_syntax"]
)

# Backward-compatible introspection union. Direction-specific validation uses the two
# collections above so accepting a syntax never promises an unavailable direction.
syntaxes = tuple(syntax_capabilities)
lowercase_syntaxes = {name.lower(): name for name in syntaxes}
lowercase_selection_syntaxes = {name.lower(): name for name in selection_syntaxes}
lowercase_translation_syntaxes = {name.lower(): name for name in translation_syntaxes}
