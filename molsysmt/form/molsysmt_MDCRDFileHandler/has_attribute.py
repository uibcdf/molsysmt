from molsysmt._private.argdigest import arg_digest


@arg_digest(form="molsysmt.MDCRDFileHandler")
def has_attribute(
    molecular_system, attribute, include_none=False, skip_digestion=False
):
    """Checking the requested field against the supplied AMBER layout."""
    from .attributes import attributes

    return attributes.get(attribute, False) and (
        include_none
        or attribute != "box"
        or molecular_system.box_shape == "orthorhombic"
    )
