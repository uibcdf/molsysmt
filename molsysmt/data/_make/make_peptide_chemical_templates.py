"""Curating native residue fragments from a pinned Meeko data snapshot.

RDKit is used only during offline curation. Port-associated implicit hydrogens
represent missing external bonds and are not retained as residue H counts.
The runtime assembler consumes the resulting plain chemical graph records.
"""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
from pathlib import Path

SOURCE_SHA256 = "535dc75a2cc5db579a3114090c9ab1273892c556cb7cc1a850ce2c4cd57c7cde"
SOURCE_COMMIT = "1eac18bd6d1111f35f9f1abaa8af502c2668d054"
ROOT = Path(__file__).resolve().parent
SOURCE = ROOT / "peptide_templates/meeko_residue_chem_templates.json.gz"
OUTPUT = ROOT.parent / "databases/peptide_templates/residue_fragments.json"
EXTENSIONS = OUTPUT.with_name("terminal_fragments.json")
VARIANTS = (
    "ALA",
    "ARG",
    "ASN",
    "ASP",
    "ASH",
    "CYS",
    "CYX",
    "CYX-",
    "GLN",
    "GLU",
    "GLH",
    "GLY",
    "HID",
    "HIE",
    "HIP",
    "ILE",
    "LEU",
    "LYS",
    "LYN",
    "MET",
    "PHE",
    "PRO",
    "SER",
    "THR",
    "TRP",
    "TYR",
    "VAL",
)
PORTS = {"N-term": "peptide_N", "C-term": "peptide_C", "dissulfide": "disulfide_S"}
# Exact names in the MolSysMT terminal catalogue, including both native placers.
CAP_NAMES = {
    "ACE": {"H1": "HH31", "H2": "HH32", "H3": "HH33"},
    "NME": {"CH3": "C", "HH31": "H1", "HH32": "H2", "HH33": "H3"},
    "NHE": {"HN1": "H1", "HN2": "H2"},
}


def curate(*, extensions=False):
    """Extract explicit heavy graphs, H inventories and declared link ports."""
    from rdkit import Chem, rdBase

    raw = gzip.decompress(SOURCE.read_bytes())
    if hashlib.sha256(raw).hexdigest() != SOURCE_SHA256:
        raise ValueError("The pinned Meeko source snapshot changed.")
    source = json.loads(raw)["residue_templates"]
    params = Chem.SmilesParserParams()
    params.removeHs = False
    records = {}
    hydrogens = {}
    for name in (*VARIANTS, *CAP_NAMES) if extensions else VARIANTS:
        entry = source[name]
        mol = Chem.MolFromSmiles(entry["smiles"], params)
        aliases = CAP_NAMES.get(name, {})
        names = [aliases.get(atom, atom) for atom in entry["atom_name"]]
        if (
            mol is None
            or len(names) != mol.GetNumAtoms()
            or len(set(names)) != len(names)
        ):
            raise ValueError(f"Invalid explicit atom inventory: {name}")
        ports = {
            int(index): PORTS[label] for index, label in entry["link_labels"].items()
        }
        virtual = {
            atom.GetIdx(): atom.GetTotalNumHs()
            for atom in mol.GetAtoms()
            if atom.GetTotalNumHs()
        }
        if set(virtual) != set(ports) or any(count != 1 for count in virtual.values()):
            raise ValueError(f"Unaccounted virtual hydrogens/ports: {name}")
        expected = {"peptide_N", "peptide_C"}
        if name in CAP_NAMES:
            expected = {"peptide_C"} if name == "ACE" else {"peptide_N"}
        if {p for p in ports.values() if p.startswith("peptide_")} != expected:
            raise ValueError(f"Unexpected peptide ports: {name}")
        atoms = []
        attached = {}
        for atom in mol.GetAtoms():
            if atom.GetAtomicNum() == 1:
                if (
                    atom.GetDegree() != 1
                    or atom.GetFormalCharge()
                    or atom.GetIsotope()
                    or atom.GetBonds()[0].GetBondTypeAsDouble() != 1
                ):
                    raise ValueError(f"Invalid indexed hydrogen: {name}")
                parent = names[atom.GetNeighbors()[0].GetIdx()]
                attached.setdefault(parent, []).append(names[atom.GetIdx()])
                continue
            atoms.append(
                dict(
                    name=names[atom.GetIdx()],
                    element=atom.GetSymbol(),
                    formal_charge=atom.GetFormalCharge(),
                    is_aromatic=atom.GetIsAromatic(),
                    hydrogen_count=sum(
                        neighbor.GetAtomicNum() == 1 for neighbor in atom.GetNeighbors()
                    ),
                )
            )
        bonds = []
        for bond in mol.GetBonds():
            a, b = bond.GetBeginAtom(), bond.GetEndAtom()
            if a.GetAtomicNum() == 1 or b.GetAtomicNum() == 1:
                continue
            aromatic = bond.GetIsAromatic()
            bonds.append(
                dict(
                    atom_names=[names[a.GetIdx()], names[b.GetIdx()]],
                    bond_order=None if aromatic else int(bond.GetBondTypeAsDouble()),
                    fractional_bond_order=1.5 if aromatic else None,
                    is_aromatic=aromatic,
                    is_conjugated=bond.GetIsConjugated(),
                )
            )
        # CYM is an explicit public state name, not automatic CYS alias resolution.
        public_name = "CYM" if name == "CYX-" else name
        hydrogens[public_name] = attached
        records[public_name] = dict(
            upstream_variant=name,
            atoms=atoms,
            bonds=bonds,
            ports={role: names[index] for index, role in ports.items()},
        )
        if name in CAP_NAMES:
            records[name].update(source_atom_names=entry["atom_name"], atom_names=names)
    if extensions:
        base = json.loads(OUTPUT.read_bytes())
        caps = {name: records.pop(name) for name in CAP_NAMES}
        if base["residues"] != records or base["source"]["sha256"] != SOURCE_SHA256:
            raise ValueError(
                "Hydrogen parent assignments require the same curated heavy fragments."
            )
        return dict(
            schema="molsysmt.peptide_terminal_fragments@1",
            units=base["units"],
            source_sha256=SOURCE_SHA256,
            curation=dict(
                script=base["curation"]["script"], rdkit_version=rdBase.rdkitVersion
            ),
            caps=caps,
            hydrogen_names=hydrogens,
        )
    return dict(
        schema="molsysmt.peptide_fragments@1",
        version="1",
        units={"formal_charge": "elementary_charge"},
        source=dict(
            title="Meeko residue chemical template data",
            commit=SOURCE_COMMIT,
            url=f"https://github.com/forlilab/Meeko/blob/{SOURCE_COMMIT}/meeko/data/residue_chem_templates.json",
            sha256=SOURCE_SHA256,
            license="LGPL-2.1",
        ),
        curation=dict(
            script="molsysmt/data/_make/make_peptide_chemical_templates.py",
            rdkit_version=rdBase.rdkitVersion,
            hydrogen_policy="stored_counts",
            stereochemistry="unspecified",
            rule_version=1,
        ),
        residues=records,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--extensions",
        action="store_true",
        help="Generate only caps and indexed H names.",
    )
    extensions = parser.parse_args().extensions
    path = EXTENSIONS if extensions else OUTPUT
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(curate(extensions=extensions), indent=2) + "\n", encoding="utf-8"
    )
    print(f"Wrote {path}")


if __name__ == "__main__":
    main()
