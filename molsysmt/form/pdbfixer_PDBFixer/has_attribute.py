from molsysmt._private.argdigest import arg_digest
from molsysmt.form._engine_bonds import ANNOTATIONS, has_annotation


@arg_digest(form="pdbfixer.PDBFixer")
def has_attribute(
    molecular_system, attribute, include_none=False, skip_digestion=False
):
    """
    Checking if form pdbfixer.PDBFixer supports a specific attribute.


    Parameters
    ----------
    molecular_system : molecular system
        Molecular system in any supported MolSysMT format.
    attribute : str
        Catalog attribute to check against this object.
    include_none : bool, default=False
        Return form support even for fields absent from this object.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    bool
        True if condition is satisfied, False otherwise.


    .. versionadded:: 1.0.0
    """

    from . import attributes

    if include_none or not attributes[attribute]:
        return attributes[attribute]
    if attribute in ANNOTATIONS:
        return has_annotation(molecular_system.topology, attribute)
    if attribute == "structure_id":
        return False
    if attribute == "time":
        return False
    if attribute == "coordinates":
        return molecular_system.positions is not None
    if attribute == "box" or attribute.startswith("box_"):
        return molecular_system.topology.getPeriodicBoxVectors() is not None
    return True
