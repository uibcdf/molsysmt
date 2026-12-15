"""Bond conventions shared by the MDTraj and OpenMM topology objects."""

import pandas as pd

from molsysmt._private.smonitor import NotCompatibleConversionError


def _dative_mask(bonds):
    """Identify declared dative bonds without interpreting an unknown type."""
    if "bond_type" not in bonds:
        return None
    mask = bonds["bond_type"].eq("dative").fillna(False)
    return mask if mask.any() else None


def projected_bonds(bonds):
    """Keep only representable edges of an already selected native state."""
    from molsysmt._recorda import captures_outputs, record_conversion_result

    mask = _dative_mask(bonds)
    if mask is not None:
        if captures_outputs():
            record_conversion_result(
                "engine_bond_projection", n_omitted_dative=int(mask.sum())
            )
        bonds = bonds.loc[~mask]
    return bonds.itertuples(index=False)


def engine_bond(bond, provider, *, target):
    """Translate categorical bonds without rounding fractional values to integers."""
    raw_order = getattr(bond, "bond_order", None)
    order = None if pd.isna(raw_order) else int(raw_order)
    if target == "mdtraj.Topology" and order is not None and order not in (1, 2, 3):
        raise NotCompatibleConversionError(
            "molsysmt.MolSys",
            target,
            {"bond_order"},
            caller=engine_bond,
            message=f"MDTraj supports integer bond orders 1 to 3. Cannot represent order {order}.",
        )

    aromatic = getattr(bond, "is_aromatic", None)
    if pd.notna(aromatic) and aromatic:
        return provider.Aromatic, order
    # MOL2 stores explicit am without an integer order and with a negative
    # aromatic flag. A numerical fractional order alone is not an amide label.
    fraction = getattr(bond, "fractional_bond_order", None)
    if (
        order is None
        and pd.notna(fraction)
        and fraction == 1.25
        and pd.notna(aromatic)
        and not aromatic
        and str(getattr(bond, "evidence", None)) == "explicit"
        and str(getattr(bond, "bond_type", None)) == "covalent"
    ):
        return provider.Amide, None
    return {1: provider.Single, 2: provider.Double, 3: provider.Triple}.get(
        order
    ), order


def aromatic_label(label):
    """Use the same explicit provider label for direct reads and native import."""
    return str(label).lower() == "aromatic"


def native_bond_fields(bonds):
    """Read order and type separately, preserving the provider's named amides."""
    names = [str(getattr(bond, "type", None)).lower() for bond in bonds]
    fields = dict(
        bond_order=[
            pd.NA if getattr(bond, "order", None) is None else int(bond.order)
            for bond in bonds
        ],
        bond_type=["covalent"] * len(bonds),
        is_aromatic=[aromatic_label(name) for name in names],
        evidence=["explicit"] * len(bonds),
    )
    if "amide" in names:
        fields["fractional_bond_order"] = [
            1.25 if name == "amide" else pd.NA for name in names
        ]
    return fields
