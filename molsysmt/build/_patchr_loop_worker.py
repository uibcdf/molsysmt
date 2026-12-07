"""Run the qualified PATCHR Boltz-2 profile in an isolated process."""

import argparse
import json
import os
import platform
from hashlib import file_digest, sha256
from importlib.metadata import PackageNotFoundError, version
from math import isfinite
from pathlib import Path

_CHECKPOINT_SHA256 = "090e82ac8c92f5e943fa1b39e7410a44027bea7243c0bbb3caa67a77fc1428e1"
_PROFILE = {
    "backend": "boltz2",
    "precision": "float32",
    "recycling_steps": 1,
    "sampling_steps": 30,
    "inpainting": True,
    "boundary_refinement": True,
    "msa": "empty",
    "custom_kernels": False,
    "max_parallel_samples": 1,
}


def _digest(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def _write_input(directory, plan):
    import gemmi

    structure = gemmi.read_structure(str(directory / "observed.pdb"))
    structure.setup_entities()
    (model,) = structure
    (chain,) = model
    (entity,) = structure.entities
    template_components = gemmi.expand_one_letter_sequence(
        plan["model_sequence"], gemmi.ResidueKind.AA
    )
    modifications = {}
    positions = (
        index
        for index, letter in enumerate(plan["template_sequence"], 1)
        if letter != "-"
    )
    # Use the explicit map even when aligning the observed chain would be ambiguous.
    for residue, position, source_name in zip(
        chain, positions, plan["template_group_names"], strict=True
    ):
        if residue.name != source_name:
            raise ValueError(
                f"PDB export changed the residue identity at position {position}."
            )
        if residue.name != template_components[position - 1]:
            component = gemmi.find_tabulated_residue(residue.name)
            if (
                not component.is_amino_acid()
                or component.is_standard()
                or component.one_letter_code.upper()
                != plan["model_sequence"][position - 1]
            ):
                raise ValueError(
                    f"The template residue at position {position} does not match the insertion plan."
                )
            modifications[position] = residue.name
            template_components[position - 1] = residue.name
        residue.label_seq = position
    entity.full_sequence = template_components

    document = structure.make_mmcif_document()
    block = document.sole_block()
    for category in ("_cell.", "_symmetry."):
        table = block.find_mmcif_category(category)
        if table:
            table.erase()
    (template_chain,) = set(block.find_values("_atom_site.label_asym_id"))
    document.write_file(str(directory / "template.cif"))

    protein = {"id": "A", "sequence": plan["model_sequence"], "msa": "empty"}
    if modifications:
        protein["modifications"] = [
            {"position": position, "ccd": component}
            for position, component in modifications.items()
        ]
    # JSON is valid YAML and can be serialized with the standard library.
    input_path = directory / "gap.yaml"
    input_path.write_text(
        json.dumps(
            {
                "version": 1,
                "sequences": [{"protein": protein}],
                "templates": [
                    {
                        "cif": "template.cif",
                        "chain_id": "A",
                        "template_id": [template_chain],
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    return input_path, modifications


def _check_cache(cache, required_components):
    if not (cache / "boltz2_conf.ckpt").is_file():
        raise FileNotFoundError(f"Missing boltz2_conf.ckpt in {cache}.")
    missing = [
        name
        for name in required_components
        if not (cache / "mols" / f"{name}.pkl").is_file()
    ]
    if missing:
        raise FileNotFoundError(
            f"Missing required CCD entries in {cache / 'mols'}: {', '.join(missing)}."
        )


def _predict(input_path, output, cache, checkpoint, limit, seed):
    from unittest.mock import patch

    import pytorch_lightning as lightning
    import torch
    from boltz import main as boltz_main
    from boltz.data import const
    from boltz.patchr_cli import cli

    class Float32Trainer(lightning.Trainer):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, **{**kwargs, "precision": "32-true"})

    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    arguments = [
        "predict",
        str(input_path),
        "--out_dir",
        str(output),
        "--backend",
        _PROFILE["backend"],
        "--cache",
        str(cache),
        "--checkpoint",
        str(checkpoint),
        "--accelerator",
        "gpu",
        "--devices",
        "1",
        "--recycling_steps",
        str(_PROFILE["recycling_steps"]),
        "--sampling_steps",
        str(_PROFILE["sampling_steps"]),
        "--diffusion_samples",
        str(limit),
        "--max_parallel_samples",
        "1",
        "--num_workers",
        "0",
        "--preprocessing-threads",
        "1",
        "--seed",
        str(seed),
        "--inpainting",
        "--output_format",
        "mmcif",
        "--no_kernels",
    ]
    # Use FP32 and the prepopulated structure assets within this child process.
    with (
        patch.object(lightning, "Trainer", Float32Trainer),
        patch.object(
            boltz_main,
            "download_boltz2",
            lambda path: _check_cache(path, const.canonical_tokens),
        ),
    ):
        cli.main(arguments, standalone_mode=False, prog_name="patchr")


def _read_candidate(predictions, directory, rank, sequence, modifications):
    import gemmi
    import numpy as np

    stem = f"gap_model_{rank}"
    model_path = predictions / f"{stem}.cif"
    pdb_path = predictions / f"{stem}.pdb"
    (model,) = gemmi.read_structure(str(pdb_path))
    (chain,) = model
    if len(chain) != len(sequence) or any(
        chain[position - 1].name != component
        for position, component in modifications.items()
    ):
        raise ValueError(
            "Predicted PDB does not preserve the requested residue identities."
        )
    predicted = []
    for position, residue in enumerate(chain, 1):
        letter = gemmi.find_tabulated_residue(residue.name).one_letter_code
        predicted.append(letter.upper() if position in modifications else letter)
    predicted = "".join(predicted)
    if chain.name != "A" or predicted != sequence:
        raise ValueError("Predicted PDB does not supply the requested full sequence.")
    coordinates = (
        axis
        for res in chain
        for atom in res
        for axis in (atom.pos.x, atom.pos.y, atom.pos.z)
    )
    if not all(map(isfinite, coordinates)):
        raise ValueError("Predicted PDB contains nonfinite coordinates.")

    with np.load(predictions / f"plddt_{stem}.npz", allow_pickle=False) as archive:
        plddt = archive["plddt"]
        if (
            plddt.shape != (len(sequence),)
            or not np.isfinite(plddt).all()
            or np.any((plddt < 0) | (plddt > 1))
        ):
            raise ValueError("Invalid PATCHR per-residue pLDDT.")
        plddt = (100 * plddt).tolist()
    confidence = json.loads(
        (predictions / f"confidence_{stem}.json").read_text(encoding="utf-8")
    )
    score = confidence["confidence_score"]
    if not isfinite(score) or not 0 <= score <= 1:
        raise ValueError("Invalid PATCHR confidence score.")
    pdb_sha256 = _digest(pdb_path)
    pdb_path.rename(directory / f"candidate-{rank}.pdb")
    return {
        "rank": rank,
        "status": "modelled",
        "modelcif_sha256": _digest(model_path),
        "pdb_sha256": pdb_sha256,
        "confidence_score": float(score),
        "plddt": plddt,
    }


def _run(directory, limit, seed):
    try:
        patchr_version = version("patchr")
    except PackageNotFoundError:
        return {"status": "missing_library"}
    if patchr_version != "1.0.0":
        return {
            "status": "provider_error",
            "message": f"PATCHR {patchr_version} is unsupported by this adapter. Use studio-v1.2.7.",
        }

    import torch
    from boltz.data import const

    if not torch.cuda.is_available():
        return {
            "status": "provider_unavailable",
            "message": "PATCHR requires a CUDA GPU visible to the current Conda environment.",
        }
    cache = Path(os.environ.get("BOLTZ_CACHE", "~/.boltz")).expanduser().absolute()
    raw_plan = (directory / "plan.json").read_bytes()
    plan = json.loads(raw_plan)
    input_path, modifications = _write_input(directory, plan)
    try:
        required_components = set(const.canonical_tokens) | set(modifications.values())
        _check_cache(cache, sorted(required_components))
        if _digest(cache / "boltz2_conf.ckpt") != _CHECKPOINT_SHA256:
            raise ValueError("Unexpected SHA-256 for the Boltz-2 structure checkpoint.")
    except (OSError, ValueError) as error:
        return {"status": "provider_assets_unavailable", "message": str(error)}

    output = directory / "outputs"
    checkpoint = directory / "boltz2_conf.ckpt"
    # On a failed load, the upstream CLI can unlink its checkpoint argument.
    checkpoint.symlink_to(cache / "boltz2_conf.ckpt")
    _predict(input_path, output, cache, checkpoint, limit, seed)

    predictions = output / "patchr_results_gap" / "predictions" / "gap"
    rows = []
    for rank in range(limit):
        if not (predictions / f"gap_model_{rank}.cif").is_file():
            continue
        try:
            rows.append(
                _read_candidate(
                    predictions, directory, rank, plan["model_sequence"], modifications
                )
            )
        except (OSError, TypeError, ValueError, KeyError, RuntimeError) as error:
            rows.append(
                {
                    "rank": rank,
                    "status": "invalid_provider_candidate",
                    "message": str(error),
                }
            )

    return {
        "status": "modelled",
        "schema": "molsysmt.patchr_loop_candidates@1",
        "plan_sha256": sha256(raw_plan).hexdigest(),
        "packages": {
            "patchr": patchr_version,
            "torch": torch.__version__,
            "pytorch-lightning": version("pytorch-lightning"),
            "gemmi": version("gemmi"),
        },
        "runtime": {
            "python_version": platform.python_version(),
            "gpu": torch.cuda.get_device_name(0),
            "cuda_version": torch.version.cuda,
            "cuda_compute_capability": list(torch.cuda.get_device_capability(0)),
        },
        "profile": _PROFILE,
        "checkpoint_sha256": _CHECKPOINT_SHA256,
        "input_sha256": {
            "template.cif": _digest(directory / "template.cif"),
            "gap.yaml": _digest(input_path),
        },
        "candidates": rows,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("directory", type=Path)
    parser.add_argument("result", type=Path)
    parser.add_argument("--limit", type=int, required=True)
    parser.add_argument("--seed", type=int, required=True)
    options = parser.parse_args()
    result = _run(options.directory, options.limit, options.seed)
    options.result.write_text(json.dumps(result, allow_nan=False), encoding="utf-8")
