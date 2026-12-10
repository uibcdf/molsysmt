"""
Unit and regression test for the get_sequence_alignment module of the molsysmt package on molsysmt MolSys molecular
systems.
"""

# Import package, test suite, and other packages as needed
import pytest

import molsysmt as msm
from molsysmt import systems

# Distance between atoms in space and time


def test_alignment_can_require_uniqueness_without_changing_default():
    pytest.importorskip("Bio")
    align = msm.topology.get_sequence_alignment
    query = "amino_acids_1:AA"
    reference = "amino_acids_1:AAA"
    with pytest.raises(msm.ArgumentError, match="Several optimal alignments"):
        align(query, reference_molecular_system=reference, alignment_index=None)
    first = align(query, reference_molecular_system=reference, alignment_index=0)
    assert align(query, reference_molecular_system=reference) == first
    assert (
        align(query, reference_molecular_system=reference, alignment_index=1) != first
    )
    assert align(query, reference_molecular_system=query, alignment_index=None) == (
        "AA",
        "AA",
    )


@pytest.mark.parametrize("reverse", [False, True])
def test_report_distinguishes_coverage_from_identity_for_an_exact_fragment(reverse):
    pytest.importorskip("Bio")
    query = "amino_acids_1:ACD"
    reference = "amino_acids_1:MACDE"
    fragment = ("-ACD-", (None, 0, 1, 2, None), 3, 2, 1.0)
    complete = ("MACDE", (0, 1, 2, 3, 4), 5, 0, 0.6)
    if reverse:
        query, reference = reference, query
        fragment, complete = complete, fragment
    report = msm.topology.get_sequence_alignment(
        query, reference_molecular_system=reference, return_report=True
    )
    for side, (aligned, indices, length, gaps, coverage) in (
        ("query", fragment),
        ("reference", complete),
    ):
        assert report[f"aligned_{side}"] == aligned
        assert report[f"{side}_indices"] == indices
        assert report[f"{side}_length"] == length
        assert report[f"{side}_gaps"] == gaps
        assert report[f"{side}_coverage"] == coverage
    assert report["paired_positions"] == report["identical_pairs"] == 3
    assert report["substitutions"] == 0
    assert msm.topology.get_sequence_identity(
        query, reference_molecular_system=reference
    )[0] == (60.0 if reverse else 100.0)


@pytest.mark.parametrize(
    "query, reference, aligned_reference, reference_indices, substitutions",
    [
        ("ACDF", "ACNF", "ACNF", (0, 1, 2, 3), 1),
        ("ACDEFG", "ACDFG", "ACD-FG", (0, 1, 2, None, 3, 4), 0),
    ],
)
def test_report_maps_substitutions_and_internal_gaps(
    query, reference, aligned_reference, reference_indices, substitutions
):
    pytest.importorskip("Bio")
    report = msm.topology.get_sequence_alignment(
        query, reference_molecular_system=reference, return_report=True
    )
    assert (report["aligned_query"], report["aligned_reference"]) == (
        query,
        aligned_reference,
    )
    assert report["query_indices"] == tuple(range(len(query)))
    assert report["reference_indices"] == reference_indices
    assert report["reference_gaps"] == len(query) - len(reference)
    assert report["paired_positions"] == len(reference)
    assert report["substitutions"] == substitutions
    assert report["identical_pairs"] == len(reference) - substitutions


def test_report_describes_one_selected_optimal_alignment(monkeypatch, capsys):
    Align = pytest.importorskip("Bio.Align")

    align = msm.topology.get_sequence_alignment
    options = {"reference_molecular_system": "AAA", "alignment_index": 1}
    aligned = align("AA", **options)
    align("AA", **options, prettyprint=True)
    expected_output = capsys.readouterr().out
    indices = iter((0, 1))
    expected_indices = tuple(
        None if letter == "-" else next(indices) for letter in aligned[0]
    )
    calls = []

    class ObservedAligner(Align.PairwiseAligner):
        def align(self, *args, **kwargs):
            calls.append(args)
            return super().align(*args, **kwargs)

    monkeypatch.setattr(Align, "PairwiseAligner", ObservedAligner)
    report = align("AA", **options, prettyprint=True, return_report=True)
    assert capsys.readouterr().out == expected_output
    assert len(calls) == 1
    assert (report["aligned_query"], report["aligned_reference"]) == aligned
    assert report["query_indices"] == expected_indices
    assert report["reference_indices"] == (0, 1, 2)
    with pytest.raises(msm.ArgumentError, match="Several optimal alignments"):
        align(
            "AA",
            reference_molecular_system="AAA",
            alignment_index=None,
            return_report=True,
        )


