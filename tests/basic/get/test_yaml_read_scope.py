"""Exercise YAML detection, presence checks and decoding in one public call."""

import numpy as np
import pytest

import molsysmt as msm


@pytest.mark.parametrize("domain", ["structures", "molsys", "topology"])
def test_yaml_read_once_per_operation_and_no_stale_snapshots(
    tmp_path, monkeypatch, domain
):
    yaml = pytest.importorskip("yaml")
    path = tmp_path / f"source.{domain}.yaml"
    full = msm.convert(msm.systems["Trp-Cage"]["1l2y.pdb"], structure_indices=[0, 1, 2])
    source = msm.extract(full, selection=list(range(12)))
    obj = source if domain == "molsys" else getattr(source, domain)
    form = "file:" + domain + "_yaml"
    msm.convert(obj, to_form=form, output_filename=path)
    original = yaml.safe_load
    reads = []

    def count_reads(stream):
        reads.append(stream.name)
        return original(stream)

    monkeypatch.setattr(yaml, "safe_load", count_reads)
    if domain == "topology":
        assert msm.get(path, n_atoms=True) == 12
    else:
        result = msm.get(
            path,
            n_structures=True,
            structure_index=True,
            coordinates=True,
            structure_indices=[2, 0, 2],
            output_type="dictionary",
        )
        assert result["n_structures"] == 3
        assert list(result["structure_index"]) == [2, 0, 2]
        xyz = msm.pyunitwizard.get_value(result["coordinates"], to_unit="nm")
        np.testing.assert_allclose(
            xyz,
            msm.pyunitwizard.get_value(source.structures.coordinates, to_unit="nm")[
                [2, 0, 2]
            ],
        )
    assert len(reads) == 1
    reads.clear()
    assert msm.has_attribute(path, "atom_index")
    assert len(reads) == 1
    reads.clear()
    assert "atom_index" in msm.get_attributes(path)
    assert len(reads) == 1
    reads.clear()
    converted = msm.convert(path, to_form=msm.get_form(obj))
    assert msm.get(converted, n_atoms=True) == 12
    assert len(reads) == 1

    other = msm.extract(source, selection=[0, 1, 2])
    other_path = tmp_path / f"replacement.{domain}.yaml"
    msm.convert(
        other if domain == "molsys" else getattr(other, domain),
        to_form=form,
        output_filename=other_path,
    )
    other_path.replace(path)
    reads.clear()
    assert msm.get(molecular_system=path, n_atoms=True) == 3
    assert len(reads) == 1
