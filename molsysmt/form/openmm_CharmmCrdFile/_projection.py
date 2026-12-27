"""Account for the fields of an OpenMM coordinate card on native import."""

_RETAINED = frozenset(
    {"natom", "atomno", "attype", "resno", "resname", "segid", "positions"}
)


def omitted_fields(item):
    """Identify every populated provider field outside the native projection."""
    for name, value in vars(item).items():
        if name in _RETAINED or value is None:
            continue
        if name == "title":
            if len(value):
                yield name, "Native MolSys omits the CHARMM card title lines."
        elif name == "weighting":
            if len(value):
                yield name, "CHARMM per-atom weights have no native assignment field."
        else:
            yield name, f"MolSys omits the additional CHARMM reader property {name!r}."
