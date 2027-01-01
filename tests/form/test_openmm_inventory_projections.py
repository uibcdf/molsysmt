"""Check one ordered hierarchy through four resident provider forms."""

from io import StringIO

import numpy as np
import pytest

import molsysmt as msm


def _source(topology, name):
    import openmm
    from openmm import app, unit

    n = topology.getNumAtoms()
    pose = unit.Quantity(np.arange(3 * n).reshape(n, 3) / 10, unit.nanometer)
    if name == "openmm.Topology":
        return topology
    if name == "openmm.Modeller":
        return app.Modeller(topology, pose)
    if name == "openmm.Simulation":
        system = openmm.System()
        for _ in range(n):
            system.addParticle(1.0)
        out = app.Simulation(
            topology,
            system,
            openmm.LangevinMiddleIntegrator(310.0, 1.0, 0.001),
            openmm.Platform.getPlatformByName("Reference"),
        )
        out.context.setPositions(pose)
        return out
    fixer = pytest.importorskip("pdbfixer")
    # Let the parser create a real repair object first. Replace the inventory
    # with the same test graph as the other providers, without PDB inference.
    out = fixer.PDBFixer(
        pdbfile=StringIO(
            "HETATM    1  O   HOH A   1       0.000   0.000   0.000  1.00  0.00           O  \nEND\n"
        )
    )
    out.topology, out.positions = topology, pose
    return out


_FORMS = [
    "openmm.Topology",
    "openmm.Modeller",
    "openmm.Simulation",
    "pdbfixer.PDBFixer",
]


@pytest.fixture(scope="module", params=_FORMS)
def provider(request):
    app = pytest.importorskip("openmm.app")
    top = app.Topology()
    for name, groups in [("K", ["DA", "DC"]), ("Z", ["A", "ALA"])]:
        chain = top.addChain(name)
        previous = None
        for group in groups:
            row = top.addResidue(group, chain)
            atom = top.addAtom(
                "CA" if group == "ALA" else "P",
                app.element.carbon if group == "ALA" else app.element.phosphorus,
                row,
            )
            other = top.addAtom("O", app.element.oxygen, row)
            top.addBond(atom, other)
            if previous is not None:
                top.addBond(previous, atom)
            previous = other
    return _source(top, request.param)


def test_provider_names_use_the_whole_graph_before_gathering(provider):
    selection = [6, 1, 7, 6]
    expected = {
        "chain_id": ["Z", "K", "Z", "Z"],
        "chain_type": ["rna", "dna", "rna", "rna"],
        "entity_index": [1, 0, 1, 1],
        "entity_type": ["rna", "dna", "rna", "rna"],
        "entity_id": ["1", "0", "1", "1"],
        "entity_name": ["unknown 1", "unknown 0", "unknown 1", "unknown 1"],
        "molecule_id": ["1", "0", "1", "1"],
        "molecule_name": ["unknown 1", "unknown 0", "unknown 1", "unknown 1"],
        "component_id": ["1", "0", "1", "1"],
        "component_name": [None] * 4,
    }
    args = dict(element="atom", selection=selection)
    bundled = msm.get(
        provider, **args, **dict.fromkeys(expected, True), output_type="dictionary"
    )
    for name, values in expected.items():
        assert msm.has_attribute(provider, name, include_none=True)
        np.testing.assert_equal(msm.get(provider, **args, **{name: True}), values)
        np.testing.assert_equal(bundled[name], values)
    assert not msm.has_attribute(provider, "chain_name")
    assert msm.get(provider, **args, chain_name=True) is None
    assert msm.get(
        provider, **args, chain_name=True, chain_id=True, output_type="dictionary"
    ) == {
        "chain_name": None,
        "chain_id": expected["chain_id"],
    }


@pytest.mark.parametrize(
    "element", ["atom", "group", "component", "molecule", "chain", "entity"]
)
def test_single_labels_match_joint_queries_and_native_rows(provider, element):
    selection = [1, 0, 1] if element not in ["atom", "group"] else [3, 1, 3]
    native = msm.convert(provider, to_form="molsysmt.MolSys")
    args = dict(element=element, selection=selection)
    fields = dict(
        entity_id=True,
        entity_name=True,
        molecule_id=True,
        molecule_name=True,
        component_id=True,
        component_name=True,
    )
    expected = msm.get(native, **args, **fields, output_type="dictionary")
    assert all(len(rows) == 3 for rows in expected.values())
    joint = msm.get(provider, **args, **fields, output_type="dictionary")
    for name in fields:
        np.testing.assert_equal(joint[name], expected[name])
        np.testing.assert_equal(
            msm.get(provider, **args, **{name: True}), expected[name]
        )
        assert (
            len(msm.get(provider, element=element, selection=[], **{name: True})) == 0
        )
    if element in {"component", "molecule", "chain", "entity"}:
        assert msm.get(provider, **args, n_nucleotides=True) == [1, 2, 1]
        assert list(msm.Iterator(provider, **args, n_nucleotides=True, chunk=2)) == [
            [1, 2],
            [1],
        ]
    blocks = list(
        msm.Iterator(provider, **args, **fields, chunk=2, output_type="dictionary")
    )
    assert [len(b["molecule_id"]) for b in blocks] == [2, 1]
    for name in fields:
        np.testing.assert_equal([v for b in blocks for v in b[name]], expected[name])


