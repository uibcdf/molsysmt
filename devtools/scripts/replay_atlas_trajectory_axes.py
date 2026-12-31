"""Check the boundary between legacy full TPRs and externally fitted ATLAS XTCs."""

import argparse
from hashlib import file_digest
from pathlib import Path
from shutil import copyfileobj
from tempfile import TemporaryDirectory
from zipfile import ZipFile

import numpy as np

import molsysmt as msm

_CASES = {
    "2ppp_A": (
        "df1f6b486579b7c2e9997398cfb3ef70d5f6c747ad091d03357ed887a318bef9",
        18198,
        1665,
    ),
    "3kz7_A": (
        "0d581300b4cf15e1e5a8eee35653f2296ab9f845261307d93334cf85c3bd6711",
        21043,
        1904,
    ),
}


def check(path, scratch):
    """Read one replica at a time. Equal counts never establish a correspondence."""
    import MDAnalysis as mda
    from MDAnalysis.coordinates.XTC import XTCReader

    name = path.stem
    digest, full, reduced = _CASES[name]
    with path.open("rb") as stream:
        assert file_digest(stream, "sha256").hexdigest() == digest
    with ZipFile(path) as archive:
        for replica in range(1, 4):
            with TemporaryDirectory(dir=scratch, prefix="molsysmt-atlas-") as work:
                stem = f"{name}_prod_R{replica}"
                tpr = Path(work) / (stem + ".tpr")
                xtc = Path(work) / (stem + "_fit.xtc")
                for member in (tpr, xtc):
                    with (
                        archive.open(member.name) as source,
                        member.open("xb") as output,
                    ):
                        copyfileobj(source, output)
                assert msm.get(tpr, n_atoms=True) == full
                assert not msm.has_attribute(tpr, "atom_name")
                try:
                    msm.convert(tpr, to_form="molsysmt.Topology")
                except OSError as error:
                    assert "version 133 through 140" in str(error)
                else:
                    raise AssertionError(
                        "Reassess TPX 116 support before changing this boundary."
                    )
                assert msm.get(xtc, n_atoms=True, n_structures=True) == [reduced, 10001]
                inventory = mda.Universe(str(tpr), to_guess=())
                protein = inventory.select_atoms("protein")
                assert len(inventory.atoms) == full and len(protein) == reduced
                rows = [10000, 0, 1234, 0]
                series = msm.convert(
                    xtc, to_form="molsysmt.Structures", structure_indices=rows
                )
                xyz = msm.pyunitwizard.get_value(series.coordinates, to_unit="nm")
                times = msm.pyunitwizard.get_value(series.time, to_unit="ps")
                with XTCReader(str(xtc), convert_units=False) as reader:
                    n_frames = len(reader)
                    assert n_frames == 10001
                    for index, source in enumerate(rows):
                        observed = reader[source]
                        np.testing.assert_allclose(
                            xyz[index], observed.positions, atol=1e-5, rtol=0
                        )
                        assert times[index] == observed.time
                        assert int(series.structure_id[index]) == observed.data["step"]
                print(stem, full, reduced, n_frames, "mapping unverified")


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Run this check with assertions enabled.")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", nargs="+", type=Path)
    parser.add_argument("--scratch", type=Path, required=True)
    args = parser.parse_args()
    for source in args.archive:
        check(source, args.scratch)
