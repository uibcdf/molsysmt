from molsysmt._private.smonitor import NotImplementedMethodError


def select(molecular_system, selection="all", structure_indices="all"):

    from molsysmt.basic import convert, get_form

    form_in = get_form(molecular_system)

    if form_in == "mdtraj.Topology":
        tmp_item = molecular_system
    else:
        tmp_item = convert(molecular_system, to_form="mdtraj.Topology")

    atom_indices = tmp_item.select(selection).tolist()

    return atom_indices


def indices_to_selection(molecular_system, indices, element="atom"):

    keywords = {"atom": "index", "group": "resid", "chain": "chainid"}
    if element not in keywords:
        raise NotImplementedMethodError(
            caller="molsysmt.basic.selector.mdtraj.indices_to_selection"
        )

    if len(indices) == 0:
        return "index < 0"
    return keywords[element] + " " + " ".join(map(str, indices))
