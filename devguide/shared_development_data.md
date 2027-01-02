# Shared development data

Ixtlilton keeps MolSysMT's reusable inputs outside Git under
`/fast_data_2/MolI/molsysmt/local_data`. The site alias
`/storage/ssd-work/MolI` reaches the same storage. The shared group is
`moli-users`. Use setgid directories with mode `2770`, group-readable files
and `umask 0007` when adding material. Use the root from your site profile on
another host. [MolI site profile](https://git.uibcdf.org/MolI/MolI-git/src/branch/main/devguide/entornos/uibcdf/README.md#datos-de-desarrollo-compartidos) ·
[Storage and permissions](https://git.uibcdf.org/MolI/MolI-Infraestructura/issues/2)

## Available inputs

The paths below are relative to `molsysmt/local_data`. Each dataset contains a
`SHA256SUMS` file. The
[tracked manifest](../devtools/data/shared_development_data.sha256) pins the
SHA-256 of each dataset manifest.

| Dataset path | Contents and provenance |
| --- | --- |
| `validation/bindingmt-711-20261202` | The received AMBER OBC2/ACE controls, the positive and negative parameters, the atom maps and the four-structure H5MSM series. Both producer manifests and licenses are in the corresponding subdirectories. [MolSysMT #711](https://git.uibcdf.org/MolI/molsysmt/issues/711) |
| `validation/l99a-prepared-702-20261201` | `181l-accessibility-prepared.zip` with the prepared 4W52 and 4W59 structures, chemical states, atom maps and links to the observed occurrences. [MolSysMT #702](https://git.uibcdf.org/MolI/molsysmt/issues/702#issuecomment-12955) |
| `benchmarks/loop-natural-wall-20261201` | The 1 December loop panel with its RCSB reference structures, selected monomers and staged molecular inputs. The reference inventory records the input structure digests. [MolSysMT #689](https://git.uibcdf.org/MolI/molsysmt/issues/689) |
| `benchmarks/loop-paired-689-20261214` | Twelve [loop generation receipts](development_plan_0_24_0.md#paired-loop-minimization) for 1VII and 1L2Y. Each keeps all graft coordinates, failures and parent links. Reuse them on CPU without installing either generator. Private to `moli-users`. [MolSysMT #689](https://git.uibcdf.org/MolI/molsysmt/issues/689) |
| `benchmarks/steric-radius-746-20261214` | The two prepared TcTIM P52270 fine controls (732 and 1732) for the [steric radius comparison](development_plan_0_24_0.md#steric-radius-sensitivity). The dataset README identifies the TIMs archive, original members and checksums. Restricted to the private `moli-users` group. [MolSysMT #746](https://git.uibcdf.org/MolI/molsysmt/issues/746) |
| `providers/boltz2-patchr-6c161b15` | The Boltz-2 confidence checkpoint and molecular dictionary archive used by the PATCHR benchmark. Both files match the distributor's SHA-256 values. The directory retains the MIT license. [Boltz-2 model distribution](https://huggingface.co/boltz-community/boltz-2) |
| `qualification/0.24/installed-pair-600e76ad4` | The exact MolSysMT Linux ABI3 wheel used for the installed Jupyter checks and its provenance. The receipt identifies the matching wheel in the MolSysViewer shared directory and the receiver commit. [MolSysMT #696](https://git.uibcdf.org/MolI/molsysmt/pulls/696) |
| `qualification/0.25.0-source-attempt-4854d9297dbdce3ea1213eb7045d6860e039c076` | First source run on the earlier 0.25.0 candidate. Retains the original test and resource diagnostics. |
| `qualification/0.25.0-source-candidate-4854d9297dbdce3ea1213eb7045d6860e039c076` | Preliminary source checks, collection and build hashes before the final 0.25.0 revision. |
| `qualification/0.25.0-source-qualification-a1643f633df698094d1283d4069e87c6deb0a9e7` | Source tag 0.25.0 on Linux and Python 3.14. Includes the native extension, scientific checks and full test receipts. |
| `qualification/0.26.0-source-qualification-74b8f4c0a227722660835fbb01ff391c96599c8c` | [0.26.0 source tag](https://git.uibcdf.org/MolI/molsysmt/src/tag/0.26.0) on Linux and Python 3.14. Includes the compiled extension, source and runtime identities, initial failures, full pytest-receptor and JUnit receipts, scientific checks, Sphinx index and supplementary LEaP and quantities results. |
| `qualification/1.0-first-closure-20261221-162e14ade` | Initial conversion audit, consumer and chemical checks for [the first closure checkpoint](release_1_0_status.md#first-closure-checkpoint-under-forgejo-49). |
| `qualification/187l-799-20261227` | [187L donor replay](archive/resolved_proposals/mapped_187l_protein.md). Protein H5MSM with three TRR structures, carrier and trajectory maps, declared peptide state and donor check. |
| `qualification/chemical-interactions-42-43-20261222-6b3d4bc76` | Development wheel, 2,406 installed passes with two optional skips, H5MSM bond column and state association regressions, Recorda checks and replay commands. [MolSysMT #43](https://git.uibcdf.org/MolI/molsysmt/issues/43) and [MolSysMT #42](https://git.uibcdf.org/MolI/molsysmt/issues/42). |
| `qualification/chemistry-29-20261226-e52cc8296` | [Graph conversions](release_1_0_status.md#graph-conversions-and-hydrogen-policy-on-26-december-2026), mapped SMILES and OpenFF comparisons, conformer axes, Recorda checks, reference pages and the Linux Python 3.14.10 source receipts. |
| `qualification/cif-block-771-20261221-0a5e2aef6` | The exact Linux ABI3 wheel exposing CIF block selection, with installed Python 3.14 receipts for the internal and public reader checks. [MolSysMT #771](https://git.uibcdf.org/MolI/molsysmt/issues/771) |
| `qualification/cif-collection-771-20261222-3cf36e507` | The exact Linux ABI3 wheel for the public CIF block and model collection modes, with 32 installed Python 3.14 checks, wheel and import provenance, and the reproducible launcher. [MolSysMT #771](https://git.uibcdf.org/MolI/molsysmt/issues/771) |
| `qualification/cif-projection-771-20270101-b40be6965` | [Installed projection comparison](pending_proposals/native_cif_and_binarycif.md#installed-projection-comparison) with the exact Linux ABI3 wheel, import evidence, pytest-receptor and JUnit results, recovery commands and four three-worker comparisons. |
| `qualification/controls-790-800-20261227-e2b770a25` | [Provider checks](release_1_0_status.md#provider-requests-on-27-december-2026). Six development runs comprising 682 distinct passes, 7QC5 assembly controls, 2DG3 and 1FKB inputs with replay, OpenMM restraints and the mapped 187L guard. |
| `qualification/coordinate-29-780-20261226-534a67d13` | [Coordinate forms and structure series](release_1_0_status.md#coordinate-forms-and-structure-series-on-26-december-2026). Includes the two-particle migration replay, 98-form access audit, 1,328 focused cases, corrected source links, endpoint checks and baselines for #781 and #782. |
| `qualification/declarative-29-20261226-b99c5befb` | [Conversion and access checks](release_1_0_status.md#conversion-and-access-by-form-on-26-december-2026) for YAML files and dictionaries, 99-form inventory, G3P attribution and source receipts with pytest-receptor. |
| `qualification/deposited-29-20261222-047390a3c` | Deposited PDB, mmCIF and BinaryCIF fidelity. Retains the 1,408-test qualification, the earlier editable-extension diagnostic, input hashes and the replay using the pinned CIF wheel's native extension. [MolSysMT #29](https://git.uibcdf.org/MolI/molsysmt/issues/29) |
| `qualification/documentation-scenes-631-20261226-f631d21af` | [Documentation preflight](release_1_0_status.md#documentation-preflight-on-26-december-2026) with offline 1OUT and 2BUK inputs, export and site hashes, source comparisons, focused browser replay and pytest-receptor results for the examples, OpenFF and validators. |
| `qualification/gro-804-20261227-a55951533` | [GRO lipid membership](release_1_0_status.md#gro-lipid-membership-on-27-december-2026). Melcr GRO, TOP and include archive, comparison, tests and rendered reference checks. |
| `qualification/graphics-29-802-20261227-9ec48d0db` | [Graphics projections and CCD checks](release_1_0_status.md#graphics-and-ccd-checks-on-27-december-2026). Four directed runs, XR7 definition and offline replay, rendered pages and fast checks. |
| `qualification/graphs-29-psf-783-20261227-f0ffd7cac` | [Graphs and CHARMM cards](release_1_0_status.md#graphs-and-charmm-cards-on-27-december-2026). NetworkX and RDKit access, PSF/CRD composition, per-route tests, source origins, 1,419 distinct passes, three PyTraj skips and fast checks. |
| `qualification/gromacs-readers-29-20261227-58d7c2ae3` | [Parsed GROMACS topologies](release_1_0_status.md#parsed-gromacs-topologies-on-27-december-2026). Nine direct and public routes, 121 field declarations, iterator and read-only checks, H5MSM, both ParmEd directions, 1,877 distinct passes, four PyTraj skips and fast checks. |
| `qualification/h5msm-29-20261222-de2179c64` | Native H5MSM fidelity, archival compatibility, the rhodopsin PDB plus XTC workflow and the native route comparison. Includes the 350-test receipt, input hashes and replay commands. [MolSysMT #29](https://git.uibcdf.org/MolI/molsysmt/issues/29) |
| `qualification/historical-charge-764-eci-62-20261222-2738e40df` | Replay commands for the original 181L archive audit and Sahoo supplement comparison, 57 focused test receipts, and execution results for the charge tutorial and Common Core. [MolSysMT #764](https://git.uibcdf.org/MolI/molsysmt/issues/764) and [#62](https://git.uibcdf.org/MolI/molsysmt/issues/62). |
| `qualification/ion-inventory-778-779-20261226-3b093053e` | [OpenMM inventory and water replacement](release_1_0_status.md#ion-inventory-and-replacement-on-26-december-2026) with two POPC readbacks, source checksums, label and Recorda controls and the four access routes. MembraneMT retains the CHARMM-GUI input. |
| `qualification/jupyter-696-20261222-1e53e634c` | Combined Build facade and receiver source checks. Includes the merge tree and frozen dependencies, command, JUnit and pytest-receptor receipt for 199 tests. [MolSysMT PR #696](https://git.uibcdf.org/MolI/molsysmt/pulls/696). |
| `qualification/jupyter-696-20261222-8f4fab983` | Focused source integration of the installed receiver against `9f2434b47`. Includes the command, JUnit and pytest-receptor receipt for 130 tests. [MolSysMT PR #696](https://git.uibcdf.org/MolI/molsysmt/pulls/696). |
| `qualification/jupyter-696-full-20261222-43587813c` | Full Linux/Python 3.14 source suite for PR #696, strict HTML and nine rendered form-reference checks. Includes frozen inputs, the tested merge tree, JUnit, pytest-receptor events and the preceding attempt receipts. [MolSysMT PR #696](https://git.uibcdf.org/MolI/molsysmt/pulls/696). |
| `qualification/mdanalysis-29-20261222-d8af4990e` | MDAnalysis Universe and AtomGroup interoperability, 379 passing checks with one optional PyTraj skip, input and runtime hashes, and the direct versus native route comparison. [MolSysMT #29](https://git.uibcdf.org/MolI/molsysmt/issues/29) |
| `qualification/mmcif-reader-pilot-771-20261221` | Reader timing profiles, hardware description and input hashes for [#771](https://git.uibcdf.org/MolI/molsysmt/issues/771). |
| `qualification/mmcif-writer-pilot-771-20261221` | Writer profiles and reference to the paired reader evidence for [#771](https://git.uibcdf.org/MolI/molsysmt/issues/771). |
| `qualification/openff-interoperation-769-20261221-74e4aef40` | OpenFF interoperability baseline and corrected run, provider sources and selection replay for [#769](https://git.uibcdf.org/MolI/molsysmt/issues/769). |
| `qualification/openmm-781-782-mdtraj-29-20261226-c86e15790` | [OpenMM forces and resident MDTraj](release_1_0_status.md#openmm-forces-and-resident-mdtraj-on-26-december-2026). Static POPC control, mapped angular restraints, route-to-test inventory, provenance, 1,728 focused passes and fast gates. |
| `qualification/openmm-construction-29-20261227-0549a8265` | [OpenMM construction and live access](release_1_0_status.md#openmm-construction-and-access-on-27-december-2026). Six directions, 2,651 distinct engineering checks, 76 documentation tests and five rendered references. |
| `qualification/openmm-parmed-29-20261222-54cd56c04` | Selected direct and native routes, 718 passing tests with 48 LEaP skips, exact runtime and input digests, and replay commands for OpenMM and ParmEd interoperation. [MolSysMT #29](https://git.uibcdf.org/MolI/molsysmt/issues/29) |
| `qualification/openmm-system-29-20261227-94d798734` | [OpenMM particle models](release_1_0_status.md#openmm-particle-models-on-27-december-2026). Two routes and three fields, particle and box selections, refusal controls, Recorda, Reference, 462 passes, one PyTraj skip and the combined count. |
| `qualification/parsed-pdb-cif-29-20261227-1d821d0d4` | [Resident Bio.PDB and mmCIF](release_1_0_status.md#parsed-pdb-and-mmcif-on-27-december-2026). Thirteen directions, 94 declarations, both iterator axes, read-only controls, 2,261 passes, five PyTraj skips, Sphinx and fast checks. |
| `qualification/pdb-xyz-29-20261227-dd3534bc2` | [PDB poses and native XYZ projections](release_1_0_status.md#native-xyz-projections-on-27-december-2026). Sixteen focused runs, JUnit results, intake probes and preflight logs for profiles v49 and v50. |
| `qualification/phase-a-49-20261226-8597cc76c` | [Phase A](release_1_0_status.md#phase-a-on-26-december-2026) regression tests for selected structures, controlled MolSysViewer conversion, editable Rust and CIF checks, signature review, scientific certificate and two strict HTML builds. |
| `qualification/rdkit-openff-29-20261222-2a1fd06d6` | 422 passing tests with five skips, the direct and native route comparison, the original defect probe, and the replay for OpenFF metadata, selected SMILES, isotope refusal and Recorda. [MolSysMT #29](https://git.uibcdf.org/MolI/molsysmt/issues/29) |
| `qualification/readiness-49-20261225-bde4e73bb` | [Development audit](release_1_0_status.md#development-audit-on-25-december-2026) with the scientific certificate, selected JUnit results, Convert replay, shared pair check and isolated reproductions of [#775](https://git.uibcdf.org/MolI/molsysmt/issues/775) and [#776](https://git.uibcdf.org/MolI/molsysmt/issues/776). |
| `qualification/rust-editable-767-preflight-e496305053fc2d3cbc035ecb9c5b560fe5dc3107` | Historical editable extension and release profile comparison for [#767](https://git.uibcdf.org/MolI/molsysmt/issues/767). |
| `qualification/rust-editable-767-qualified-e496305053fc2d3cbc035ecb9c5b560fe5dc3107` | Independent build inputs, debug and release logs, and editable profile checks for [#767](https://git.uibcdf.org/MolI/molsysmt/issues/767). |
| `qualification/selection-dispatch-768-20261222` | Qualification of both `select` modes with 638 checks, Recorda coverage and the VMD replay whose inputs and results match the preceding expression receipt. [MolSysMT #768](https://git.uibcdf.org/MolI/molsysmt/issues/768) |
| `qualification/selection-expressions-768-20261222` | Expression translation checks on two atom orderings, the 617-test receipt and independent VMD readback of 28 translated and eight original expressions. [MolSysMT #768](https://git.uibcdf.org/MolI/molsysmt/issues/768) |
| `qualification/selection-indices-768-20261222` | The Python 3.14 selection suite and 18 independent VMD round trips, with the replay script, provider artifact pin, and source hashes. [MolSysMT #768](https://git.uibcdf.org/MolI/molsysmt/issues/768) |
| `qualification/sequence-29-20261226-ecf15cd3c` | [Sequence projections](release_1_0_status.md#sequence-and-inventory-checks-on-26-december-2026) with direct and native comparisons, read counts, form inventories, pytest-receptor events, exact source and replay commands. |
| `qualification/source-tag-preflight-20261221-f2e0d98862944354d9647717126a9103f9887df1` | Preparatory checks for the 0.25.0 source tag. The final source receipt is under a1643f633. |
| `qualification/stabilization-29-49-20261226-95e83a3a9` | [Engineering corrections](release_1_0_status.md#engineering-corrections-on-26-december-2026) with the conversion replay, TOP and TPR comparison, 181L archive audit, L7C correspondence, per-batch pytest-receptor records and reproduction steps. |
| `qualification/technical-audit-49-20261226-46f6e5ad6` | [Engineering audit](release_1_0_status.md#engineering-audit-on-26-december-2026) with the Forgejo inventory, five focused selections, independent conversion and structure-axis probes, YAML read counts and replay instructions. Includes the failing cases. |
| `qualification/top-mdcrd-29-20261227-b2e755550` | [GROMACS TOP and AMBER MDCRD](release_1_0_status.md#gromacs-top-and-amber-mdcrd-on-27-december-2026). Eight direct and public conversion checks, inventory and trajectory queries, read-only contracts, H5MSM, 859 distinct passes, four PyTraj skips and fast checks. |
| `qualification/trajectory-29-20261222-68b8fe04b` | The 319-test trajectory fidelity receipt for XTC, DCD, GRO and MDTraj HDF5. Includes source and native runtime hashes, the replay command and the independent GROMACS readback of the extended GRO control. [MolSysMT #29](https://git.uibcdf.org/MolI/molsysmt/issues/29) |
| `qualification/view-772-773-20261224-80f95425a` | Presentation destinations and View migration checks, including the shared 44-case run on [the integrated revisions](viewers_and_visualization.md#checking-a-coordinated-source-change). |

## Checking the complete inventory

From the repository root, use Python 3.11 or later. This reads every
pinned file, including the large provider checkpoint. It verifies the
manifest before trusting the listed digests and reports unexpected
files or symbolic links. Run it with the receiving user's normal access.

```bash
python - <<'PY'
from hashlib import file_digest
from pathlib import Path
import os

site = Path(os.environ.get("MOLI_DATA_ROOT", "/fast_data_2/MolI"))
root = site / "molsysmt/local_data"
pins = Path("devtools/data/shared_development_data.sha256")
seen = set()

def verify(manifest, base):
    files = []
    for line in manifest.read_text().splitlines():
        digest, name = line.split("  ", 1)
        path = base / name
        if (not path.resolve().is_relative_to(base.resolve())
                or path.is_symlink() or path in seen or not path.is_file()):
            raise ValueError(path)
        with path.open("rb") as stream:
            if file_digest(stream, "sha256").hexdigest() != digest:
                raise ValueError(f"Digest mismatch for {path}")
        seen.add(path)
        files.append(path)
    if not files:
        raise ValueError(f"Empty manifest {manifest}")
    return files

manifests = verify(pins, root)
for manifest in manifests:
    members = verify(manifest, manifest.parent)
    print(manifest.parent.relative_to(root), len(members))
for entry in root.rglob("*"):
    if entry.is_symlink() or (not entry.is_dir() and entry not in seen):
        raise ValueError(f"Unregistered entry {entry}")
print(len(manifests), "datasets,", len(seen) - len(manifests), "payload files")
PY
```

**Observed on 30 December 2026.** After adding the 0.26.0 source receipt,
the original account verified 57 manifests and 1,388 payload files.
The new receipt contains 65 verified files under `moli-users`.

**Observed on 27 December 2026.** Including TOP and MDCRD, verification
covered 47 manifests and 1,063 payload files across 4.26 GiB. All 99
directories used `2770`. Of 1,110 files, 773 used `0640` and 337 used
`0660`. All entries belonged to `moli-users`. The same account verified
the inventory. A second-account check remains independent.

**Observed on 26 December 2026.** Including the graph comparison,
41 manifests and 856 payload files passed verification across 4.25 GiB.
All 93 directories used `2770`. Of the 897 files, 560 used `0640` and
337 used `0660`. All entries belonged to `moli-users`. These checks used
the original account. A second account has yet to repeat the check.

**Observed on 26 December 2026.** With the Phase A receipts included, the
check passed for 36 manifests and 632 payload files, totalling 4.22 GiB.
All 86 directories used `2770`. The 668 files used `0640` or `0660`.
Every entry belonged to `moli-users`. The developer verified the inventory
from the original account. A second account has yet to repeat the check.

**Observed on 25 December 2026.** Eleven earlier qualification datasets
had local manifests without entries in the tracked inventory. Each file
matched its local digest. After adding those entries and the development
audit, all 35 pinned manifests and 609 payload files passed the check
above with no additional files or symlinks. The files totalled 4.22 GiB.
The 84 directories including the root used mode `2770` and the 644 files
used `0640` or `0660`, all under `moli-users`. The replay ran under the
original developer account. Access by a second account remains untested.

### Inputs owned by other components

Use the provider's `local_data` directory under the same site root.
Keep the data with its owner. The dated receipts document which inputs
were checked and how.

| Owner | Relative location | Evidence |
| --- | --- | --- |
| BindingMT | `openplbind-xr7-model-20261227/protein/tp-phi-60.h5msm` | The [#655 cap replay](pending_proposals/capped_peptide_references.md#replaying-the-7la9-control) checks this file against the SHA-256 from the owner's `manifest.json` before and after assignment. |
| BindingMT | `mmgbsa-terminal-controls-20261214` | All 49 files matched the [dry input manifest](development_plan_0_24_0.md#verifying-the-periodic-amber-model). |
| BindingMT | `mmgbsa-solvated-181l-187l-20261215` | All 11 files matched the [initial model receipt](https://git.uibcdf.org/MolI/bindingmt/src/commit/de20049f73cdd905bb04e244480a4bed2febc125/devguide/validation/data/free_energy_solvated_2026-12-15/README.md). |
| BindingMT | `validation-data-2026-12-04/retained-runs/site-interface-9442a721.wtoSuH/mapped-t1` | The three 2PK4 charge-audit artifacts matched the owner manifest in `validation-data-2026-12-04/manifest.json`. The [replay](development_plan_0_24_0.md#auditing-historical-charge-assignments) checks their original assignment and projection by atom. |
| BindingMT | `redocking-panel-0.4.0-20261201` and `validation-data-2026-12-04/retained-runs/bindingmt-panel-040.xVerSV` | The [panel charge replay](development_plan_0_24_0.md#verifying-the-bindingmt-panel-carriers) uses the original preparations, archived rows and retained carriers. The two owner manifests pin the bytes used by the audit. |
| MolSysViewer | `qualification/0.25/wheels/installed-pair` | The wheel at `2a85400f` matched the SHA-256 in `wheel-provenance.json` for the earlier installed pair. |

The [mechanics handoff](development_plan_0_24_0.md#resume-on-16-december-2026)
can run without these inputs. Historical external replays may need
additional provider data, permissions or published consumer code. The
inventory check covers registered MolSysMT datasets. It cannot certify
every historical experiment or unpublished work in sibling repositories.

## Verifying and using a dataset

Run these commands from the repository root. Set `MOLI_DATA_ROOT` if your site
mounts the MolI area at a different location.

```bash
repo_root=$PWD
data_root=${MOLI_DATA_ROOT:-/fast_data_2/MolI}/molsysmt/local_data
dataset=validation/bindingmt-711-20261202

(
    set -euo pipefail
    cd "$data_root"
    awk -v manifest="$dataset/SHA256SUMS" '$2 == manifest { print }' \
        "$repo_root/devtools/data/shared_development_data.sha256" |
        sha256sum --check --strict -
    cd "$dataset"
    sha256sum --check --strict SHA256SUMS
)
```

For the AMBER control, pass the verified input directories to
`devtools/scripts/verify_amber_obc2_ace_control.py`. The third argument is the
report path in your private run directory.

```bash
run_dir=$(mktemp -d "${TMPDIR:-/tmp}/molsysmt-amber-controls.XXXXXXXX")
python devtools/scripts/verify_amber_obc2_ace_control.py \
    "$data_root/$dataset/controls" "$data_root/$dataset/series" \
    "$run_dir/verification.json"
```

Open the shared files as input. Write extracted archives, modified inputs,
working caches and results in a local run directory. Use private disk-backed
scratch for large runs. The fixtures used by the default suite and the
bundled MolSysMT demo systems remain in Git.

For PATCHR, verify `providers/boltz2-patchr-6c161b15` using the same procedure.
Prepare a private Boltz cache before running MolSysMT. The worker checks
the extracted CCD entries for canonical residues and any observed modified
residues used in the input. The following command also stages SEP and TPO
for the 1ATP control.

```bash
assets="$data_root/providers/boltz2-patchr-6c161b15"
export BOLTZ_CACHE="$run_dir/boltz"
mkdir -p "$BOLTZ_CACHE"
ln -s "$assets/boltz2_conf.ckpt" "$assets/mols.tar" "$BOLTZ_CACHE/"
components=(ALA ARG ASN ASP CYS GLN GLU GLY HIS ILE LEU LYS MET PHE PRO SER THR TRP TYR UNK VAL SEP TPO)
members=()
for component in "${components[@]}"; do
    members+=("mols/$component.pkl")
done
tar -xf "$assets/mols.tar" -C "$BOLTZ_CACHE" -- "${members[@]}"
```

To reproduce the installed Jupyter run, verify
`qualification/0.24/installed-pair-600e76ad4` and open its
`wheel-provenance.json`. Verify the MolSysViewer wheel under the same
site root using the SHA-256 from that receipt. Install the pair into your
own Python 3.14 environment. Use the receiver Git revision from the
receipt and the wheel procedure in the [Jupyter receiver PR](https://git.uibcdf.org/MolI/molsysmt/pulls/696).

## Adding a dataset

Choose a revision-specific directory under `local_data`. Record the producer
revision, original source, redistribution terms and how the data is used.
Preserve producer checksums and license files. Generate the dataset's
`SHA256SUMS` using relative paths, verify it after transfer and pin its digest
in the tracked manifest. Retain earlier revisions that the developer guide or
an active validation references. Use a fresh copy whenever a consumer writes
to an input.

Follow the [resource lifecycle guide](local_resource_lifecycle.md) to place
and retire disposable environments and caches. Store a retained receipt
alongside the inputs when it supports a reproducible check.
