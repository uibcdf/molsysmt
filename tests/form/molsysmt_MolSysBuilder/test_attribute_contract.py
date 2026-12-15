"""Testing the complete topology-and-structures contract of MolSysBuilder."""

import numpy as np

import molsysmt as msm
from molsysmt import pyunitwizard as puw
from molsysmt.form import _dict_modules


def _declared_attributes(form):
    return {
        attribute
        for attribute, available in _dict_modules[form].attributes.items()
        if available
    }


def test_builder_declares_exactly_its_two_stored_native_components():
    expected = _declared_attributes("molsysmt.Topology") | _declared_attributes(
        "molsysmt.Structures"
    )
    expected |= _declared_attributes("molsysmt.ChemicalStates")
    expected.update(
        {
            "structure_chemical_state_index",
            "inner_bond_index",
            "inner_bonded_atoms",
            "n_inner_bonds",
        }
    )
    observed = _declared_attributes("molsysmt.MolSysBuilder")

    assert "n_explicit_hydrogens" in observed
    assert observed == expected
    assert "partial_charge" not in observed
    assert "structure_chemical_state_index" in observed


def test_every_declared_builder_attribute_has_a_direct_getter():
    module = _dict_modules["molsysmt.MolSysBuilder"]

    for attribute in _declared_attributes("molsysmt.MolSysBuilder"):
        prefix = f"get_{attribute}_"
        assert any(
            name.startswith(prefix) and callable(getattr(module, name))
            for name in vars(module)
        ), attribute


def test_builder_composes_native_instance_presence(molsys_builder_complete):
    builder = molsys_builder_complete

    assert not msm.has_attribute(builder, "formal_charge")
    assert not msm.has_attribute(builder, "velocities")
    assert not msm.has_attribute(builder, "temperature")
    assert msm.has_attribute(builder, "formal_charge", include_none=True)
    assert msm.has_attribute(builder, "velocities", include_none=True)

    builder.chemical_states._set_chemical_state_atom_attribute(
        "formal_charge",
        [0, 1, 0],
    )
    builder.structures.velocities = puw.quantity(
        np.ones((1, 3, 3)),
        "nm/ps",
    )
    builder.structures.temperature = puw.quantity([300.0], "K")

    assert msm.has_attribute(builder, "formal_charge")
    assert msm.has_attribute(builder, "velocities")
    assert msm.has_attribute(builder, "temperature")


def test_get_reads_rich_builder_state_without_materializing_molsys(
    molsys_builder_complete,
):
    builder = molsys_builder_complete

    def fail_if_materialized(*args, **kwargs):
        raise AssertionError("Direct builder getters must not call build().")

    builder.build = fail_if_materialized
    builder.chemical_states._set_chemical_state_atom_attribute(
        "formal_charge",
        [0, 1, 0],
    )
    builder.chemical_states._set_component_indices([0, 0, 1])
    from molsysmt.native._chemical_state import Components_DataFrame

    builder.chemical_states._states[0].components = Components_DataFrame(n_components=2)
    builder.structures.velocities = puw.quantity(
        np.ones((1, 3, 3)),
        "nm/ps",
    )
    builder.structures.occupancy = np.array([[1.0, 0.5, 1.0]])
    builder.structures.temperature = puw.quantity([300.0], "K")
    builder.structures.potential_energy = puw.quantity([-2.0], "kJ/mol")
    builder.structures.kinetic_energy = puw.quantity([1.0], "kJ/mol")

    assert msm.get(builder, formal_charge=True) == [0, 1, 0]
    assert msm.get(builder, element="atom", component_index=True) == [0, 0, 1]
    assert msm.get(builder, element="bond", bond_order=True) == [None]
    assert msm.get(builder, structure_index=True) == [0]
    assert np.allclose(msm.get(builder, occupancy=True), [[1.0, 0.5, 1.0]])
    assert np.allclose(
        puw.get_value(msm.get(builder, velocities=True), to_unit="nm/ps"),
        np.ones((1, 3, 3)),
    )
    assert np.allclose(
        puw.get_value(msm.get(builder, temperature=True), to_unit="K"),
        [300.0],
    )
    assert np.allclose(
        puw.get_value(msm.get(builder, total_energy=True), to_unit="kJ/mol"),
        [-1.0],
    )


def test_builder_parent_bonds_match_the_constructed_and_reopened_system(
    molsys_builder_complete, tmp_path, monkeypatch
):
    builder = molsys_builder_complete
    builder.add_bond(1, 2, bond_order=1)
    system = builder.build()
    path = str(tmp_path / "parent-bonds.h5msm")
    msm.convert(system, to_form="file:h5msm", output_filename=path)

    def unexpected_build(*args, **kwargs):
        raise AssertionError("Reading bond annotations must not build the system")

    monkeypatch.setattr(type(builder), "build", unexpected_build)
    attributes = dict(
        bond_index=True,
        inner_bond_index=True,
        n_bonds=True,
        n_inner_bonds=True,
        bond_order=True,
        bond_type=True,
        bonded_atoms=True,
        inner_bonded_atoms=True,
        bonded_atom_pairs=True,
        inner_bonded_atom_pairs=True,
    )
    # build() reconstructs missing component membership on a copy. A direct
    # read must respect the builder's stored component inventory until the
    # caller explicitly reconstructs it.
    assert builder.get(element="component", atom_index=True, bond_index=True) == [
        [],
        [],
    ]
    assert system.get(element="component", bond_index=True) == [[0, 1]]
    builder.chemical_states.rebuild_components(topology=builder.topology)
    for element in ("group", "chain", "molecule", "entity", "component"):
        options = dict(element=element, output_type="dictionary", **attributes)
        expected = msm.get(system, **options)
        assert msm.get(builder, **options) == expected
        assert builder.get(**options) == expected

    for source in [builder, system, path]:
        assert msm.get(
            source,
            element="group",
            selection=[1, 0, 1],
            n_bonds=True,
            inner_bonded_atom_pairs=True,
            bond_order=True,
        ) == [[1, 2, 1], [[], [[0, 1]], []], [[1], [None, 1], [1]]]
