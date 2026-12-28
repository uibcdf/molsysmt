"""Compare full and reduced assignments to independent GROMACS DSSP outputs."""

from hashlib import sha256
from pathlib import Path

import numpy as np
import pytest

import molsysmt as msm

# SHA-256 of each input after the documented chain/cell projection and of the
# corresponding raw gmx dssp output. No GROMACS installation is needed to replay.
_CASES = (
    (
        "Trp-Cage",
        "1l2y",
        None,
        38,
        20,
        "57e835b3170c84557677123f42bdbe945d94fbf09dcb095085298711ce766378",
        "307ec519fc12375c4625750dfef8e8bae4b4473c0f476c46717349a52d8a8a69",
    ),
    (
        "TcTIM",
        "1tcd",
        "B",
        1,
        249,
        "a8ff68d6dd0a27d4f883e6c3ccd0b6dbd5d390c664080a0e748a605a1f31986a",
        "7d7b08637a4dec1c0b6201e2c110acff9fa694ff63e4146f9ce5d2b4b74a4a99",
    ),
    (
        "T4 lysozyme L99A",
        "181l",
        "A",
        1,
        162,
        "5dea832af1745cbf247937acafc7253160e7bab772cda3dd75e43468105d3ba1",
        "76d9fd2dd33ec2c95082f198a2f427469d8cc711e21109bace44ff8e6635206e",
    ),
)


def _project(path, chain):
    lines = Path(path).read_text(encoding="ascii").splitlines(keepends=True)
    if chain is None:
        return "".join(line for line in lines if not line.startswith("CRYST1"))
    return (
        "".join(
            line for line in lines if line.startswith("ATOM  ") and line[21] == chain
        )
        + "END\n"
    )


@pytest.mark.parametrize(
    "system,code,chain,models,groups,source_hash,ref_hash",
    _CASES,
    ids=["1L2Y", "1TCD-B", "181L-A"],
)
def test_gromacs_dssp_assignments(
    system, code, chain, models, groups, source_hash, ref_hash
):
    pytest.importorskip("mdtraj")
    source = _project(msm.systems[system][code + ".pdb"], chain)
    reference = (Path(__file__).with_name("dssp") / (code + ".txt")).read_text(
        encoding="ascii"
    )
    assert sha256(source.encode("ascii")).hexdigest() == source_hash
    assert sha256(reference.encode("ascii")).hexdigest() == ref_hash
    assert set(reference.splitlines()[0]) <= set("HIGEBST~")
    labels = np.asarray([list(row.replace("~", " ")) for row in reference.splitlines()])
    assert labels.shape == (models, groups)
    reduced = {
        "H": "H",
        "I": "H",
        "G": "H",
        "E": "E",
        "B": "E",
        "S": "C",
        "T": "C",
        " ": "C",
    }
    simple = np.asarray([[reduced[c] for c in row] for row in labels])

    mol = msm.convert(source, get_missing_bonds=False)
    alpha = [
        line
        for line in source.splitlines()
        if line.startswith("ATOM  ") and line[12:16].strip() == "CA"
    ]
    assert len(alpha) == models * groups
    names, ids = msm.get(mol, element="group", group_name=True, group_id=True)
    assert names == [line[17:20] for line in alpha[:groups]]
    assert ids == [line[22:26].strip() for line in alpha[:groups]]
    full = msm.structure.get_secondary_structure(
        mol, simplified=False, heavy_mode="off"
    )
    np.testing.assert_array_equal(full, labels)
    np.testing.assert_array_equal(
        msm.structure.get_secondary_structure(mol, heavy_mode="force"), simple
    )
    rows = [models - 1, 0, models - 1]
    subset = [groups - 1, 3, 0, 3]
    projected = msm.structure.get_secondary_structure(
        mol, selection=subset, structure_indices=rows, simplified=False
    )
    np.testing.assert_array_equal(projected, labels[np.ix_(rows, subset)])


@pytest.mark.parametrize(
    "system,code,chain,models,groups,source_hash,ref_hash",
    _CASES,
    ids=["1L2Y", "1TCD-B", "181L-A"],
)
def test_gromacs_dssp_segment_boundaries(
    system, code, chain, models, groups, source_hash, ref_hash
):
    """Compare whole runs to changes of class on the deposited linear chains."""
    pytest.importorskip("mdtraj")
    source = _project(msm.systems[system][code + ".pdb"], chain)
    reference = (Path(__file__).with_name("dssp") / (code + ".txt")).read_text(
        encoding="ascii"
    )
    assert sha256(source.encode("ascii")).hexdigest() == source_hash
    assert sha256(reference.encode("ascii")).hexdigest() == ref_hash
    # The fixture contains one complete linear chain in deposited order.
    molsys = msm.convert(source, get_missing_bonds=True)
    rows = reference.splitlines()
    assert len(rows) == models
    for row, full in enumerate(rows):
        labels = full.translate(str.maketrans("HIGEBST~", "HHHEECCC"))
        assert len(labels) == groups
        starts = [0] + [i for i in range(1, groups) if labels[i] != labels[i - 1]]
        report = msm.structure.get_secondary_structure_segments(
            molsys, structure_indices=row, chemical_state="structure"
        )
        assert report["status"] == "evaluated" and report["structure_index"] == row
        assert len(report["segments"]) == len(starts)
        for start, stop, run in zip(
            starts, starts[1:] + [groups], report["segments"], strict=True
        ):
            assert run["assignment"] == labels[start] and run["complete"]
            assert run["group_indices"] == list(range(start, stop))
            for side, adjacent in [("n", start - 1), ("c", stop)]:
                end = run[side + "_boundary"]
                if adjacent in (-1, groups):
                    assert end["kind"] == "terminus"
                else:
                    assert end == dict(
                        kind="class_change",
                        group_index=adjacent,
                        assignment=labels[adjacent],
                    )
