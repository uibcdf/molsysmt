from hashlib import sha256
from pathlib import Path

import numpy as np
import pytest

import molsysmt as msm
from molsysmt import pyunitwizard as puw
from molsysmt._private.smonitor import ArgumentError, StructuralAttributeDropWarning

pytest.importorskip("Bio")


@pytest.mark.parametrize(
    "sequence,gap,status",
    [
        ("AlaSerLysPro", {(0, 0): ["MET"]}, "passes_geometry_screen"),
        ("SerLysPro", {(0, 0): ["MET", "ALA"]}, "passes_geometry_screen"),
        ("AlaSer", {(0, 2): ["MET", "ALA"]}, "requires_review"),
        ("AlaAla", {(0, 0): ["ALA", "ALA"]}, None),
    ],
)
def test_terminal_candidates_use_explicit_anchors_and_keep_fixed_atoms(
    sequence, gap, status
):
    source = msm.build.build_peptide(sequence)
    xyz = source.structures.get_coordinates()
    result = msm.build.model_terminal_segment(
        source, gap, anchor_source={"origin": "modeled"}
    )
    report = result["report"]
    if status is not None:
        assert report["status"] == status
    assert report["anchor"]["source"] == {"origin": "modeled"}
    assert report["coordinate_evidence"] == "modeled"
    assert report["trans"].all()
    assert report["geometry"]["cn_distance_within_bounds"].all()
    assert report["chirality"]["sign"].min() == 1
    if status == "requires_review":
        assert "fixed_environment_contacts" in report["reasons"]
    with pytest.warns(StructuralAttributeDropWarning, match="atoms_ff"):
        inserted = msm.build.add_missing_residues(
            source, gap, result["residue_coordinates"]
        )
    mapping = report["atom_map"]["source_to_output_atom_indices"]
    kept = mapping >= 0
    np.testing.assert_array_equal(
        puw.get_value(inserted.structures.get_coordinates(mapping[kept]), to_unit="nm"),
        puw.get_value(xyz, to_unit="nm")[:, kept],
    )
    np.testing.assert_array_equal(
        puw.get_value(source.structures.get_coordinates(), to_unit="nm"),
        puw.get_value(xyz, to_unit="nm"),
    )


def test_reject_internal_site_and_report_incomplete_anchor():
    source = msm.build.build_peptide("AlaSer")
    with pytest.raises(ArgumentError, match="terminal gap"):
        msm.build.model_terminal_segment(source, {(0, 1): ["MET"]})
    source = msm.remove(source, selection='group_index == 0 and atom_name == "CA"')
    result = msm.build.model_terminal_segment(source, {(0, 0): ["MET"]})
    assert result["residue_coordinates"] is None
    assert "unambiguous CA atom" in result["report"]["reasons"][0]


def test_terminal_screen_keeps_contacts_with_untyped_environment_atoms():
    source = msm.build.build_peptide("AlaSerLysPro")
    key = (0, 0)
    gaps = {key: ["MET"]}
    candidate = msm.build.model_terminal_segment(source, gaps)
    assert candidate["report"]["status"] == "passes_geometry_screen"
    point = candidate["residue_coordinates"][key][0]["CB"]
    (atom,) = msm.select(source, selection='group_name == "LYS" and atom_name == "NZ"')
    source.structures.set_coordinates(
        indices=[atom], structure_indices=[0], value=point[None, None]
    )
    known = msm.build.model_terminal_segment(source, gaps)["report"]
    source.topology.atoms.loc[atom, "atom_type"] = None
    unknown = msm.build.model_terminal_segment(source, gaps)["report"]

    mapped = unknown["atom_map"]["source_to_output_atom_indices"][atom]
    assert known["status"] == unknown["status"] == "requires_review"
    assert "contacts_with_unknown_elements" in unknown["reasons"]
    assert unknown["geometry"]["clashes"][
        "unknown_element_contact_atom_indices"
    ].tolist() == [mapped]
    np.testing.assert_array_equal(
        known["fixed_environment_contact_atom_pairs"],
        unknown["fixed_environment_contact_atom_pairs"],
    )
    assert len(unknown["fixed_environment_contact_atom_pairs"]) > 0


