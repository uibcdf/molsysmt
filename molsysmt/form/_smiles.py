"""Share SMILES record boundaries, atom numbering and isotope checks."""

import re

from depdigest import dep_digest

from molsysmt._private.query_readers import read_input
from molsysmt._private.variables import is_all

GRAPH_FIELDS = (
    "isotope",
    "atom_is_aromatic",
    "n_unpaired_electrons",
    "n_implicit_hydrogens",
    "n_explicit_hydrogens",
    "allows_implicit_hydrogens",
    "atom_stereochemistry",
    "bond_is_aromatic",
    "bond_is_conjugated",
    "bond_stereochemistry",
    "bond_stereo_atom_indices",
)


def records(path):
    """Read SMILES tokens and optional names without requiring a graph engine."""
    return read_input(path, _read_records)


def _read_records(path):
    rows = []
    with open(path, encoding="utf-8") as stream:
        for number, line in enumerate(stream, 1):
            line = line.strip()
            if line and not line.startswith("#"):
                fields = line.split(maxsplit=1)
                rows.append(
                    (number, fields[0], fields[1] if len(fields) == 2 else None)
                )
    return tuple(rows)


def has_isotope(text):
    """Check bracket isotope prefixes independently of the toolkit and title."""
    token = text.removeprefix("smiles:").strip().split(maxsplit=1)
    return bool(token and re.search(r"\[0*[1-9][0-9]*(?=[A-Za-z*])", token[0]))


@dep_digest("rdkit")
def parse(source, text, *, line=None):
    """Copy the query-local graph before exposing mutable RDKit properties."""
    from rdkit import Chem

    return Chem.Mol(read_input(source, _parse, text, line))


def _parse(source, text, line):
    """Keep every written atom, including mapped, ordinary and isotopic H."""
    from rdkit import Chem

    from molsysmt._private.smonitor import FormatError

    params = Chem.SmilesParserParams()
    params.removeHs = False
    molecule = Chem.MolFromSmiles(text, params)
    if molecule is None:
        location = "string" if line is None else f"record at line {line}"
        raise FormatError(
            reason=f"Could not parse the SMILES {location}.",
            caller="molsysmt.form._smiles.parse",
        )
    return molecule


def projected_records(path, atom_indices):
    """Project global atom positions to records, preserving order and salts."""
    if is_all(atom_indices):
        for _, token, name in records(path):
            yield token, name
        return

    from molsysmt._private.smonitor import ArgumentError
    from molsysmt.basic._index_validation import validate_element_indices
    from molsysmt.form.rdkit_Mol.to_string_smiles import to_string_smiles

    parsed = [(parse(path, token, line=n), name) for n, token, name in records(path)]
    size = sum(graph.GetNumAtoms() for graph, _ in parsed)
    positions = validate_element_indices(
        path,
        atom_indices,
        "atom",
        "atom_indices",
        projected_records,
        count_getter=lambda _: size,
    )
    retained = set(positions)
    if not retained or len(retained) != len(positions):
        raise ArgumentError(
            "atom_indices",
            caller=projected_records,
            message="SMILES requires a nonempty selection of unique atoms.",
        )
    offset = 0
    for graph, name in parsed:
        indices = [i for i in range(graph.GetNumAtoms()) if i + offset in retained]
        if indices:
            text = to_string_smiles(graph, atom_indices=indices, skip_digestion=True)
            yield text.removeprefix("smiles:"), name
        offset += graph.GetNumAtoms()


@dep_digest("rdkit")
def selected_graph(item, source, atom_indices):
    """Assemble the original atom axis before applying graph selections."""
    from rdkit import Chem

    from molsysmt._private.smonitor import FormatError

    if source == "string:smiles":
        graph = parse(item, item.removeprefix("smiles:"))
    else:
        graph = None
        for line_number, text, name in records(item):
            molecule = parse(item, text, line=line_number)
            if name is not None:
                molecule.SetProp("_Name", name)
                for atom in molecule.GetAtoms():
                    atom.SetProp("_MolSysMTSMILESRecordName", name)
            graph = molecule if graph is None else Chem.CombineMols(graph, molecule)
        if graph is None:
            raise FormatError(
                reason="The SMILES file contains no molecule records.",
                caller="molsysmt.form.file_smi.to_rdkit_Mol",
            )
    if is_all(atom_indices):
        return graph
    from molsysmt.form.rdkit_Mol.extract import extract

    return extract(graph, atom_indices=atom_indices, skip_digestion=True)


def ordinary_hydrogens_to_counts(graph):
    """Remove only ordinary H while keeping labelled and stereo-defining sites."""
    from rdkit import Chem

    policy = Chem.RemoveHsParameters()
    policy.removeMapped = False
    policy.removeHydrides = False
    policy.removeIsotopes = False
    policy.removeOnlyHNeighbors = False
    policy.removeDegreeZero = False
    policy.removeDefiningBondStereo = False
    return Chem.RemoveHs(graph, policy)


def read_graph(item, source, atom_indices, remove_hs):
    """Validate converter-specific options even when delegated by convert."""
    from molsysmt._private.argdigest.argument.remove_hs import digest_remove_hs

    digest_remove_hs(remove_hs, caller="molsysmt.convert")
    graph = selected_graph(item, source, atom_indices)
    n_selected = graph.GetNumAtoms()
    if remove_hs:
        graph = ordinary_hydrogens_to_counts(graph)
    record_graph(graph, source, remove_hs, n_selected)
    return graph


def record_graph(graph, source, remove_hs, n_selected):
    """Describe the selected read without storing the text or record titles."""
    from molsysmt._recorda import captures_outputs, record_conversion_result

    if captures_outputs():
        record_conversion_result(
            "smiles_input",
            source=source,
            engine="rdkit.Chem.MolFromSmiles",
            remove_hs=remove_hs,
            hydrogen_method="rdkit.Chem.RemoveHs"
            if remove_hs
            else "retain_written_atoms",
            n_selected_atoms=n_selected,
            n_removed_hydrogens=n_selected - graph.GetNumAtoms(),
            n_atoms=graph.GetNumAtoms(),
            n_isotopes=sum(bool(atom.GetIsotope()) for atom in graph.GetAtoms()),
            n_mapped_atoms=sum(bool(atom.GetAtomMapNum()) for atom in graph.GetAtoms()),
        )
