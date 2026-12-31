"""Compare the archived 187L AMBER assignments by particle and carrier atom."""

import json
import sys
from hashlib import sha256
from pathlib import Path

import numpy as np

import molsysmt as msm

_SETS = {
    "observed": (
        "mmgbsa-observed-181l-187l-20261214",
        "97a52eddaeec8c51d4018bb02503f4a27a770dc14116e017279a5a075dbae425",
    ),
    "full": (
        "mmgbsa-terminal-controls-20261214",
        "7d1d25ece7eb0af2983eb5e086cfc001e545ded97b8716803a83bfabf87bf31a",
    ),
    "static": (
        "mmgbsa-static-181l-187l-20261215",
        "f1e3f3f2b574b32f04e53def290944aa1f701e828c8e01b847a9256be2702041",
    ),
}


def _verified(root, dataset, name):
    directory, pin = _SETS[dataset]
    base = root / directory
    manifest = (base / "SHA256SUMS").read_bytes()
    assert sha256(manifest).hexdigest() == pin
    entries = {
        str(Path(path)): digest
        for digest, path in (
            line.split("  ", 1) for line in manifest.decode().splitlines()
        )
    }
    path = base / name
    assert sha256(path.read_bytes()).hexdigest() == entries[name], path
    return path


def _assigned_charges(system):
    import openmm
    from openmm import unit

    (force,) = [f for f in system.getForces() if isinstance(f, openmm.NonbondedForce)]
    return np.array(
        [
            force.getParticleParameters(i)[0].value_in_unit(unit.elementary_charge)
            for i in range(force.getNumParticles())
        ]
    )


def audit(root, profile):
    """Keep absent H5MSM assignments separate from externally supplied parameters."""
    import parmed

    base = "187L" if profile == "observed" else "parents/187L"
    source = _verified(root, profile, f"{base}/carrier.h5msm")
    paths = [
        source,
        _verified(root, "full", f"hydrogen/{profile}/187L/hydrogens.h5msm"),
        _verified(root, "static", f"static/{profile}/187L/relaxed.h5msm"),
        _verified(root, "static", f"engines/{profile}/187L/decoded.h5msm"),
    ]
    carrier = msm.h5msm.read(source)
    names = msm.get(carrier, element="atom", atom_name=True, atom_id=True)
    for path in paths:
        stored = msm.h5msm.read(path)
        assert msm.get(stored, element="atom", atom_name=True, atom_id=True) == names
        mm = stored.molecular_mechanics
        assert mm.partial_charge is None and not mm.n_parameter_sets
        assert mm.particle_parameters is None
    preparation = json.loads(
        _verified(root, profile, f"{base}/preparation.json").read_bytes()
    )
    imports = json.loads(_verified(root, profile, f"{base}/models.json").read_bytes())[
        "imports"
    ]
    assert (
        sha256(source.read_bytes()).hexdigest()
        == preparation["input_sha256"]["carrier"]
    )
    roles = {
        "complex": "complex",
        "receptor": "derived/partner_1",
        "ligand": "derived/partner_2",
    }
    by_atom = np.full(len(names[0]), np.nan)
    partners = []
    errors = {}
    for role, stem in roles.items():
        path = _verified(root, profile, f"{base}/{stem}.prmtop")
        atom_map = preparation["atom_maps"][role]
        model = msm.third_party.openmm.amber.import_amber_model(carrier, path, atom_map)
        report = model["report"]
        assert report["atom_map_sha256"] == imports[role]["atom_map_sha256"]
        assert report["topology_sha256"] == preparation["input_sha256"][role]
        positions = np.asarray(atom_map["output_to_source_atom_indices"])
        expected = np.array([a.charge for a in parmed.load_file(str(path)).atoms])
        observed = _assigned_charges(model["system"])
        np.testing.assert_allclose(observed, expected, atol=1e-10, rtol=0)
        errors[role] = float(np.max(np.abs(observed - expected)))
        if role == "complex":
            by_atom[positions] = expected
            assert np.isfinite(by_atom).all()
        else:
            partners.extend(positions)
            np.testing.assert_allclose(observed, by_atom[positions], atol=1e-10, rtol=0)
    assert sorted(partners) == list(range(len(by_atom)))
    return {
        "profile": profile,
        "carriers_without_charges": len(paths),
        "source_atoms": len(by_atom),
        "max_error_e": errors,
    }


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Run the audit with assertions enabled.")
    for name in ("observed", "full"):
        print(json.dumps(audit(Path(sys.argv[1]), name)))