def _ideal_flank(sequence, selection):
    """Supply the peptide graph explicitly because Bio.PDB only provides sites."""
    from Bio.PDB.PICIO import read_PIC_seq
    from Bio.Seq import Seq
    from Bio.SeqRecord import SeqRecord

    reference = read_PIC_seq(SeqRecord(Seq(sequence), id="MODEL:A"))
    reference.internal_to_atom_coordinates()
    source = msm.extract(msm.convert(reference), selection=selection)
    assert source.chemical_states is None
    source.chemical_states = msm.ChemicalStates(n_atoms=source.topology.n_atoms)
    source.chemical_states.append_state()
    msm.build.add_missing_bonds(source, in_place=True)
    return source


def test_c_terminal_candidate_on_an_ideal_flank():
    source = _ideal_flank("ASMA", "group_index < 2")
    result = msm.build.model_terminal_segment(source, {(0, 2): ["MET", "ALA"]})
    assert result["report"]["status"] == "passes_geometry_screen", result["report"][
        "reasons"
    ]
    assert result["report"]["terminus"] == "C"
    assert result["report"]["anchor"]["group_index"] == 1


def _crowded_methionine(n_terminal):
    """Place a receiver atom just beyond the initially modeled CG."""
    sequence = "MASL" if n_terminal else "LSMA"
    selection = "group_index >= 2" if n_terminal else "group_index < 2"
    source = _ideal_flank(sequence, selection)
    key = (0, 0 if n_terminal else 2)
    gap = {key: ["MET", "ALA"]}
    clear = msm.build.model_terminal_segment(source, gap, max_attempts=6)
    assert clear["report"]["search"]["stop_reason"] == "no_contacts"
    assert clear["report"]["search"]["passing_candidate_indices"] == [0]
    met = clear["residue_coordinates"][key][0]
    point = met["CG"] + 0.7 * (met["CG"] - met["CB"])
    (obstacle,) = msm.select(
        source, selection='group_name == "LEU" and atom_name == "CD1"'
    )
    source.structures.set_coordinates(
        indices=[obstacle], structure_indices=[0], value=point[None, None]
    )
    return source, gap


@pytest.mark.parametrize("n_terminal", [True, False])
def test_terminal_search_keeps_the_initial_fit_and_rechecks_each_pose(n_terminal):
    source, gap = _crowded_methionine(n_terminal)
    key = next(iter(gap))
    before = puw.get_value(source.structures.coordinates, to_unit="nm").copy()
    fitted = msm.build.model_terminal_segment(source, gap)
    assert set(fitted) == {"residue_coordinates", "report"}
    assert "search" not in fitted["report"]
    assert fitted["report"]["reasons"] == ["fixed_environment_contacts"]
    short = msm.build.model_terminal_segment(source, gap, max_attempts=5)
    assert short["report"]["search"]["passing_candidate_indices"] == []
    assert len(short["candidates"]) == 5
    result = msm.build.model_terminal_segment(
        source, gap, anchor_source={"status": "reconstructed"}, max_attempts=7
    )
    assert result["report"]["status"] == "requires_review"
    search = result["report"]["search"]
    assert search["n_attempts"] == search["max_attempts"] == 7
    assert search["stop_reason"] == "attempt_limit"
    assert search["passing_candidate_indices"] == [5, 6]
    assert len(search["rotamer_reference_sha256"]) == 64
    for index, item in enumerate(result["candidates"]):
        info = item["report"]
        assert item["candidate_index"] == index
        assert info["anchor"]["source"] == {"status": "reconstructed"}
        assert (
            info["trans"].all() and info["geometry"]["cn_distance_within_bounds"].all()
        )
        assert (info["chirality"]["status"] == "l_like").all()
        assert info["engine"] == ("MolSysMT" if index else "Biopython")
        if index:
            assert info["rotamers"][0]["output_group_index"] == key[1]
            assert info["rotamers"][0]["group_name"] == "MET"
        for group, original in zip(
            item["residue_coordinates"][key],
            fitted["residue_coordinates"][key],
            strict=True,
        ):
            for atom in original:
                if index and atom in ("CG", "SD", "CE"):
                    continue
                np.testing.assert_array_equal(
                    puw.get_value(group[atom], to_unit="nm"),
                    puw.get_value(original[atom], to_unit="nm"),
                )
        staged = msm.build.add_missing_residues(
            source, gap, item["residue_coordinates"], return_report=True
        )
        actual = staged["report"]["geometry"]["clashes"]
        np.testing.assert_array_equal(
            actual["clash_atom_pairs"], info["geometry"]["clashes"]["clash_atom_pairs"]
        )
        np.testing.assert_allclose(
            actual["clash_distances"], info["geometry"]["clashes"]["clash_distances"]
        )
        assert (len(actual["clash_atom_pairs"]) == 0) == (index in (5, 6))
        mapping = info["atom_map"]["source_to_output_atom_indices"]
        kept = mapping >= 0
        np.testing.assert_array_equal(
            puw.get_value(
                staged["molecular_system"].structures.coordinates, to_unit="nm"
            )[:, mapping[kept]],
            before[:, kept],
        )
    np.testing.assert_array_equal(
        puw.get_value(source.structures.coordinates, to_unit="nm"), before
    )


