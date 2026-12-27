from molsysmt._private.argdigest import arg_digest


@arg_digest(form="biopython.PDBStructure")
def has_attribute(
    molecular_system, attribute, include_none=False, skip_digestion=False
):
    """
    Checking if form biopython.PDBStructure supports a specific attribute.


    Parameters
    ----------
    molecular_system : molecular system
        Molecular system in any supported MolSysMT format.
    attribute : str
        Canonical attribute to inspect on the selected Bio.PDB children.
    include_none : bool, default=False
        Include supported fields even when the observations are all missing.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    bool
        Whether the requested field is available.


    .. versionadded:: 1.0.0
    """

    from .attributes import attributes

    if not attributes.get(attribute, False) or include_none:
        return attributes.get(attribute, False)
    if attribute == "atom_id":
        from ._models import first_model

        return any(
            atom.serial_number is not None
            for atom in first_model(molecular_system).get_atoms()
        )
    if attribute in {"occupancy", "b_factor"}:
        import numpy as np

        field = "occupancy" if attribute == "occupancy" else "bfactor"
        return any(
            value is not None and not np.isnan(value)
            for atom in molecular_system.get_atoms()
            for value in (getattr(atom, field),)
        )
    return True
