"""Read the effective AMBER particle table independently of an energy engine."""

from collections import Counter

import numpy as np
import pytest

from molsysmt import pyunitwizard as puw
from molsysmt.form.parmed_Structure._amber_parameters import read_amber_parameters


def test_amber_terms_keep_order_multiplicity_and_zero_amplitude_carriers(
    leap_peptide, monkeypatch
):
    parm = leap_peptide("ACE ALA NME")

    def unexpected_engine(*args, **kwargs):
        pytest.fail("Reading parameter columns must not create an engine System.")

    monkeypatch.setattr(parm, "createSystem", unexpected_engine)
    original = np.array(parm.coordinates, copy=True)
    table = read_amber_parameters(parm)
    np.testing.assert_array_equal(table["atom_to_particle"], np.arange(22))
    np.testing.assert_array_equal(table["particle_to_atom"], np.arange(22))
    assert len(table["harmonic_bonds"]["particle_indices"]) == 21
    assert len(table["harmonic_angles"]["particle_indices"]) == 36
    assert table["virtual_sites"] == []
    assert table["distance_constraints"]["particle_indices"].shape == (0, 2)

    torsions = table["periodic_torsions"]
    assert Counter(torsions["kind"]) == {"proper": 63, "improper": 4}
    assert np.count_nonzero(puw.get_value(torsions["amplitude"])) == 42
    for i, t in enumerate(parm.dihedrals):
        assert torsions["kind"][i] == ("improper" if t.improper else "proper")
        np.testing.assert_array_equal(
            torsions["particle_indices"][i],
            [t.atom1.idx, t.atom2.idx, t.atom3.idx, t.atom4.idx],
        )
        assert torsions["periodicity"][i] == t.type.per
    np.testing.assert_allclose(
        puw.get_value(torsions["phase"], to_unit="degree"),
        [t.type.phase for t in parm.dihedrals],
        rtol=0,
        atol=1e-12,
    )

    exceptions = table["exceptions"]
    assert exceptions["particle_pairs"].shape == (98, 2)
    indices = {tuple(pair): i for i, pair in enumerate(exceptions["particle_pairs"])}
    products = puw.get_value(
        exceptions["charge_product"], to_unit="elementary_charge**2"
    )
    assert np.count_nonzero(products) == 41
    zeros = [t for t in parm.dihedrals if not t.ignore_end and t.type.phi_k == 0]
    assert len(zeros) == 17
    for t in zeros:
        pair = tuple(sorted((t.atom1.idx, t.atom4.idx)))
        assert products[indices[pair]] == pytest.approx(
            t.atom1.charge * t.atom4.charge / 1.2
        )
    table["charge"][0] += puw.quantity(1.0, "elementary_charge")
    assert parm.atoms[0].charge == pytest.approx(0.1123)
    np.testing.assert_array_equal(parm.coordinates, original)


def test_direct_reader_takes_effective_values_without_rounding(leap_peptide):
    parm = leap_peptide("ACE ALA NME")
    parm.atoms[0].charge = -0.123456789012
    term = next(t for t in parm.dihedrals if not t.ignore_end and t.type.phi_k == 0)
    term.type.scee, term.type.scnb = 1.6, 3.0
    table = read_amber_parameters(parm)
    assert (
        puw.get_value(table["charge"], to_unit="elementary_charge")[0]
        == parm.atoms[0].charge
    )
    block = table["exceptions"]
    pair = sorted([term.atom1.idx, term.atom4.idx])
    i = block["particle_pairs"].tolist().index(pair)
    assert puw.get_value(block["charge_product"], to_unit="elementary_charge**2")[
        i
    ] == pytest.approx(term.atom1.charge * term.atom4.charge / 1.6)
    assert puw.get_value(block["epsilon"], to_unit="kcal/mol")[i] == pytest.approx(
        np.sqrt(term.atom1.epsilon_14 * term.atom4.epsilon_14) / 3.0
    )


@pytest.mark.parametrize(
    "case, message",
    [
        ("charge", "charge assignment"),
        ("lj", "Lennard-Jones parameters"),
        ("bond", "bonded parameters"),
        ("deleted_angle", "term counts"),
        ("deleted_torsion", "term counts"),
        ("no_exclusions", "exclusion counts"),
        ("multiple", "individual Fourier terms"),
        ("scale", "scaling divisors"),
        ("missing_14", "exclusions disagree"),
        ("duplicate", "exclusions disagree"),
        ("pair_override", "without pair overrides"),
        ("12-6-4", "without pair overrides"),
        ("cmap", "cmaps"),
        ("box", "nonperiodic"),
    ],
)
def test_incomplete_or_unsupported_input_never_yields_a_partial_model(
    leap_peptide, case, message
):
    parm = leap_peptide("ACE ALA NME")
    if case == "charge":
        parm.atoms[0].charge = None
        parm.atoms[0].atom_type.charge = None
    elif case == "lj":
        parm.atoms[0].atom_type.epsilon = None
    elif case == "bond":
        parm.bonds[0].type = None
    elif case == "deleted_angle":
        parm.angles.pop()
    elif case == "deleted_torsion":
        parm.dihedrals.remove(next(t for t in parm.dihedrals if t.ignore_end))
    elif case == "no_exclusions":
        del parm.parm_data["EXCLUDED_ATOMS_LIST"]
    elif case == "multiple":
        from parmed.topologyobjects import DihedralTypeList

        parm.dihedrals[0].type = DihedralTypeList([parm.dihedrals[0].type])
    elif case in {"scale", "missing_14"}:
        term = next(t for t in parm.dihedrals if not t.ignore_end and t.type.phi_k == 0)
        if case == "scale":
            term.type.scnb = 0
        else:
            term.ignore_end = True
    elif case == "duplicate":
        entries = parm.parm_data["EXCLUDED_ATOMS_LIST"]
        entries[1] = entries[0]
    elif case == "pair_override":
        data = parm.parm_data
        pair = data["NONBONDED_PARM_INDEX"][1] - 1
        data["LENNARD_JONES_ACOEF"][pair] *= 1.5
    elif case == "12-6-4":
        parm.parm_data["LENNARD_JONES_CCOEF"] = [1.0] * len(
            parm.parm_data["LENNARD_JONES_ACOEF"]
        )
    elif case == "cmap":
        from parmed.topologyobjects import Cmap

        parm.cmaps.append(Cmap(*parm.atoms[:5]))
    elif case == "box":
        parm.box = np.array([20.0, 20.0, 20.0, 90.0, 90.0, 90.0])
    with pytest.raises(ValueError, match=message):
        read_amber_parameters(parm)
