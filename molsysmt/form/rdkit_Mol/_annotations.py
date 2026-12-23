"""Stored RDKit bond annotations and evidence for delivered molecules."""

from math import isfinite

from molsysmt._private.smonitor import StructuralInconsistencyError
from molsysmt._private.variables import is_all


def explicit_fractional_order(bond):
    """Read OpenFF's independent double property, leaving graph orders separate."""
    if not bond.HasProp("fractional_bond_order"):
        return None
    try:
        value = bond.GetDoubleProp("fractional_bond_order")
    except (TypeError, ValueError, RuntimeError) as error:
        raise StructuralInconsistencyError(
            reason="The RDKit fractional_bond_order property must be numeric"
        ) from error
    if not isfinite(value):
        raise StructuralInconsistencyError(
            reason="The RDKit fractional_bond_order property must be finite"
        )
    return value


def selected_isotopes(molecule, indices="all"):
    """Return positions of selected atoms with an explicit isotope."""
    retained = None if is_all(indices) else set(indices)
    return [
        atom.GetIdx()
        for atom in molecule.GetAtoms()
        if atom.GetIsotope() and (retained is None or atom.GetIdx() in retained)
    ]


def record_molecule(molecule, engine, charge_property):
    """Count delivered fields on the final atom and bond axes."""
    from molsysmt._recorda import captures_outputs, record_conversion_result

    if captures_outputs():
        n_charges = sum(atom.HasProp(charge_property) for atom in molecule.GetAtoms())
        record_conversion_result(
            "rdkit_molecule",
            engine=engine,
            n_atoms=molecule.GetNumAtoms(),
            n_conformers=molecule.GetNumConformers(),
            partial_charges=bool(n_charges),
            n_assigned_charges=n_charges,
            n_mapped_atoms=sum(
                bool(atom.GetAtomMapNum()) for atom in molecule.GetAtoms()
            ),
            n_fractional_bond_orders=sum(
                bond.HasProp("fractional_bond_order") for bond in molecule.GetBonds()
            ),
        )
