"""Test ordinary AMBER 12–6 pairs independently of the provider's NBFIX test."""

import re
from hashlib import sha256

import numpy as np
import pytest

import molsysmt as msm
from molsysmt._private.smonitor import StructuralInconsistencyError

read = msm.third_party.parmed.get_particle_parameters
value = msm.pyunitwizard.get_value


def test_ff14sb_coefficients_and_radial_forces_from_native_particles(
    leap_peptide, tmp_path
):
    """Compare each stored type pair with the actual columns returned to the caller."""
    sequence = "ACE ARG ASN ASP CYS GLN GLU GLY HIE ILE LEU LYS MET PHE PRO SER THR TRP TYR VAL ALA NME"
    parm = leap_peptide(sequence)
    molsys = msm.build.build_peptide(
        sequence.replace(" ", ""), from_naming_scheme="amber"
    )
    table, report = read(molsys, tmp_path / "oracle.prmtop", return_report=True)
    lj = report["lennard_jones"]
    assert lj["n_types"] == lj["n_populated_types"] == 14
    assert lj["n_type_pairs"] == 105 and lj["n_zero_pairs"] == 14
    assert lj["n_atoms_differing_from_types"] == 0

    # Use one representative of every populated type. AMBER A and B use
    # kcal/mol and powers of angstrom. Check the emitted units as well.
    data = parm.parm_data
    n = parm.ptr("NTYPES")
    rows = [data["ATOM_TYPE_INDEX"].index(i + 1) for i in range(n)]
    sigma = value(table["sigma"], to_unit="nm")[rows] * 10
    depth = value(table["epsilon"], to_unit="kJ/mol")[rows] / 4.184
    i, j = np.triu_indices(n)
    slots = np.asarray(data["NONBONDED_PARM_INDEX"])[n * i + j] - 1
    assert np.all(slots >= 0)
    a = np.asarray(data["LENNARD_JONES_ACOEF"])[slots]
    b = np.asarray(data["LENNARD_JONES_BCOEF"])[slots]
    size = 0.5 * (sigma[i] + sigma[j])
    factor = 4 * np.sqrt(depth[i] * depth[j])
    active = a > 0
    assert np.count_nonzero(~active) == 14
    da, db = factor * size**12 - a, factor * size**6 - b
    for key, delta, stored in (("a", da, a), ("b", db, b)):
        assert np.all(delta[~active] == 0)
        maximum = np.max(np.abs(delta[active] / stored[active]))
        assert 1e-9 < maximum < 6e-9
        assert lj[key]["max_relative_error"] == pytest.approx(maximum, rel=0, abs=1e-14)
        assert 0 < lj[key]["max_error_fraction"] <= 1

    # At a minimum the reference force vanishes. Use absolute error for both observables.
    minimum = (2 * a[active] / b[active]) ** (1 / 6)
    for ratio in (0.9, 1.0, 1.25):
        r = ratio * minimum
        repulsive = da[active] / r**12
        attractive = db[active] / r**6
        assert np.max(np.abs(repulsive - attractive)) * 4.184 < 1.2e-8
        assert np.max(np.abs((12 * repulsive - 6 * attractive) / r)) * 41.84 < 2.5e-7


@pytest.mark.parametrize("key", ["a", "b"])
def test_small_pair_override_is_rejected_and_identified_in_recorda(
    leap_peptide, tmp_path, key
):
    recorda = pytest.importorskip("recorda")
    journal_path = tmp_path / "rejected.jsonl"
    parm = leap_peptide("ACE ALA NME")
    molsys = msm.build.build_peptide("AceAlaNme")
    path = tmp_path / "oracle.prmtop"
    name = f"LENNARD_JONES_{key.upper()}COEF"
    slot = parm.parm_data["NONBONDED_PARM_INDEX"][1] - 1
    coefficient = parm.parm_data[name][slot]
    replacement = f"{coefficient * (1 + 5e-7):16.8E}"
    before, section = path.read_text().split("%FLAG " + name)
    path.write_text(
        before
        + "%FLAG "
        + name
        + section.replace(f"{coefficient:16.8E}", replacement, 1)
    )
    policy = recorda.CapturePolicy(profiles=["molecular_mechanics"], outputs=True)
    with recorda.session("overrides", path=journal_path, capture_policy=policy):
        with pytest.raises(
            StructuralInconsistencyError, match="pair overrides"
        ) as failure:
            read(molsys, path, return_recorda=True)
    oid = re.search(r"operation_id=([0-9a-f-]+)", str(failure.value.__notes__))[1]
    journal = recorda.inspect_operation(journal_path, oid)
    refusal = journal.operations[0]["outputs"]["rejection"]
    assert refusal["file_sha256"] == sha256(path.read_bytes()).hexdigest()
    assert refusal["family"] == "nonbonded"
    evidence = refusal["lennard_jones"][key]
    assert evidence["amber_type_ids"] == [1, 2]
    assert 4.9e-7 < evidence["max_relative_error"] < 5.1e-7
    assert evidence["max_error_fraction"] > 1
    assert molsys.molecular_mechanics.n_particles is None


