from molsysmt._private.argdigest import arg_digest


@arg_digest(form="mmcif.PdbxContainers.DataContainer")
def has_attribute(
    molecular_system, attribute, include_none=False, skip_digestion=False
):
    """
    Checking if form mmcif.PdbxContainers.DataContainer supports a specific attribute.


    Parameters
    ----------
    molecular_system : molecular system
        Molecular system in any supported MolSysMT format.
    attribute : str
        Canonical attribute name.
    include_none : bool, default=False
        Include declared fields even when this container has no assigned values.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    bool
        True if condition is satisfied, False otherwise.


    .. versionadded:: 1.0.0
    """

    from .attributes import attributes

    if include_none or not attributes.get(attribute, False):
        return attributes.get(attribute, False)
    if attribute in {"time", "velocities"}:
        return False
    if attribute.startswith("box"):
        from ._structure_metadata import read_cell

        return read_cell(molecular_system) is not None
    if attribute in {"bioassembly", "n_bioassemblies"}:
        return molecular_system.exists(
            "pdbx_struct_oper_list"
        ) and molecular_system.exists("pdbx_struct_assembly_gen")
    if not molecular_system.exists("atom_site"):
        return False
    if attribute == "structure_id":
        from ._model_axis import model_axis

        _, labels = model_axis(molecular_system)
        return any(label is not None for label in labels.values())
    if attribute in {
        "n_structures",
        "structure_index",
        "n_atoms",
        "atom_index",
        "coordinates",
    }:
        return True
    if attribute.startswith("n_"):
        return True

    # Null cells, alternate sites and inferred edges require the same model
    # reduction as get(). A column name alone does not prove assignment.
    from molsysmt.form.molsysmt_MolSys.has_attribute import has_attribute as native_has

    from ._model_axis import require_shared_inventory
    from .to_molsysmt_MolSys import _project_molsys

    native = require_shared_inventory(
        _project_molsys(
            molecular_system, "all", "all", get_missing_bonds=True, inspection=True
        )
    )
    return native_has(native, attribute, skip_digestion=True)
