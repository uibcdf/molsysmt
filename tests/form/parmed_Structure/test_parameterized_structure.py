"""Check the effective potential of a detached, mapped ParmEd Structure."""

import numpy as np
import pytest

import molsysmt as msm
from molsysmt._private.smonitor import NotCompatibleConversionError
from molsysmt.form.parmed_Structure._parameterized_structure import (
    build_parameterized_structure as build,
)
from molsysmt.native import _particle_parameters


@pytest.fixture
def mapped(dry_pentalanine, capped_peptide_with_bond_orders):
    _, parm = dry_pentalanine
    source, order = capped_peptide_with_bond_orders("ALA ALA ALA ALA ALA")
    table = msm.third_party.parmed.get_particle_parameters(
        source, parm, match_terminal_caps=True
    )
    np.testing.assert_array_equal(table["atom_to_particle"], order)
    return source, _particle_parameters.normalize(table, len(order), "test"), parm


def test_explicit_assignments_survive_reordering_and_copy(mapped):
    import parmed

    source, block, parm = mapped
    result = build(source, block, 0)
    order = block["atom_to_particle"]
    assert source.molecular_mechanics.n_particles is None
    assert result.coordinates is None and result.box is None
    assert result.nrexcl == 3
    assert [a.name for a in result.atoms] == source.topology.atoms.atom_name.tolist()
    assert [a.number for a in result.atoms] == source.topology.atoms.atom_id.astype(
        int
    ).tolist()
    # Exclude any accidental reuse of ff_type labels from the carrier.
    assert all(a.type == "" for a in result.atoms)
    for attr in ("mass", "charge", "sigma", "epsilon"):
        np.testing.assert_allclose(
            [getattr(a, attr) for a in result.atoms],
            [getattr(parm.atoms[i], attr) for i in order],
            rtol=1e-14,
            atol=0,
        )

    pairs = block["exceptions"]
    for target in (result, result.copy(parmed.Structure)):
        assert len(target.bonds) == 61 and len(target.angles) == 108
        assert sum(b.order == 2 for b in target.bonds) == 6
        assert len(target.dihedrals) == 184 and len(target.adjusts) == 310
        assert sum(d.improper for d in target.dihedrals) == 12
        assert sum(d.type.phi_k == 0 for d in target.dihedrals) == 52
        actual_pairs = [
            tuple(sorted((order[d.atom1.idx], order[d.atom4.idx])))
            for d in target.dihedrals
            if not d.ignore_end
        ]
        expected_pairs = [
            tuple(sorted((d.atom1.idx, d.atom4.idx)))
            for d in parm.dihedrals
            if not d.ignore_end
        ]
        assert sorted(actual_pairs) == sorted(expected_pairs)
        assert all(d.ignore_end for d in target.dihedrals if d.improper)
        for actual, original in zip(target.dihedrals, parm.dihedrals, strict=True):
            assert actual.improper == original.improper
            assert [order[getattr(actual, f"atom{i}").idx] for i in range(1, 5)] == [
                getattr(original, f"atom{i}").idx for i in range(1, 5)
            ]
            assert actual.type.per == original.type.per
            assert actual.type.phi_k == pytest.approx(
                original.type.phi_k, rel=1e-14, abs=0
            )
            assert actual.type.phase == pytest.approx(
                original.type.phase, rel=1e-14, abs=0
            )
        by_pair = {}
        for i, pair in enumerate(target.adjusts):
            a, b = pair.atom1, pair.atom2
            key = tuple(sorted((order[a.idx], order[b.idx])))
            by_pair[key] = pair.type
            assert key == tuple(sorted(pairs["particle_pairs"][i]))
            assert a.charge * b.charge * pair.type.chgscale == pytest.approx(
                pairs["charge_product"][i], rel=1e-14, abs=0
            )
            assert pair.type.sigma == pytest.approx(
                10 * pairs["sigma"][i], rel=1e-14, abs=0
            )
            assert pair.type.epsilon == pytest.approx(
                pairs["epsilon"][i] / 4.184, rel=1e-14, abs=0
            )
        # Each zero-amplitude carrier in this file contributes a real 1–4 pair.
        carriers = [d for d in parm.dihedrals if not d.ignore_end and d.type.phi_k == 0]
        assert len(carriers) == 52
        for d in carriers:
            exception = by_pair[tuple(sorted((d.atom1.idx, d.atom4.idx)))]
            assert exception.chgscale == pytest.approx(1 / d.type.scee)
            assert exception.epsilon == pytest.approx(
                np.sqrt(d.atom1.epsilon_14 * d.atom4.epsilon_14) / d.type.scnb
            )