def test_terminal_search_records_limits_and_flank_without_repeating_the_fit(
    tmp_path, monkeypatch
):
    recorda = pytest.importorskip("recorda")
    if not hasattr(recorda, "call"):
        pytest.skip("The Recorda development API is required.")
    source, gap = _crowded_methionine(True)
    monkeypatch.setenv("RECORDA_JOURNAL_DIR", str(tmp_path))
    result, view = msm.build.model_terminal_segment(
        source,
        gap,
        anchor_source={"origin": "modeled"},
        max_attempts=30,
        return_recorda=True,
    )
    assert recorda.inspect_operation(view.journal_path, view.operation_id) == view
    assert (
        sum(
            op["name"] == "molsysmt.build.add_missing_residues"
            for op in view.operations
        )
        == 1
    )
    facts = view.operations[0]["outputs"]["terminal_segment"]
    assert facts["anchor_source"] == {"origin": "modeled"}
    assert facts["anchor_group_index"] == 0
    assert facts["max_attempts"] == 30
    assert facts["stop_reason"] == "rotamers_exhausted"
    assert facts["n_attempts"] == len(result["candidates"]) == 24
    assert len(facts["candidates"]) == 16
    assert (
        len(
            {
                item["report"]["rotamers"][0]["rotamer"]
                for item in result["candidates"][1:]
            }
        )
        == 23
    )
    assert (
        facts["rotamer_reference_sha256"]
        == result["report"]["search"]["rotamer_reference_sha256"]
    )
    assert facts["candidates"][0]["n_fixed_contacts"] > 0
    last = facts["candidates"][5]
    assert last["status"] == "passes_geometry_screen"
    assert last["n_fixed_contacts"] == last["n_internal_contacts"] == 0
    assert last["rotamers"][0]["rotamer"] == "ttp"
    policy = recorda.CapturePolicy(profiles=["molecular_preparation"], outputs=False)
    with recorda.session(
        "limited", path=tmp_path / "limited.jsonl", capture_policy=policy
    ):
        single, limited = msm.build.model_terminal_segment(
            source, gap, return_recorda=True
        )
    assert limited.operations[0]["outputs"] == {}
    assert single["report"]["status"] == "requires_review"


def test_terminal_search_reports_unavailable_and_immovable_cases():
    source = msm.build.build_peptide("AlaSer")
    gap = {(0, 0): ["ALA"]}
    for invalid in (0, -1, True, 1.5):
        with pytest.raises(ArgumentError, match="max_attempts"):
            msm.build.model_terminal_segment(source, gap, max_attempts=invalid)
    blocked = msm.build.model_terminal_segment(
        source, gap, max_attempts=5, clash_distance="0.4 nm"
    )
    assert blocked["report"]["search"] == {
        "max_attempts": 5,
        "n_attempts": 1,
        "stop_reason": "no_rotatable_contact",
        "passing_candidate_indices": [],
    }
    source = msm.remove(source, selection='group_index == 0 and atom_name == "CA"')
    missing = msm.build.model_terminal_segment(source, gap, max_attempts=5)
    assert missing["report"]["search"]["stop_reason"] == "candidate_unavailable"
    assert missing["candidates"][0]["residue_coordinates"] is None


