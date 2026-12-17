"""Converting native molecular systems to chemistry-aware RDKit molecules."""

import re

import numpy as np
import pandas as pd
from depdigest import dep_digest

from molsysmt._private.argdigest import arg_digest


def _element_symbol(atom_type, atom_name, periodic_table):
    """Resolve an RDKit element symbol without silently inventing carbon."""

    candidates = []
    for value in (atom_type, atom_name):
        if value is None or pd.isna(value):
            continue
        token = str(value).strip().split(".", maxsplit=1)[0]
        match = re.match(r"([A-Za-z]{1,2})", token)
        if match:
            text = match.group(1)
            candidates.extend((text.capitalize(), text[0].upper()))
    for candidate in candidates:
        if periodic_table.GetAtomicNumber(candidate) > 0:
            return candidate
    return None


def _optional_atom_values(chemical_states, name):
    if (
        chemical_states is not None
        and chemical_states._has_chemical_state_atom_attribute(name, include_none=True)
    ):
        return chemical_states._get_chemical_state_atom_attribute(name)
    return None


def _has_value(value):
    """Return whether a scalar optional-table value is present."""

    missing = pd.isna(value)
    return isinstance(missing, (bool, np.bool_)) and not bool(missing)


def _matches(value, expected):
    """Compare an optional-table scalar without coercing ``pd.NA`` to bool."""

    return _has_value(value) and bool(value == expected)