def test_native_edits_detach_from_the_carrier_and_use_effective_pairs(mapped):
    source, block, _ = mapped
    pairs = block["exceptions"]
    # Override a graph exclusion. An explicit native charge product need not
    # equal either zero or the default scaled Coulomb interaction.
    a, b = pairs["particle_pairs"][0]
    pairs["charge_product"][0] = 0.0625
    pairs["epsilon"][0] = 0.375
    block["mass"][a] = 14.5
    block["sigma"][b] = 0.425
    block["epsilon"][b] = 0.0
    target = build(source, block, 0)
    first = target.adjusts[0]
    assert first.atom1.mass == 14.5
    assert first.atom2.sigma == pytest.approx(4.25)
    assert first.atom2.epsilon == 0
    assert first.type.epsilon == pytest.approx(0.375 / 4.184)
    assert (
        first.type.chgscale * first.atom1.charge * first.atom2.charge
        == pytest.approx(0.0625)
    )
    first.atom1.mass = 22
    target.bonds[0].order = 0
    assert block["mass"][a] == 14.5
    assert source.chemical_states.get_bonds().bond_order.min() == 1


def test_zero_charge_requires_zero_exception_product(mapped):
    source, block, _ = mapped
    pairs = block["exceptions"]
    particle = pairs["particle_pairs"][0, 0]
    mask = (pairs["particle_pairs"] == particle).any(axis=1)
    block["charge"][particle] = 0.0
    pairs["charge_product"][mask] = 0.0
    target = build(source, block, 0)
    assert target.adjusts[0].type.chgscale == 0
    pairs["charge_product"][0] = 1e-30
    with pytest.raises(ValueError, match="charge product"):
        build(source, block, 0)


@pytest.mark.parametrize("pair", [(0, 1), (0, 2)])
def test_ordinary_neighbors_cannot_be_silently_excluded(mapped, pair):
    source, block, parm = mapped
    # One direct bond and one pair of neighbors of the ACE methyl carbon.
    assert parm.atoms[0] in parm.atoms[1].bond_partners
    assert parm.atoms[2] in parm.atoms[1].bond_partners
    pairs = block["exceptions"]
    keep = (pairs["particle_pairs"] != pair).any(axis=1)
    assert (~keep).sum() == 1
    for name in ("particle_pairs", *pairs["units"]):
        pairs[name] = pairs[name][keep]
    with pytest.raises(ValueError, match="would exclude"):
        build(source, block, 0)


def test_order_and_selected_chemistry_are_required(mapped):
    source, block, _ = mapped
    state = source.chemical_states.append_state()
    with pytest.raises(ValueError, match="stretch"):
        build(source, block, state)
    assert source.chemical_states.reference_chemical_state_index == 0
    assert len(build(source, block, 0).bonds) == 61
    msm.set(source, element="bond", chemical_state=0, bond_order=[None] * 61)
    with pytest.raises(NotCompatibleConversionError, match="order"):
        build(source, block, 0)


@pytest.mark.parametrize(
    "fault,reason",
    [
        ("unknown", "proper"),
        ("extra", "massive"),
        ("incomplete", "explicit"),
        ("periodic", "nonperiodic"),
        ("geometric", "Lorentz"),
        ("constrained", "constraints"),
        ("duplicate", "stretch"),
        ("angle", "angle endpoints"),
        ("torsion", "Torsion connectivity"),
    ],
)
def test_unrepresentable_terms_are_refused_before_delivery(mapped, fault, reason):
    source, block, _ = mapped
    if fault == "unknown":
        block["periodic_torsions"]["kind"][0] = "unknown"
    elif fault == "extra":
        for name in block["units"]:
            block[name] = np.append(block[name], 1.0)
    elif fault == "incomplete":
        del block["harmonic_angles"]
    elif fault == "periodic":
        block["harmonic_bonds"]["pbc"][0] = True
    elif fault == "geometric":
        block["combining_rule"] = "geometric"
    elif fault == "constrained":
        block["distance_constraints"].update(
            particle_indices=np.array([[0, 1]], dtype=np.int64),
            distance=np.array([0.1]),
        )
    elif fault == "duplicate":
        rows = block["harmonic_bonds"]["particle_indices"]
        rows[0] = rows[1][::-1]
    elif fault == "angle":
        block["harmonic_angles"]["particle_indices"][0] = [0, 2, 61]
    else:
        block["periodic_torsions"]["particle_indices"][0] = [0, 1, 2, 61]
    with pytest.raises(ValueError, match=reason):
        build(source, block, 0)
    assert source.molecular_mechanics.n_particles is None


