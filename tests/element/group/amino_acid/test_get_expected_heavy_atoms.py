from molsysmt.element.group.amino_acid import get_expected_heavy_atoms


def test_isoleucine_uses_internal_cd1_and_honors_observed_cd_and_terminal_atoms():
    backbone = ["N", "CA", "C", "O"]
    internal = set(backbone + ["CB", "CG1", "CG2", "CD1"])
    assert get_expected_heavy_atoms("ILE", backbone) == internal
    assert get_expected_heavy_atoms("ILE", backbone + ["CD1"]) == internal
    assert get_expected_heavy_atoms("ILE", backbone + ["OXT"]) == internal | {"OXT"}
    assert get_expected_heavy_atoms("ILE", backbone + ["CD"]) == (
        internal - {"CD1"}
    ) | {"CD"}
    assert get_expected_heavy_atoms("ILE", backbone + ["CD", "CD1"]) is None


def test_modified_residues_use_exact_templates():
    assert "SE" in get_expected_heavy_atoms("MSE", ["N", "CA"])
    assert "P" in get_expected_heavy_atoms("SEP", ["N", "CA", "OG"])
    assert get_expected_heavy_atoms("MSE", ["N", "CA", "SD"]) is None
    assert get_expected_heavy_atoms("SEP", ["N", "CA", "CB", "OG1"]) is None
    assert {"P", "O1P", "CG2"} <= get_expected_heavy_atoms("TPO", ["N", "CA"])
    assert {"NZ", "CH1", "CH2"} <= get_expected_heavy_atoms("MLY", ["N", "CA"])
    assert get_expected_heavy_atoms("PTR", ["N", "CA"]) is None


def test_supported_protonation_variant_keeps_its_exact_template():
    expected = get_expected_heavy_atoms("HID", naming_scheme="amber")
    assert expected is not None
    assert {"ND1", "NE2"} <= expected
