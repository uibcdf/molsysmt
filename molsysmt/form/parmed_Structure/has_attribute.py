from molsysmt._private.argdigest import arg_digest


@arg_digest(form="parmed.Structure")
def has_attribute(
    molecular_system, attribute, include_none=False, skip_digestion=False
):
    """
    Checking if form parmed.Structure supports a specific attribute.


    Parameters
    ----------
    molecular_system : molecular system
        Molecular system in any supported MolSysMT format.
    attribute : object
        Argument attribute.
    include_none : object, default=False
        Argument include_none.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    bool
        True if condition is satisfied, False otherwise.


    .. versionadded:: 1.0.0
    """

    from . import attributes

    output = attributes[attribute]

    if output and not include_none:
        if attribute == "formal_charge":
            output = any(
                getattr(atom, "formal_charge", None) is not None
                for atom in molecular_system.atoms
            )
        elif attribute == "partial_charge":
            from ._mechanical import assigned_partial_charges

            output = any(
                value is not None
                for value in assigned_partial_charges(molecular_system)
            )
        elif attribute in {"component_name", "component_type"}:
            from ._read_native import read_native

            native = read_native(molecular_system, skip_digestion=True)
            output = any(
                value is not None
                for value in native.get(element="component", **{attribute: True})
            )
        elif attribute == "atom_ff_type":
            output = any(atom.type not in {None, ""} for atom in molecular_system.atoms)
        elif attribute == "atom_is_aromatic":
            output = any(
                getattr(atom, "aromatic", None) is not None
                for atom in molecular_system.atoms
            )
        elif attribute in {
            "bond_type",
            "bond_order",
            "fractional_bond_order",
            "bond_is_aromatic",
            "bond_evidence",
        }:
            from ._chemical_state import bond_table_from_structure

            column = {
                "bond_type": "bond_type",
                "bond_order": "bond_order",
                "fractional_bond_order": "fractional_bond_order",
                "bond_is_aromatic": "is_aromatic",
                "bond_evidence": "evidence",
            }[attribute]
            bond_table, _ = bond_table_from_structure(molecular_system)
            output = column in bond_table and bond_table[column].notna().any()
        elif attribute == "connectivity_completeness":
            output = hasattr(molecular_system, "bonds")
        elif attribute in {
            "coordinates",
            "structure_id",
            "structure_index",
            "n_structures",
            "b_factor",
        }:
            from .get_structural_attributes import _read_coordinates

            output = _read_coordinates(molecular_system) is not None
            if attribute != "coordinates":
                output = output or molecular_system.get_box("all") is not None
            if attribute == "b_factor":
                output = output and any(
                    float(atom.bfactor) != 0.0 for atom in molecular_system.atoms
                )
        elif attribute in {
            "box",
            "box_angles",
            "box_lengths",
            "box_shape",
            "box_volume",
        }:
            output = molecular_system.get_box("all") is not None

    return bool(output)