def test_ordinary_import_identifies_the_potential_it_omits(
    mapped, tmp_path, monkeypatch
):
    recorda = pytest.importorskip("recorda")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path))
    source, block, _ = mapped
    structure = build(source, block, 0)
    (result, report), view = msm.convert(
        structure, return_report=True, return_recorda=True
    )
    assert report == msm.get_conversion_report(structure)
    expected = {
        "particle_mass": 62,
        "lennard_jones_parameters": 62,
        "bond_mechanical_parameters": 61,
        "angle_mechanical_parameters": 108,
        "torsion_mechanical_parameters": 184,
        "exceptions": 310,
    }
    assert {
        i.attribute for i in report.issues if i.scope == "molecular_mechanics"
    } == set(expected)
    assert result.molecular_mechanics.n_particles is None
    np.testing.assert_allclose(
        np.asarray(result.molecular_mechanics.partial_charge, dtype=float),
        [a.charge for a in structure.atoms],
    )
    assert result.chemical_states._get_chemical_state_bonds().shape[0] == 61
    (leg,) = view.operations[0]["outputs"]["conversion_path"]
    facts = leg["parmed_projection"]
    assert facts["omitted_parameters"] == expected
    assert facts["n_14_carriers"] == 141
    assert facts["explicit_adjustments_take_precedence"]
    assert (facts["nrexcl"], facts["combining_rule"]) == (3, "lorentz")
    exported = msm.convert(result, to_form="parmed.Structure")
    assert len(exported.atoms) == 62 and len(exported.bonds) == 61
    assert all(bond.type is None for bond in exported.bonds)
    assert not (exported.angles or exported.dihedrals or exported.adjusts)
    np.testing.assert_allclose(
        [a.charge for a in exported.atoms], [a.charge for a in structure.atoms]
    )
    assert facts["n_assigned_charges"] == 62 and facts["atom_assignments_transferred"]
    assert recorda.inspect_operation(view.journal_path, view.operation_id) == view
    with pytest.raises(NotCompatibleConversionError, match="exceptions"):
        msm.convert(structure, strict=True)


@pytest.mark.parametrize("ext", ["pdb", "mol2", "psf"])
def test_file_export_of_real_potential_preserves_selected_axis(mapped, ext, tmp_path):
    from molsysmt import pyunitwizard as puw

    pytest.importorskip("openmm")
    source, block, parm = mapped
    item = build(source, block, 0)
    if ext == "psf":
        # The explicit builder does not claim the original AMBER type labels.
        with pytest.raises(msm.NotCompatibleConversionError, match="types"):
            msm.convert(item, to_form=tmp_path / "untyped.psf")
    for a, i in zip(item.atoms, block["atom_to_particle"], strict=True):
        a.type = parm.atoms[i].type
    xyz = puw.get_value(source.structures.coordinates, to_unit="angstrom")[0]
    item.coordinates = xyz
    path = tmp_path / ("peptide." + ext)
    with puw.context(standard_units=["pm", "fs", "degrees"]):
        result, report = msm.convert(item, to_form=path, return_report=True)
        restored = msm.convert(
            result, **({"get_missing_bonds": False} if ext == "pdb" else {})
        )
        if ext != "psf":
            np.testing.assert_allclose(
                puw.get_value(restored.structures.coordinates, to_unit="angstrom")[0],
                xyz,
                rtol=0,
                atol=5.01e-4 if ext == "pdb" else 5.01e-5,
            )
    assert {issue.attribute for issue in report.issues} >= {
        "bond_mechanical_parameters",
        "angle_mechanical_parameters",
        "torsion_mechanical_parameters",
        "exceptions",
        "lennard_jones_parameters",
    }
    assert len(item.adjusts) == 310
    assert restored.topology.atoms.atom_name.tolist() == [a.name for a in item.atoms]
    assert msm.get(restored, n_bonds=True) == 61
    if ext != "pdb":
        charges = np.asarray(restored.molecular_mechanics.partial_charge, dtype=float)
        np.testing.assert_allclose(
            charges, [a.charge for a in item.atoms], rtol=0, atol=5.01e-7
        )
        labels = (
            restored.topology.atoms.atom_type
            if ext == "mol2"
            else restored.molecular_mechanics.atom_ff_type
        )
        assert labels.tolist() == [a.type for a in item.atoms]