def test_live_atom_edits_are_separate_from_the_packed_type_check(leap_peptide):
    parm = leap_peptide("ACE ALA NME")
    molsys = msm.build.build_peptide("AceAlaNme")
    _, first = read(molsys, parm, return_report=True)
    parm.atoms[0].epsilon *= 1.1
    parm.atoms[0].sigma *= 1.01
    table, second = read(molsys, parm, return_report=True)
    assert second["particle_parameters_sha256"] != first["particle_parameters_sha256"]
    assert second["lennard_jones"] == dict(
        first["lennard_jones"], n_atoms_differing_from_types=1
    )
    assert value(table["epsilon"], to_unit="kcal/mol")[0] == pytest.approx(
        parm.atoms[0].epsilon
    )
    assert value(table["sigma"], to_unit="angstrom")[0] == pytest.approx(
        parm.atoms[0].sigma
    )


@pytest.mark.parametrize(
    "fault", ["a", "b", "asymmetry", "index_zero", "index_large", "nan", "diagonal"]
)
def test_zero_pairs_and_invalid_type_tables_are_never_silently_replaced(
    leap_peptide, fault
):
    parm = leap_peptide("ACE SER NME")
    molsys = msm.build.build_peptide("AceSerNme")
    data = parm.parm_data
    indices = data["NONBONDED_PARM_INDEX"]
    if fault in ("a", "b"):
        inactive = parm.LJ_depth.index(0)
        assert inactive + 1 in data["ATOM_TYPE_INDEX"]
        data[f"LENNARD_JONES_{fault.upper()}COEF"][indices[inactive] - 1] = 1e-30
    elif fault == "asymmetry":
        indices[1] = indices[0]
    elif fault == "index_zero":
        indices[0] = 0
    elif fault == "index_large":
        indices[0] = len(data["LENNARD_JONES_ACOEF"]) + 1
    elif fault == "nan":
        data["LENNARD_JONES_BCOEF"][indices[1] - 1] = np.nan
    else:
        data["LENNARD_JONES_ACOEF"][indices[0] - 1] *= 1 + 1e-9
    with pytest.raises(StructuralInconsistencyError):
        read(molsys, parm)


@pytest.mark.parametrize("digits", [8, 12, 16])
def test_declared_precision_controls_the_rounding_allowance(leap_peptide, digits):
    """Encode independent mixtures, then decode the rounded diagonals in ParmEd."""
    from parmed.amber.amberformat import FortranFormat

    from molsysmt.form.parmed_Structure._amber_parameters import check_amber_lj

    parm = leap_peptide("ACE ALA NME")
    rng = np.random.default_rng(762)
    n = parm.ptr("NTYPES")
    i, j = np.tril_indices(n)
    indices = np.asarray(parm.parm_data["NONBONDED_PARM_INDEX"]).reshape(n, n)[i, j]
    np.testing.assert_array_equal(indices, np.arange(1, len(i) + 1))
    for _ in range(200):
        sigma = rng.uniform(0.8, 5.0, n)
        epsilon = rng.uniform(0.001, 0.5, n)
        for letter, power in (("A", 12), ("B", 6)):
            name = f"LENNARD_JONES_{letter}COEF"
            mixed = (
                4
                * np.sqrt(epsilon[i] * epsilon[j])
                * ((sigma[i] + sigma[j]) / 2) ** power
            )
            parm.parm_data[name] = [float(f"{x:.{digits}E}") for x in mixed]
            parm.formats[name] = FortranFormat(f"3E24.{digits}")
        parm.fill_LJ()
        check = check_amber_lj(parm)
        for key in ("a", "b"):
            assert check[key]["max_error_fraction"] <= 1

    # The same perturbation becomes distinguishable at higher precision.
    parm.parm_data["LENNARD_JONES_ACOEF"][1] *= 1 + 1e-10
    fraction = check_amber_lj(parm)["a"]["max_error_fraction"]
    assert (fraction > 1) == (digits > 8)


def test_inert_1012_reference_cannot_hide_a_nonzero_term(dry_pentalanine):
    _, parm = dry_pentalanine
    molsys = msm.build.build_peptide("AceAlaAlaAlaAlaAlaNme")
    parm.parm_data["HBOND_ACOEF"][0] = 1e-30
    with pytest.raises(StructuralInconsistencyError, match="10–12"):
        read(molsys, parm, match_terminal_caps=True)
