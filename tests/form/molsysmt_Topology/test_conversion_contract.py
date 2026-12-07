import molsysmt as msm


def test_topology_converts_to_a_topology_only_molsys(builder_pdb_molsys):
    source = builder_pdb_molsys.topology

    output, report = msm.convert(
        source,
        to_form="molsysmt.MolSys",
        return_report=True,
    )

    assert output.topology is not source
    assert output.topology.n_atoms == source.n_atoms
    assert output.structures.n_structures == 0
    assert output.structures.coordinates is None
    assert report.is_exhaustive is True
    assert report.outcome == "equivalent"
