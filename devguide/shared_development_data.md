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
