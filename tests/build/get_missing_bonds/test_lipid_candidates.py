"""Exercise lipid N-H and C-N candidates against the public distance fallback."""

import pytest

import molsysmt as msm


def _lipid(tmp_path, atoms):
    path = tmp_path / "headgroup.gro"
    rows = [
        f"{1:5d}{'POPC':<5s}{name:>5s}{i:5d}{x:8.3f}{y:8.3f}{z:8.3f}\n"
        for i, (name, x, y, z) in enumerate(atoms, 1)
    ]
    path.write_text(f"Headgroup\n{len(rows)}\n" + "".join(rows) + "8 8 8\n")
    return path


@pytest.mark.parametrize("partner,limit", [("C12", 0.171), ("H12A", 0.121)])
@pytest.mark.parametrize("reverse", [True, False])
@pytest.mark.parametrize("offset", [-0.001, 0.001])
def test_lipid_nitrogen_limits_are_symmetric(tmp_path, partner, limit, reverse, offset):
    atoms = [("N", 0, 0, 0), (partner, limit + offset, 0, 0)]
    path = _lipid(tmp_path, atoms[::-1] if reverse else atoms)
    system = msm.convert(path, get_missing_bonds=False)
    expected = [[0, 1]] if offset < 0 else []
    assert msm.build.get_missing_bonds(system, pbc=False) == expected
    assert (
        msm.build.get_missing_bonds(system, max_bond_length="100 pm", pbc=False) == []
    )
    assert msm.get(system, n_bonds=True) == 0


def test_nearby_choline_hydrogen_is_only_attached_to_carbon(
    tmp_path, monkeypatch, capsys
):
    recorda = pytest.importorskip("recorda")
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path))
    # A C-H bond next to N-C, with N-H inside the default search radius.
    path = _lipid(
        tmp_path, [("N", 0, 0, 0), ("C14", 0.151, 0, 0), ("H14B", 0.170, 0.103, 0)]
    )
    system, receipt = msm.convert(path, return_recorda=True)
    assert msm.get(system, element="bond", bonded_atom_pairs=True) == [[0, 1], [1, 2]]
    assert msm.get(system, element="bond", bond_evidence=True) == ["inferred"] * 2
    assert msm.get(system, connectivity_completeness=True) == "partial"
    assert "No max bond length" not in capsys.readouterr().out
    result = recorda.inspect_operation(receipt.journal_path, receipt.operation_id)
    (facts,) = [
        leg["gro_read"]
        for leg in result.operations[0]["outputs"]["conversion_path"]
        if "gro_read" in leg
    ]
    assert facts["lipid_nitrogen_pair_limits_nm"] == pytest.approx(
        {"N-H": 0.121, "N-C": 0.171}
    )
    assert facts["inferred_bond_count"] == 2
