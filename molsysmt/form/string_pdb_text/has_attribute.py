from molsysmt._private.argdigest import arg_digest


@arg_digest(form="string:pdb_text")
def has_attribute(
    molecular_system, attribute, include_none=False, skip_digestion=False
):
    """
    Checking if form string:pdb_text supports a specific attribute.


    Parameters
    ----------
    molecular_system : molecular system
        Molecular system in any supported MolSysMT format.
    attribute : str
        Catalog field to check on the PDB document.
    include_none : bool, default=False
        Return form support even for absent observations.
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
    if attribute == "box" or attribute.startswith("box_"):
        from io import StringIO

        from molsysmt._private.pdb_reader import has_pdb_cell

        with StringIO(molecular_system) as stream:
            return has_pdb_cell(stream)
    if attribute in {
        "occupancy",
        "b_factor",
        "alternate_location",
        "formal_charge",
        "bioassembly",
    }:
        from molsysmt._private.pdb_reader import pdb_reader

        with pdb_reader(molecular_system) as reader:
            if attribute == "bioassembly":
                return bool(reader.content.bioassemblies)
            models = reader.content.models
            if attribute == "formal_charge":
                models = models[:1]
            return any(
                (
                    bool(atom.alternate_location)
                    if attribute == "alternate_location"
                    else getattr(atom, attribute) is not None
                )
                for model in models
                for atom in model.atoms
            )
    return True