@pytest.mark.parametrize("form", _FORMS)
@pytest.mark.parametrize("target", ["molsysmt.MolSys", "molsysmt.Topology"])
def test_source_connectivity_policy_on_both_native_targets(
    form, target, monkeypatch, tmp_path
):
    app = pytest.importorskip("openmm.app")
    recorda = pytest.importorskip("recorda")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path))
    top = app.Topology()
    group = top.addResidue("HOH", top.addChain("W"))
    for name, atom in [
        ("O", app.element.oxygen),
        ("H1", app.element.hydrogen),
        ("H2", app.element.hydrogen),
    ]:
        top.addAtom(name, atom, group)
    provider = _source(top, form)
    before = msm.build.get_missing_bonds
    calls = []

    def observed(*args, **kwargs):
        calls.append(True)
        return before(*args, **kwargs)

    monkeypatch.setattr(msm.build, "get_missing_bonds", observed)
    components = msm.get(
        provider, element="atom", get_missing_bonds=False, component_index=True
    )
    np.testing.assert_equal(components, [0, 1, 2])
    assert msm.get(
        provider, get_missing_bonds=False, n_components=True, n_bonds=True
    ) == [3, 0]
    assert msm.get(
        provider,
        element="atom",
        selection="component_index == 1",
        get_missing_bonds=False,
        atom_name=True,
    ) == ["H1"]
    assert msm.get(
        provider,
        element="atom",
        component_index=True,
        chain_name=True,
        atom_name=True,
        get_missing_bonds=False,
        output_type="dictionary",
    ) == {
        "component_index": [0, 1, 2],
        "chain_name": None,
        "atom_name": ["O", "H1", "H2"],
    }
    assert msm.get(
        provider,
        element="atom",
        selection="component_index == 1",
        get_missing_bonds=False,
        chain_name=True,
        atom_name=True,
    ) == [None, ["H1"]]
    for selection, expected in (
        ("component_index == 1", [1]),
        ([2, 0, 2], [2, 0, 2]),
        ([], []),
    ):
        counts = msm.get(
            provider,
            element="atom",
            selection=selection,
            get_missing_bonds=False,
            component_index=True,
            n_bonds=True,
            n_inner_bonds=True,
        )
        assert counts == [expected, 0, 0]
    selected = msm.convert(
        provider,
        to_form=target,
        get_missing_bonds=False,
        selection="component_index == 1",
    )
    assert msm.get(selected, element="atom", atom_name=True) == ["H1"]
    assert not calls
    for enabled in (False, True):
        result, view = msm.convert(
            provider,
            to_form=target,
            get_missing_bonds=enabled,
            selection=[2, 0],
            return_recorda=True,
        )
        assert len(calls) == int(enabled)
        if target == "molsysmt.MolSys":
            assert result.get(n_bonds=True) == int(enabled)
            assert result.topology.atoms.atom_name.tolist() == ["O", "H2"]
        else:
            assert result.atoms.atom_name.tolist() == ["O", "H2"]
        reopened = recorda.inspect_operation(view.journal_path, view.operation_id)
        facts = reopened.operations[0]["outputs"]["conversion_path"][0][
            "openmm_connectivity"
        ]
        assert facts["inference_enabled"] is enabled
        assert facts["inference_attempted"] is enabled
        assert facts["n_declared_bonds"] == 0
        assert facts["n_inferred_bonds"] == (2 if enabled else 0)
        assert facts["n_retained_bonds"] == int(enabled)
        assert top.getNumBonds() == 0


def test_declared_query_respects_live_integrator_and_observes_only_requested_data(
    monkeypatch,
):
    app = pytest.importorskip("openmm.app")
    top = app.Topology()
    group = top.addResidue("HOH", top.addChain("W"))
    for name, atom in (("O", app.element.oxygen), ("H", app.element.hydrogen)):
        top.addAtom(name, atom, group)
    simulation = _source(top, "openmm.Simulation")
    get_state = simulation.context.getState
    calls = []

    def observe(*args, **kwargs):
        calls.append(kwargs)
        return get_state(*args, **kwargs)

    monkeypatch.setattr(simulation.context, "getState", observe)
    fields = dict(temperature=True, friction=True, integrator=True)
    settings = msm.get(simulation, **fields, output_type="dictionary")
    assert settings["integrator"] == "Langevin"
    data = msm.get(
        simulation,
        n_components=True,
        get_missing_bonds=False,
        **fields,
        output_type="dictionary",
    )
    assert data.pop("n_components") == 2
    assert data == settings
    assert msm.get(
        simulation,
        element="atom",
        selection="component_index == 1",
        atom_name=True,
        get_missing_bonds=False,
    ) == ["H"]
    assert not calls
    names, xyz = msm.get(
        simulation,
        element="atom",
        selection="component_index == 1",
        atom_name=True,
        coordinates=True,
        get_missing_bonds=False,
    )
    assert names == ["H"]
    np.testing.assert_allclose(
        msm.pyunitwizard.get_value(xyz, to_unit="nm"), [[[0.3, 0.4, 0.5]]]
    )
    assert len(calls) == 1
