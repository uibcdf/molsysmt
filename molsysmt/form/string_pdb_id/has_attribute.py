from molsysmt._private.argdigest import arg_digest


@arg_digest(form="string:pdb_id")
def has_attribute(
    molecular_system, attribute, include_none=False, skip_digestion=False
):
    """
    Checking if form string:pdb_id supports a specific attribute.


    Parameters
    ----------
    molecular_system : molecular system
        Molecular system in any supported MolSysMT format.
    attribute : object
        Canonical attribute name.
    include_none : object, default=False
        Check declared support without downloading the deposition.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    bool
        True if condition is satisfied, False otherwise.


    .. versionadded:: 1.0.0
    """

    from .attributes import attributes

    if include_none or not attributes.get(attribute):
        return attributes.get(attribute, False)
    if attribute in {"time", "velocities", "partial_charge"}:
        return False

    from ._entry import container, native

    if attribute in {
        "n_structures",
        "structure_id",
        "structure_index",
        "bioassembly",
        "n_bioassemblies",
    } or attribute.startswith("box"):
        from ..mmcif_PdbxContainers_DataContainer.has_attribute import (
            has_attribute as assigned,
        )

        return assigned(container(molecular_system), attribute, skip_digestion=True)

    from ..molsysmt_MolSys.has_attribute import has_attribute as assigned

    return assigned(native(molecular_system), attribute, skip_digestion=True)