@pytest.mark.parametrize("use_1sux", [False, True])
def test_1tcd_dimer_recovers_the_canonical_sequence_and_experimental_coordinates(
    use_1sux,
):
    build = msm.build
    function = build.model_terminal_segment
    raw = msm.convert(msm.systems["TcTIM"]["1tcd.bcif.gz"])
    source = msm.extract(raw, selection='group_type == "amino acid"')
    assert source.topology.n_atoms == 3818
    before = source.structures.get_coordinates()

    def insert(system, gaps, coordinates):
        result = build.add_missing_residues(
            system, gaps, coordinates, return_report=True
        )
        maps.append(result["report"]["atom_map"])
        return result["molecular_system"]

    maps = []
    gap = {(0, 0): ["SER"]}
    candidate = build.get_missing_residue_coordinates_from_template(
        source,
        gap,
        source,
        template_chain_index=1,
    )
    with pytest.warns(StructuralAttributeDropWarning, match="b_factor, occupancy"):
        receiver = insert(source, gap, candidate["residue_coordinates"])
    donor_ser = int(source.topology.chain_groups[1][0])
    original = msm.structure.get_alpha_carbon_chirality(
        source, group_indices=[donor_ser]
    )
    transferred = msm.structure.get_alpha_carbon_chirality(receiver, group_indices=[0])
    assert original["status"].item() == transferred["status"].item() == "l_like"
    np.testing.assert_allclose(
        puw.get_value(transferred["scalar_triple_product"], to_unit="nm**3"),
        puw.get_value(original["scalar_triple_product"], to_unit="nm**3"),
        atol=1e-15,
        rtol=0,
    )
    if use_1sux:
        donor = (
            Path(msm.systems["TcTIM"]["1tcd.bcif.gz"]).parents[1] / "pdb" / "1sux.pdb"
        )
        for chain in (0, 1):
            gap = {(chain, 0): ["ALA"]}
            candidate = build.get_missing_residue_coordinates_from_template(
                receiver,
                gap,
                donor,
                template_chain_index=1,
                flank_size=1,
            )
            receiver = insert(receiver, gap, candidate["residue_coordinates"])
    names = ["MET"] if use_1sux else ["MET", "ALA"]
    gaps = {(index, 0): names for index in (0, 1)}
    payload = {}
    for key, residues in gaps.items():
        provenance = (
            {"source": "1SUX:B", "status": "modeled"}
            if use_1sux
            else {
                "source": "1TCD:B",
                "status": "observed" if key[0] == 1 else "modeled",
            }
        )
        result = function(receiver, {key: residues}, anchor_source=provenance)
        assert result["report"]["status"] == "passes_geometry_screen", result["report"][
            "reasons"
        ]
        assert result["report"]["anchor"]["source"] == provenance
        payload.update(result["residue_coordinates"])
    final = insert(receiver, gaps, payload)
    for chain in (0, 1):
        sequence = msm.convert(
            final,
            selection=f"chain_index == {chain}",
            to_form="string:amino_acids_1",
        )
        assert len(sequence) == 251
        # Digest of the canonical UniProt P52270 sequence without FASTA headers or newlines.
        assert sha256(sequence.encode()).hexdigest() == (
            "2e5af1eb3fc46a4ac6e87af773efae26439c3bd03d196bb2e997f50f31d9b7ce"
        )
    mapped = msm.element.atom.compose_atom_maps(maps)["source_to_output_atom_indices"]
    assert (mapped >= 0).all()
    np.testing.assert_array_equal(
        puw.get_value(final.structures.get_coordinates(mapped), to_unit="nm"),
        puw.get_value(before, to_unit="nm"),
    )
