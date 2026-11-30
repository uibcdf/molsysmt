"""Stage a chain and receive a ranked shortlist from an explicit interpreter."""

from hashlib import sha256
from pathlib import Path
from time import monotonic

import numpy as np

from molsysmt import pyunitwizard as puw
from molsysmt._private.smonitor import (
    LibraryNotFoundError,
    StructuralInconsistencyError,
)

from ._loop_provider import run

_CALLER = "molsysmt.build.model_missing_loop"


def sequence(names):
    from molsysmt.element.group import get_1_letter_code_from_name

    return "".join(get_1_letter_code_from_name(name) for name in names)


def stage(directory, source, chain, position, names):
    from molsysmt.basic import convert, extract, select

    groups = [int(index) for index in source.topology.chain_groups[chain]]
    if not source.topology.groups.group_type.iloc[groups].eq("amino acid").all():
        raise StructuralInconsistencyError(
            reason="ProMod3 requires a peptide chain made of amino-acid groups.",
            caller=_CALLER,
        )
    observed = sequence(source.topology.groups.group_name.iloc[groups])
    target = observed[:position] + sequence(names) + observed[position:]
    atoms = select(source, selection=f'chain_index=={chain} and atom_type!="H"')
    template = extract(source, selection=atoms)
    # A PDB with alternate records could select different coordinates on read.
    template.structures.alternate_location = None
    pdb = directory / "observed.pdb"
    convert(template, to_form=str(pdb))
    exported = convert(pdb, to_form="molsysmt.MolSys")
    if (
        list(exported.topology.atoms.atom_name)
        != list(template.topology.atoms.atom_name)
        or list(exported.topology.atoms.group_index)
        != list(template.topology.atoms.group_index)
        or sequence(exported.topology.groups.group_name) != observed
        or len(exported.topology.chain_groups) != 1
    ):
        raise StructuralInconsistencyError(
            reason="PDB export changed the atom or group correspondence.",
            caller=_CALLER,
        )
    exported_xyz = puw.get_value(exported.structures.coordinates, to_unit="angstrom")
    template_xyz = puw.get_value(template.structures.coordinates, to_unit="angstrom")
    if not np.allclose(exported_xyz, template_xyz, atol=0.00051, rtol=0):
        raise StructuralInconsistencyError(
            reason="PDB export changed coordinates beyond its rounding precision.",
            caller=_CALLER,
        )

    return {
        "schema": "molsysmt.promod3_loop_input@1",
        "structure_index": 0,
        "template_pdb_sha256": sha256(pdb.read_bytes()).hexdigest(),
        "chain": chain,
        "position": position,
        "missing": list(names),
        "model_sequence": target,
        "template_sequence": observed[:position]
        + "-" * len(names)
        + observed[position:],
        "export_atom_to_source_atom_indices": list(map(int, atoms)),
        "export_group_to_source_group_indices": groups,
        "environment_n_atoms": source.get_n_atoms(),
        "provider_context": "selected_chain_heavy_atoms",
        "assessment_context": "original_observed_system",
    }


def attempts(directory, python, limit, deadline, progress):
    remaining = deadline - monotonic()
    if remaining <= 0:
        progress["stop_reason"] = "time_budget"
        return
    worker = Path(__file__).with_name("_promod3_loop_worker.py")
    result = run(
        [
            str(python),
            "-I",
            str(worker),
            str(directory),
            str(directory / "result.json"),
            "--limit",
            str(limit),
        ],
        directory,
        remaining,
    )
    if result["status"] == "missing_library":
        raise LibraryNotFoundError(
            result["library"],
            caller=_CALLER,
            message=f"{result['library']} is unavailable in {python}. Use the ProMod3 Conda environment.",
        )
    if result["status"] != "modelled":
        progress["stop_reason"] = result["status"]
        yield {**result, "seed": None}
        return
    if (
        result.get("schema") != "molsysmt.promod3_loop_candidates@1"
        or result.get("plan_sha256")
        != sha256((directory / "plan.json").read_bytes()).hexdigest()
    ):
        progress["stop_reason"] = "provider_error"
        yield {
            "status": "provider_error",
            "message": "The provider result does not match the request.",
            "seed": None,
        }
        return
    rows = result.pop("candidates")
    progress["provider_search"] = result
    progress["software"].update(
        {
            item["name"]: item["version"]
            for item in result["packages"]
            if item["name"] != "python"
        }
    )
    if len(rows) < limit:
        progress["stop_reason"] = "search_exhausted"
    for row in rows:
        yield {
            **{
                key: value
                for key, value in row.items()
                if key != "residue_coordinates_angstrom"
            },
            "status": "modelled",
            "seed": None,
            "residues": row["residue_coordinates_angstrom"],
            "coordinate_unit": "angstrom",
        }
