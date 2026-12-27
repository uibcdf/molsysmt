"""Exercise the small molecule graph with independent chemistry and pose checks."""

from pathlib import Path

import numpy as np
import pytest

import molsysmt as msm

RD, FF, FFT = "rdkit.Mol", "openff.Molecule", "openff.Topology"
NATIVE, TOPO, STRUCT = "molsysmt.MolSys", "molsysmt.Topology", "molsysmt.Structures"
TEXT, FILE, OMM = "string:smiles", "file:smi", "openmm.Topology"
EDGES = {
    (source, target)
    for source, targets in (
        (RD, [RD, NATIVE, TOPO, STRUCT, FF, FILE, TEXT]),
        (FF, [FF, NATIVE, TOPO, STRUCT, FFT, RD, TEXT]),
        (FFT, [NATIVE, TOPO, STRUCT, FF, OMM]),
        (TEXT, [TEXT, RD, TOPO, FF]),
        (FILE, [FILE, RD, TOPO, TEXT]),
        (NATIVE, [RD]),
    )
    for target in targets
}
SMILES = "F/C=C/[C@H](Cl)[NH3+]"


def _source(source, graph, xyz, charges, tmp_path):
    if source == TEXT:
        return "smiles:" + SMILES
    if source == FILE:
        path = tmp_path / "original.smi"
        path.write_text(f"# test\n{SMILES} original\n", encoding="utf-8")
        return str(path)
    if source in (FF, FFT):
        from openff.toolkit import Molecule
        from openff.units import unit

        molecule = Molecule.from_smiles(SMILES)
        molecule.partial_charges = charges * unit.elementary_charge
        for row in xyz:
            molecule.add_conformer(row * unit.nanometer)
        return molecule if source == FF else molecule.to_topology()

    from rdkit import Chem

    molecule = Chem.Mol(graph)
    for atom, charge in zip(molecule.GetAtoms(), charges, strict=True):
        atom.SetDoubleProp("PartialCharge", float(charge))
    for row in xyz:
        conf = Chem.Conformer(len(row))
        conf.SetPositions(10 * row)
        molecule.AddConformer(conf, assignId=True)
    return molecule if source == RD else msm.convert(molecule, to_form=NATIVE)


def _check_graph(chem, result, expected):
    # Compare isomeric chemistry independent of traversal and written H counts.
    assert chem.MolToSmiles(chem.RemoveHs(result)) == chem.MolToSmiles(expected)


@pytest.mark.parametrize("source,target", sorted(EDGES))
@pytest.mark.parametrize("route", ["direct", "public"])
def test_declared_small_molecule_edge(source, target, route, tmp_path):
    from molsysmt.form import _dict_modules, load_converter

    chem = pytest.importorskip("rdkit.Chem")
    if source in (FF, FFT) or target in (FF, FFT):
        pytest.importorskip("openff.toolkit")
    if target == OMM:
        pytest.importorskip("openmm")
    reference = chem.MolFromSmiles(SMILES)
    graph = chem.AddHs(reference)
    n = graph.GetNumAtoms()
    xyz = np.arange(3 * n * 3, dtype=float).reshape(3, n, 3) * 0.001
    charges = np.linspace(-0.25, 0.25, n) + 1 / n
    item = _source(source, graph, xyz, charges, tmp_path)
    assert msm.get_form(item) == source
    options = {}
    if target == FILE:
        options["output_filename"] = str(tmp_path / "output.smi")
    rows = [0, 0] if source == FFT else [2, 0, 2]
    poses = source in (RD, FF, FFT, NATIVE) and target in (RD, FF, FFT, NATIVE, STRUCT)
    if poses:
        options["structure_indices"] = rows
    if route == "direct":
        module = _dict_modules[source]
        result = load_converter(module, module._convert_to[target])(item, **options)
    else:
        result = msm.convert(item, to_form=target, **options)

    assert msm.get_form(result) == target
    if target in (TEXT, FILE):
        if target == FILE:
            assert Path(result) == Path(options["output_filename"])
            if source == FILE:
                assert Path(result).read_bytes() == Path(item).read_bytes()
            token = next(
                line.split()[0]
                for line in Path(result).read_text().splitlines()
                if line and not line.startswith("#")
            )
        else:
            token = result.removeprefix("smiles:")
        _check_graph(chem, chem.MolFromSmiles(token), reference)
        return

    inventory = reference if source in (TEXT, FILE) and target != FF else graph
    symbols = [a.GetSymbol() for a in inventory.GetAtoms()]
    formal = [a.GetFormalCharge() for a in inventory.GetAtoms()]
    if target == TOPO:
        assert result.atoms.atom_type.tolist() == symbols
        return
    if target == OMM:
        assert [a.element.symbol for a in result.atoms()] == symbols
        assert [a.formalCharge for a in result.atoms()] == formal
        assert result.getNumBonds() == graph.GetNumBonds()
        return
    if target == RD:
        _check_graph(chem, result, reference)
        assert [a.GetSymbol() for a in result.GetAtoms()] == symbols
        if not poses:
            assert result.GetNumConformers() == 0
            return
        observed = np.array([c.GetPositions() for c in result.GetConformers()]) / 10
        values = [
            atom.GetDoubleProp(
                "PartialCharge" if source != NATIVE else "_MolSysMTPartialCharge"
            )
            for atom in result.GetAtoms()
        ]
    elif target in (FF, FFT):
        molecule = result if target == FF else next(iter(result.molecules))
        assert [a.symbol for a in molecule.atoms] == symbols
        _check_graph(chem, molecule.to_rdkit(), reference)
        if not poses:
            assert molecule.n_conformers == 0
            return
        observed = [row.m_as("nanometer") for row in molecule.conformers]
        values = molecule.partial_charges.m_as("elementary_charge")
    else:
        structures = result.structures if target == NATIVE else result
        observed = msm.pyunitwizard.get_value(structures.coordinates, to_unit="nm")
        if target == NATIVE:
            assert result.topology.atoms.atom_type.tolist() == symbols
            assert list(msm.get(result, element="atom", formal_charge=True)) == formal
            assert "E" in msm.get(result, element="bond", bond_stereochemistry=True)
            assert any(
                str(s) in {"R", "S"}
                for s in msm.get(result, element="atom", atom_stereochemistry=True)
            )
            values = msm.pyunitwizard.get_value(msm.get(result, partial_charge=True))
    np.testing.assert_allclose(observed, xyz[rows], atol=1e-12, rtol=0)
    if target != STRUCT:
        np.testing.assert_allclose(values, charges, atol=1e-12, rtol=0)