@arg_digest(form="molsysmt.MolSys")
@dep_digest("rdkit")
def to_rdkit_Mol(
    item,
    atom_indices="all",
    structure_indices="all",
    skip_digestion=False,
):
    """
    Converting from molsysmt.MolSys to rdkit.Mol.


    Parameters
    ----------
    item : molecular system
        Argument item.
    atom_indices : int, list, tuple, or numpy.ndarray, default='all'
        Unique atom positions in the desired RDKit order.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Structure indices (0-based) to include or process.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    Returns
    -------
    rdkit.Mol
        Resulting object in rdkit.Mol form.

    Notes
    -----
    Declared prohibitions of implicit hydrogens are retained after sanitation,
    including aromatic NH atoms whose RDKit Kekule conversion resets that flag.
    If sanitation infers forbidden implicit hydrogens or changes an explicitly
    declared radical electron count, conversion raises NotCompatibleConversionError.
    For example, cutting a covalent bond can produce an open fragment whose
    endpoints are interpreted as radicals by RDKit. Charges, stored hydrogen counts
    and aromaticity are not replaced to accommodate sanitation. A later external
    RDKit sanitation can reinterpret the returned molecule.

    A fractional bond order alongside an integer order, or distinct from
    the RDKit graph order, uses the OpenFF double property
    ``fractional_bond_order``. The formal bond type stays independent.

    .. versionadded:: 1.0.0
    """

    from rdkit import Chem

    from molsysmt._private.smonitor import NotCompatibleConversionError
    from molsysmt._private.variables import is_all
    from molsysmt.form.molsysmt_MolSys.extract import extract
    from molsysmt.form.rdkit_Mol._annotations import record_molecule

    source = extract(
        item,
        atom_indices=atom_indices,
        structure_indices=structure_indices,
        skip_digestion=True,
    )
    topology = source.topology
    chemical_states = source.chemical_states
    if chemical_states is None:
        raise NotCompatibleConversionError(
            "molsysmt.MolSys",
            "rdkit.Mol",
            {"chemical_state"},
            caller="molsysmt.form.molsysmt_MolSys.to_rdkit_Mol",
            message="RDKit chemical export requires an explicit ChemicalStates domain.",
        )
    periodic_table = Chem.GetPeriodicTable()

    formal_charge = _optional_atom_values(chemical_states, "formal_charge")
    aromatic = _optional_atom_values(chemical_states, "is_aromatic")
    radicals = _optional_atom_values(chemical_states, "n_unpaired_electrons")
    allows_implicit = _optional_atom_values(
        chemical_states, "allows_implicit_hydrogens"
    )
    explicit_hydrogens = _optional_atom_values(chemical_states, "n_explicit_hydrogens")
    stereochemistry = _optional_atom_values(chemical_states, "stereochemistry")

    editable = Chem.RWMol()
    for atom_index, row in topology.atoms.iterrows():
        symbol = _element_symbol(row["atom_type"], row["atom_name"], periodic_table)
        if symbol is None:
            raise NotCompatibleConversionError(
                "molsysmt.MolSys",
                "rdkit.Mol",
                {"atom_type"},
                caller="molsysmt.form.molsysmt_MolSys.to_rdkit_Mol",
                message=(
                    f"Atom {atom_index} has no atom_type or atom_name from which "
                    "an element can be resolved safely."
                ),
            )
        atom = Chem.Atom(symbol)
        atom.SetProp("_MolSysMTAtomID", str(row["atom_id"]))
        if not pd.isna(row["atom_name"]):
            atom.SetProp("_MolSysMTAtomName", str(row["atom_name"]))
        isotope = row.get("isotope", pd.NA)
        if not pd.isna(isotope):
            atom.SetIsotope(int(isotope))
        if formal_charge is not None and not pd.isna(formal_charge.iloc[atom_index]):
            atom.SetFormalCharge(int(formal_charge.iloc[atom_index]))
        if radicals is not None and not pd.isna(radicals.iloc[atom_index]):
            atom.SetNumRadicalElectrons(int(radicals.iloc[atom_index]))
        if allows_implicit is not None and not pd.isna(
            allows_implicit.iloc[atom_index]
        ):
            atom.SetNoImplicit(not bool(allows_implicit.iloc[atom_index]))
        if aromatic is not None and not pd.isna(aromatic.iloc[atom_index]):
            atom.SetIsAromatic(bool(aromatic.iloc[atom_index]))
        if explicit_hydrogens is not None and not pd.isna(
            explicit_hydrogens.iloc[atom_index]
        ):
            atom.SetNumExplicitHs(int(explicit_hydrogens.iloc[atom_index]))
        editable.AddAtom(atom)

    bond_type_by_order = {
        0: Chem.BondType.ZERO,
        1: Chem.BondType.SINGLE,
        2: Chem.BondType.DOUBLE,
        3: Chem.BondType.TRIPLE,
        4: Chem.BondType.QUADRUPLE,
        5: Chem.BondType.QUINTUPLE,
        6: Chem.BondType.HEXTUPLE,
    }
    fractional_bond_type = {
        1.5: Chem.BondType.ONEANDAHALF,
        2.5: Chem.BondType.TWOANDAHALF,
        3.5: Chem.BondType.THREEANDAHALF,
        4.5: Chem.BondType.FOURANDAHALF,
        5.5: Chem.BondType.FIVEANDAHALF,
    }
    bond_rows = []
    for _, row in chemical_states._resolve_chemical_state().bonds.iterrows():
        atom1 = int(row["atom1_index"])
        atom2 = int(row["atom2_index"])
        relationship = row.get("bond_type", pd.NA)
        if _matches(relationship, "dative"):
            donor = row.get("donor_atom_index", pd.NA)
            acceptor = row.get("acceptor_atom_index", pd.NA)
            if not pd.isna(donor) and not pd.isna(acceptor):
                atom1, atom2 = int(donor), int(acceptor)
            rdkit_bond_type = Chem.BondType.DATIVE
        elif _matches(row.get("is_aromatic", pd.NA), True):
            rdkit_bond_type = Chem.BondType.AROMATIC
        elif not pd.isna(row.get("bond_order", pd.NA)):
            rdkit_bond_type = bond_type_by_order.get(
                int(row["bond_order"]), Chem.BondType.UNSPECIFIED
            )
        elif not pd.isna(row.get("fractional_bond_order", pd.NA)):
            rdkit_bond_type = fractional_bond_type.get(
                float(row["fractional_bond_order"]), Chem.BondType.UNSPECIFIED
            )
        else:
            rdkit_bond_type = Chem.BondType.UNSPECIFIED
        editable.AddBond(atom1, atom2, rdkit_bond_type)
        bond_rows.append((atom1, atom2, row))

    molecule = editable.GetMol()
    try:
        Chem.SanitizeMol(molecule)
    except Exception as error:
        raise NotCompatibleConversionError(
            "molsysmt.MolSys",
            "rdkit.Mol",
            {"chemical_state"},
            caller="molsysmt.form.molsysmt_MolSys.to_rdkit_Mol",
            message=f"RDKit could not sanitize the converted chemical graph: {error}",
        ) from error

    if radicals is not None:
        for atom_index, declared in enumerate(radicals):
            if pd.isna(declared):
                continue
            perceived = molecule.GetAtomWithIdx(atom_index).GetNumRadicalElectrons()
            if perceived != int(declared):
                raise NotCompatibleConversionError(
                    "molsysmt.MolSys",
                    "rdkit.Mol",
                    {"n_unpaired_electrons"},
                    caller="molsysmt.form.molsysmt_MolSys.to_rdkit_Mol",
                    message=(
                        f"RDKit changed the declared radical electrons on atom "
                        f"{atom_index} from {int(declared)} to {perceived}."
                    ),
                )

    # Kekulization temporarily permits implicit H on neutral aromatic NH atoms.
    # Restore a declared prohibition only after sanitation retained zero implicit H;
    # never erase newly inferred H to make a fixed-state input appear compatible.
    if allows_implicit is not None:
        for atom_index, atom in enumerate(molecule.GetAtoms()):
            declared = allows_implicit.iloc[atom_index]
            if not pd.isna(declared) and not bool(declared):
                if atom.GetNumImplicitHs() != 0:
                    raise NotCompatibleConversionError(
                        "molsysmt.MolSys",
                        "rdkit.Mol",
                        {"chemical_state"},
                        caller="molsysmt.form.molsysmt_MolSys.to_rdkit_Mol",
                        message=f"RDKit introduced implicit hydrogens forbidden on atom {atom_index}.",
                    )
                atom.SetNoImplicit(True)

    for atom1, atom2, row in bond_rows:
        bond = molecule.GetBondBetweenAtoms(atom1, atom2)
        if bond is None:
            continue
        fractional = row.get("fractional_bond_order", pd.NA)
        # An aromatic RDKit graph alone supplies 1.5 on readback. Do not
        # turn that encoding into a separately calculated OpenFF order.
        if _has_value(fractional) and (
            _has_value(row.get("bond_order", pd.NA))
            or fractional != bond.GetBondTypeAsDouble()
        ):
            bond.SetDoubleProp("fractional_bond_order", float(fractional))
        is_conjugated = row.get("is_conjugated", pd.NA)
        if not pd.isna(is_conjugated):
            bond.SetIsConjugated(bool(is_conjugated))
        stereo = row.get("stereochemistry", pd.NA)
        stereo_atom1 = row.get("stereo_atom1_index", pd.NA)
        stereo_atom2 = row.get("stereo_atom2_index", pd.NA)
        stereo_map = {
            "E": Chem.BondStereo.STEREOE,
            "Z": Chem.BondStereo.STEREOZ,
            "cis": Chem.BondStereo.STEREOCIS,
            "trans": Chem.BondStereo.STEREOTRANS,
        }
        if (
            _has_value(stereo)
            and stereo in stereo_map
            and not pd.isna(stereo_atom1)
            and not pd.isna(stereo_atom2)
        ):
            bond.SetStereoAtoms(int(stereo_atom1), int(stereo_atom2))
            bond.SetStereo(stereo_map[stereo])

    from molsysmt._private.stereochemistry import apply_atom_labels, assign_cip

    if stereochemistry is not None:
        apply_atom_labels(
            molecule,
            [value if isinstance(value, str) else None for value in stereochemistry],
        )
    else:
        assign_cip(molecule)

    mechanics = source.molecular_mechanics
    partial_charge = None if mechanics is None else mechanics.partial_charge
    if partial_charge is not None:
        for atom, charge in zip(molecule.GetAtoms(), partial_charge):
            if not pd.isna(charge):
                atom.SetDoubleProp("_MolSysMTPartialCharge", float(charge))

    if source.structures is not None and source.structures.coordinates is not None:
        from molsysmt import pyunitwizard as puw

        coordinates = np.asarray(
            puw.get_value(source.structures.coordinates, to_unit="angstrom"),
            dtype=np.float64,
        )
        structure_ids = source.structures.structure_id
        for structure_index, positions in enumerate(coordinates):
            conformer = Chem.Conformer(molecule.GetNumAtoms())
            conformer.SetPositions(positions)
            if structure_ids is not None:
                try:
                    conformer.SetId(int(structure_ids[structure_index]))
                except (TypeError, ValueError):
                    conformer.SetProp(
                        "_MolSysMTStructureID", str(structure_ids[structure_index])
                    )
            molecule.AddConformer(conformer, assignId=False)

    assign_cip(molecule)
    Chem.SetDoubleBondNeighborDirections(molecule)

    # MolSys extracts in increasing source order. Only the RDKit result
    # needs the requested permutation, including all conformers and stereo.
    if not is_all(atom_indices):
        positions = np.asarray(atom_indices, dtype=np.int64)
        if np.any(positions[1:] < positions[:-1]):
            order = np.searchsorted(np.sort(positions), positions)
            molecule = Chem.RenumberAtoms(molecule, order.tolist())
    record_molecule(molecule, "molsysmt.MolSys", "_MolSysMTPartialCharge")
    return molecule