def test_get_sequence_alignment_molsysmt_MolSys_1():
    molsys = msm.convert(
        systems["T4 lysozyme L99A"]["181l.h5msm"], to_form="molsysmt.MolSys"
    )
    molsys_2 = msm.convert(
        systems["T4 lysozyme L99A"]["1l17.h5msm"], to_form="molsysmt.MolSys"
    )
    seq, ref_seq = msm.topology.get_sequence_alignment(
        molsys,
        selection='molecule_type=="protein"',
        reference_molecular_system=molsys_2,
        reference_selection='molecule_type=="protein"',
        prettyprint=False,
    )
    seq_true = "MNIFEMLRIDEGLRLKIYKDTEGYYTIGIGHLLTKSPSLNAAKSELDKAIGRNTNGVITKDEAEKLFNQDVDAAVRGILRNAKLKPVYDSLDAVRRAAAINMVFQMGETGVAGFTNSLRMLQQKRWDEAAVNLAKSRWYNQTPNRAKRVITTFRTGTWDAYK--"
    ref_seq_true = "MNVFEMLRIDEGLRLKIYKDTEGYYTIGIGHLLTKSPSLNAAKSELDKAIGRNCNGVITKDEAEKLFNQDVDAAVRGILRNAKLKPVYDSLDAVRRCALINMVFQMGETGVAGFTNSLRMLQQKRWDEAAVNLAKSRWYNQTPNRAKRVITTFRTGTWDAYKNL"
    assert (seq == seq_true) and (ref_seq == ref_seq_true)


def test_get_sequence_alignment_molsysmt_MolSys_2(capsys):
    msm.topology.get_sequence_alignment(
        "AALVRDAVR", reference_molecular_system="EAALFNDAVRQ", prettyprint=True
    )
    captured = capsys.readouterr()
    assert (
        captured.out
        == "-AAL\x1b[1;31;48mV\x1b[m\x1b[1;31;48mR\x1b[mDAVR-\n\n\x1b[1;34;48mE\x1b[mAAL\x1b[1;31;48mF\x1b[m\x1b[1;31;48mN\x1b[mDAVR\x1b[1;34;48mQ\x1b[m\n"
    )


@pytest.mark.network
@pytest.mark.xdist_group("network")
def test_get_sequence_alignment_molsysmt_MolSys_3(capsys):
    import urllib.error

    molsys_X = msm.convert("2NZT")
    molsys_X = msm.remove(molsys_X, selection='molecule_type!="protein"')
    molsys_X_A = msm.extract(molsys_X, selection='chain_name=="A"')
    try:
        molsys_AF = msm.convert("AF-P52789-F1")
    except urllib.error.HTTPError as e:
        pytest.skip(f"AlphaFold API unavailable (HTTP {e.code}): {e.reason}")
    except urllib.error.URLError as e:
        pytest.skip(f"AlphaFold API unreachable: {e.reason}")
    msm.topology.get_sequence_alignment(
        molsys_AF, reference_molecular_system=molsys_X_A, prettyprint=True
    )
    captured = capsys.readouterr()
    assert (
        captured.out
        == "\x1b[1;34;48mM\x1b[m\x1b[1;34;48mI\x1b[m\x1b[1;34;48mA\x1b[m\x1b[1;34;48mS\x1b[m\x1b[1;34;48mH\x1b[m\x1b[1;34;48mL\x1b[m\x1b[1;34;48mL\x1b[m\x1b[1;34;48mA\x1b[m\x1b[1;34;48mY\x1b[m\x1b[1;34;48mF\x1b[m\x1b[1;34;48mF\x1b[m\x1b[1;34;48mT\x1b[m\x1b[1;34;48mE\x1b[m\x1b[1;34;48mL\x1b[m\x1b[1;34;48mN\x1b[m\x1b[1;34;48mH\x1b[mDQVQKVDQYLYHMRLSDETLLEISKRFRKEMEKGLGATTHPTAAVKMLPTFVRSTPDGTEHGEFLALDLGGTNFRVLWVKV\x1b[1;34;48mT\x1b[m\x1b[1;34;48mD\x1b[m\x1b[1;34;48mN\x1b[m\x1b[1;34;48mG\x1b[m\x1b[1;34;48mL\x1b[m\x1b[1;34;48mQ\x1b[m\x1b[1;34;48mK\x1b[mVEMENQIYAIPEDIMRGSGTQLFDHIAECLANFMDKLQIKDKKLPLGFTFSFPCHQTKLDESFLVSWTKGFKSSGVEGRDVVALIRKAIQRRGDFDIDIVAVVNDTVGTMMTCGYDDHNCEIGLIVGTGSNACYMEEMRHIDMVEGDEGRMCINMEWGAFGDDGSLNDIRTEFDQEIDMGSLNPGKQLFEKMISGMYMGELVRLILVKMAKEELLFGGKLSPELLNTGRFETKDISDIEGEKDGIRKAREVLMRLGLDPTQEDCVATHRICQIVSTRSASLCAATLAAVLQRIKENKGEERLRSTIGVDGSVYKKHPHFAKRLHKTVRRLVPGCDVRFLRSEDGSGKGAAMVTAVAYRLADQHRARQKTLEHLQLSHDQLLEVKRRMKVEMERGLSKETHASAPVKMLPTYVC\x1b[1;34;48mA\x1b[m\x1b[1;34;48mT\x1b[m\x1b[1;34;48mP\x1b[m\x1b[1;34;48mD\x1b[m\x1b[1;34;48mG\x1b[m\x1b[1;34;48mT\x1b[m\x1b[1;34;48mE\x1b[m\x1b[1;34;48mK\x1b[mGDFLALDLGGTNFRVLLVRVR\x1b[1;34;48mN\x1b[m\x1b[1;34;48mG\x1b[m\x1b[1;34;48mK\x1b[m\x1b[1;34;48mW\x1b[m\x1b[1;34;48mG\x1b[mGVEMHNKIYAIPQEVMHGTGDELFDHIVQCIADFLEYMGM\x1b[1;34;48mK\x1b[m\x1b[1;34;48mG\x1b[m\x1b[1;34;48mV\x1b[mSLPLGFTFSFPCQQNSLDESILLKWTKGFKASGCEGEDVVTLLKEAIHRR\x1b[1;34;48mE\x1b[m\x1b[1;34;48mE\x1b[m\x1b[1;34;48mF\x1b[mDLDVVAVVNDTVGTMMTCGFEDPHCEVGLIVGTGSNACYMEEMRNVELVEGEEGRMCVNMEWGAFGDNGCLDDFRTEFDVAVDELSLNPGKQRFEKMISGMYLGEIVRNILIDFTKRGLLFRGRISERLKTRGIFETKFLSQIESDCLALLQVRAILQHLGLESTCDDSIIVKEVCTVVARRAAQLCGAGMAAVVDRIRENRGLDALKVTVGVDGTLYKLHPHFAKVMHETVKDLAPKCDVSFLQSEDGSGKGAALITAVACRIRE\x1b[1;34;48mA\x1b[m\x1b[1;34;48mG\x1b[m\x1b[1;34;48mQ\x1b[m\x1b[1;34;48mR\x1b[m\n\n----------------DQVQKVDQYLYHMRLSDETLLEISKRFRKEMEKGLGATTHPTAAVKMLPTFVRSTPDGTEHGEFLALDLGGTNFRVLWVKV-------VEMENQIYAIPEDIMRGSGTQLFDHIAECLANFMDKLQIKDKKLPLGFTFSFPCHQTKLDESFLVSWTKGFKSSGVEGRDVVALIRKAIQRRGDFDIDIVAVVNDTVGTMMTCGYDDHNCEIGLIVGTGSNACYMEEMRHIDMVEGDEGRMCINMEWGAFGDDGSLNDIRTEFDQEIDMGSLNPGKQLFEKMISGMYMGELVRLILVKMAKEELLFGGKLSPELLNTGRFETKDISDIEGEKDGIRKAREVLMRLGLDPTQEDCVATHRICQIVSTRSASLCAATLAAVLQRIKENKGEERLRSTIGVDGSVYKKHPHFAKRLHKTVRRLVPGCDVRFLRSEDGSGKGAAMVTAVAYRLADQHRARQKTLEHLQLSHDQLLEVKRRMKVEMERGLSKETHASAPVKMLPTYVC--------GDFLALDLGGTNFRVLLVRVR-----GVEMHNKIYAIPQEVMHGTGDELFDHIVQCIADFLEYMGM---SLPLGFTFSFPCQQNSLDESILLKWTKGFKASGCEGEDVVTLLKEAIHRR---DLDVVAVVNDTVGTMMTCGFEDPHCEVGLIVGTGSNACYMEEMRNVELVEGEEGRMCVNMEWGAFGDNGCLDDFRTEFDVAVDELSLNPGKQRFEKMISGMYLGEIVRNILIDFTKRGLLFRGRISERLKTRGIFETKFLSQIESDCLALLQVRAILQHLGLESTCDDSIIVKEVCTVVARRAAQLCGAGMAAVVDRIRENRGLDALKVTVGVDGTLYKLHPHFAKVMHETVKDLAPKCDVSFLQSEDGSGKGAALITAVACRIRE----\n"
    )
