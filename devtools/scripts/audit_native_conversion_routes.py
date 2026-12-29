"""Inventory native two-step paths and compare selected routes on a common source.

The inventory identifies graph paths only. The optional pilot runs specific
conversions through the public API and checks the results against the source.
"""

import argparse
import json
import sys
from pathlib import Path
from statistics import median
from time import perf_counter_ns

HUBS = (
    "molsysmt.MolSys",
    "molsysmt.Topology",
    "molsysmt.ChemicalStates",
    "molsysmt.Structures",
)


def possible_hubs(graph):
    """Return only non-native, non-identity edges, including those without a path."""
    return {
        (source, target): [
            hub for hub in HUBS if (source, hub) in graph and (hub, target) in graph
        ]
        for source, target in sorted(graph)
        if source != target
        and not source.startswith("molsysmt.")
        and not target.startswith("molsysmt.")
    }


def inventory(graph):
    paths = possible_hubs(graph)
    return dict(
        declared=len(graph),
        external=len(paths),
        with_native_path=sum(bool(v) for v in paths.values()),
        by_hub={hub: sum(hub in v for v in paths.values()) for hub in HUBS},
        routes=[
            dict(source=s, target=t, possible_hubs=h) for (s, t), h in paths.items()
        ],
    )


def _measure(function, repetitions):
    import tracemalloc

    function()
    times = []
    for _ in range(repetitions):
        start = perf_counter_ns()
        result = function()
        times.append((perf_counter_ns() - start) / 1e6)
        del result
    tracemalloc.start()
    try:
        result = function()
        _, peak = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()
    return result, dict(median_ms=round(median(times), 3), python_peak_bytes=peak)


def _pose_facts(item, source, indices):
    import numpy as np
    from openmm import unit

    positions = np.array(item.positions.value_in_unit(unit.nanometer))
    labels = [(atom.name, atom.residue.name) for atom in item.topology.atoms()]
    expected = [
        (source.topology.atom(i).name, source.topology.atom(i).residue.name)
        for i in indices
    ]
    selected = {index: i for i, index in enumerate(indices)}
    expected_bonds = {
        tuple(sorted((selected[a.index], selected[b.index])))
        for a, b in source.topology.bonds
        if a.index in selected and b.index in selected
    }
    actual_bonds = {tuple(sorted((a.index, b.index))) for a, b in item.topology.bonds()}
    reference = source.xyz[0, indices]
    box = item.topology.getPeriodicBoxVectors()
    basis = source.unitcell_vectors
    cell_matches = (box is None and basis is None) or (
        box is not None
        and basis is not None
        and np.allclose(box.value_in_unit(unit.nanometer), basis[0], rtol=0, atol=1e-6)
    )
    atoms = list(item.topology.atoms())
    atom_ids = [str(a.id) for a in atoms]
    source_ids = [str(source.topology.atom(i).serial) for i in indices]
    return dict(
        atom_ids_match=atom_ids == source_ids
        if all(source.topology.atom(i).serial is not None for i in indices)
        else None,
        chain_ids_match=[a.residue.chain.id for a in atoms]
        == [source.topology.atom(i).residue.chain.chain_id for i in indices],
        labels_match=labels == expected,
        bonds_match=expected_bonds == actual_bonds,
        box_matches=bool(cell_matches),
        coordinates_exact=np.array_equal(reference, positions),
        max_coordinate_error_nm=float(np.max(np.abs(reference - positions)))
        if reference.shape == positions.shape
        else None,
    )


def _verify_xtc_samples(item, serials, xyz, times, boxes):
    """Check atom correspondence and the requested structure order independently."""
    import numpy as np

    actual = [str(a.serial) for a in item.topology.atoms]
    if actual != serials:
        raise ValueError("PDB atom serials changed or were reordered.")
    np.testing.assert_array_equal(item.xyz, xyz)
    np.testing.assert_array_equal(item.time, times)
    np.testing.assert_allclose(item.unitcell_vectors, boxes, atol=1e-6, rtol=0)


def pdb_xtc_pilot(repetitions):
    """Measure selected rhodopsin samples against the original PDB and XTC axes."""
    import platform

    import mdtraj as md
    import numpy as np

    import molsysmt as msm

    files = msm.systems["rhodopsin"]
    pdb, xtc = (str(files[key]) for key in ("md_1u19.pdb", "md_1u19.xtc"))
    top = md.load_topology(pdb)
    indices = np.arange(0, top.n_atoms, 2)
    order = [2, 0, 2]
    options = dict(selection=indices[::-1].tolist(), structure_indices=order)
    serials = [str(top.atom(int(i)).serial) for i in indices]
    with md.open(xtc) as reader:
        xyz, times, _, boxes = reader.read(n_frames=max(order) + 1)
    target = "mdtraj.Trajectory"

    def public():
        return msm.convert([pdb, xtc], to_form=target, **options)

    def staged():
        return msm.convert(msm.convert([pdb, xtc], **options), to_form=target)

    def mdtraj_load_all():
        return md.load_xtc(xtc, top=pdb, atom_indices=indices)[order]

    routes = {}
    for route in (public, staged, mdtraj_load_all):
        result, cost = _measure(route, repetitions)
        _verify_xtc_samples(
            result, serials, xyz[order][:, indices], times[order], boxes[order]
        )
        routes[route.__name__] = cost
    return dict(
        python=platform.python_version(),
        mdtraj=md.__version__,
        repetitions=repetitions,
        n_atoms=top.n_atoms,
        n_retained=len(indices),
        structure_indices=order,
        routes=routes,
    )


def pilot(repetitions):
    import platform

    import mdtraj
    import openmm

    import molsysmt as msm

    source = msm.convert(
        msm.systems["pentalanine"]["traj_pentalanine.h5msm"],
        to_form="mdtraj.Trajectory",
        structure_indices=[0],
    )
    # Deliberately distinguish atom identifiers from positions. A missing or
    # repeated serial cannot witness whether a route regenerated identifiers.
    for atom in source.topology.atoms:
        atom.serial = 901 + 3 * atom.index
    for chain in source.topology.chains:
        chain.chain_id = chr(ord("K") + chain.index)
    expected = source.xyz.copy()
    selection = list(reversed(range(source.n_atoms)))
    targets = {
        "openmm.Modeller": None,
        "pdbfixer.PDBFixer": None,
        "string:amino_acids_1": "AAAAA",
        "string:amino_acids_3": "AceAlaAlaAlaAlaAlaNme",
        "biopython.Seq": "AAAAA",
        "biopython.SeqRecord": "AAAAA",
    }
    rows = []
    for target, sequence in targets.items():
        routes = [(None, {}), ("molsysmt.MolSys", {})]
        if sequence is not None:
            routes.append(("molsysmt.Topology", {}))
        if target == "pdbfixer.PDBFixer":
            # Preserve the default comparison alongside the explicit ID policy.
            routes.append(("molsysmt.MolSys", {"pdb_chain_id": "chain_id"}))
        for hub, options in routes:
            route = dict(target=target, via=hub, output_options=options)

            def run(hub=hub, target=target, options=options):
                if hub is None:
                    return msm.convert(source, to_form=target, selection=selection)
                return msm.convert(
                    msm.convert(source, to_form=hub, selection=selection),
                    to_form=target,
                    **options,
                )

            try:
                result, metrics = _measure(run, repetitions)
                facts = (
                    _pose_facts(result, source, sorted(selection))
                    if sequence is None
                    else dict(
                        sequence_matches=str(getattr(result, "seq", result)) == sequence
                    )
                )
                rows.append({**route, **metrics, **facts})
            except Exception as error:
                rows.append(
                    {**route, "error": type(error).__name__, "detail": str(error)[:300]}
                )
            if (
                not (source.xyz == expected).all()
                or any(
                    atom.serial != 901 + 3 * atom.index
                    for atom in source.topology.atoms
                )
                or any(
                    chain.chain_id != chr(ord("K") + chain.index)
                    for chain in source.topology.chains
                )
            ):
                raise RuntimeError(
                    "Conversion modified the trajectory used for subsequent routes."
                )
    return dict(
        source="mdtraj.Trajectory",
        fixture="traj_pentalanine.h5msm",
        structure_index=0,
        selection="all atoms reversed",
        identifiers="synthetic atom serials 901 + 3*i and chain labels from K",
        atoms=source.n_atoms,
        repetitions=repetitions,
        python=platform.python_version(),
        mdtraj=mdtraj.__version__,
        openmm=openmm.__version__,
        rows=rows,
    )


def trajectory_metadata_pilot(repetitions):
    """Compare path and borrowed-reader queries and count actual provider rows."""
    from unittest.mock import MagicMock

    import mdtraj as md
    import numpy as np

    import molsysmt as msm
    from molsysmt import pyunitwizard as puw
    from molsysmt._private.backend_output import silence_backend_stdout

    paths = {
        "xtc": msm.systems["rhodopsin"]["md_1u19.xtc"],
        "dcd": Path(msm.__file__).parent
        / "data/dcd/traj_chicken_villin_HP35_solvated.dcd",
    }
    result = {}
    rows = [2, 0, 2]
    for fmt, path in paths.items():
        fields = {"box": True}
        if fmt == "xtc":
            fields.update(time=True, structure_id=True)

        def query(item, fields=fields):
            return msm.get(
                item, structure_indices=rows, output_type="dictionary", **fields
            )

        with silence_backend_stdout(), md.open(str(path)) as handle:
            original = handle.read(n_frames=3)
            handle.seek(1)
            entry = result[fmt] = dict(
                source_structures=len(handle), source_atoms=original[0].shape[1]
            )
            for label, item in (("reader", handle), ("path", str(path))):
                actual, entry[label] = _measure(
                    lambda item=item: query(item), repetitions
                )
                if handle.tell() != 1:
                    raise ValueError("The metadata query moved the reader.")
                box = puw.get_value(actual["box"], to_unit="nm")
                if fmt == "xtc":
                    np.testing.assert_allclose(box, original[3][rows], atol=1e-6)
                    np.testing.assert_allclose(
                        puw.get_value(actual["time"], to_unit="ps"), original[1][rows]
                    )
                    np.testing.assert_array_equal(
                        actual["structure_id"], original[2][rows].astype(str)
                    )
                else:
                    values = md.utils.box_vectors_to_lengths_and_angles(
                        *box.transpose(1, 0, 2)
                    )
                    lengths = np.column_stack(values[:3])
                    angles = np.column_stack(values[3:])
                    np.testing.assert_allclose(
                        lengths * 10, original[1][rows], atol=2e-5
                    )
                    np.testing.assert_allclose(angles, original[2][rows], atol=3e-5)

            # Use the original Cython reader for timing. In a separate call,
            # count what read() delivers across the provider boundary.
            reads = []

            def observed(*args, reads=reads, **kwargs):
                start = handle.tell()
                block = handle.read(*args, **kwargs)
                reads.append((start, len(block[0]), block[0].nbytes))
                return block

            proxy = MagicMock(spec=type(handle), wraps=handle)
            proxy.__len__.return_value = len(handle)
            proxy.read.side_effect = observed
            query(proxy)
            if not reads or handle.tell() != 1:
                raise ValueError("Expected a fresh read with cursor restoration.")
            entry["reader"].update(
                source_intervals=[[start, count] for start, count, _ in reads],
                structures_returned=sum(count for _, count, _ in reads),
                coordinate_bytes_returned=sum(size for _, _, size in reads),
            )
    return result


def _resident_examples():
    """Make labels distinct from positions and every structure distinguishable."""
    from io import StringIO

    import MDAnalysis as mda
    import mdtraj as md
    import numpy as np
    from openmm import Vec3, app, unit

    top = app.Topology()
    c = top.addChain("Z")
    groups = [top.addResidue("LIG", c, id="13"), top.addResidue("LIG", c, id="20")]
    atoms = [
        top.addAtom(
            "A" + str(i), e, groups[i // 2], id=str(901 + 3 * i), formalCharge=q
        )
        for i, (e, q) in enumerate(
            zip(
                [
                    app.element.oxygen,
                    app.element.carbon,
                    app.element.nitrogen,
                    app.element.carbon,
                ],
                [-1, 0, 1, None],
                strict=True,
            )
        )
    ]
    top.addBond(atoms[0], atoms[1], type=app.Single, order=1)
    top.addBond(atoms[1], atoms[2], type=app.Double, order=2)
    top.addBond(atoms[2], atoms[3], type=app.Single, order=1)
    box = np.array([[2.0, 0.0, 0.0], [-0.23, 3.0, 0.0], [0.1, 0.2, 4.0]])
    top.setPeriodicBoxVectors(tuple(Vec3(*r) for r in box) * unit.nanometer)
    xyz = np.arange(36, dtype=float).reshape(3, 4, 3) / 10
    model = app.Modeller(top, unit.Quantity(xyz[0] * 10, unit.angstrom))
    md_topology = md.Topology.from_openmm(top)
    for atom in md_topology.atoms:
        atom.serial = 901 + 3 * atom.index
    traj = md.Trajectory(xyz.copy(), md_topology, time=[0.0, 2.0, 3.0])
    traj.unitcell_vectors = np.array(
        [box, box + np.eye(3) * 0.1, box + np.eye(3) * 0.2]
    )
    u = mda.Universe.empty(
        4,
        n_residues=2,
        n_segments=1,
        atom_resindex=[0, 0, 1, 1],
        residue_segindex=[0, 0],
    )
    for k, v in [
        ("names", ["A0", "A1", "A2", "A3"]),
        ("types", ["O", "C", "N", "C"]),
        ("ids", [901, 904, 907, 910]),
        ("resnames", ["LIG", "LIG"]),
        ("resids", [13, 20]),
        ("segids", ["Z"]),
        ("formalcharges", [-1, 0, 1, 0]),
    ]:
        u.add_TopologyAttr(k, v)
    u.add_bonds([(0, 1), (1, 2), (2, 3)], order=[1, 2, 1])
    u.load_new(
        (xyz * 10).astype(np.float32),
        format=mda.coordinates.memory.MemoryReader,
        velocities=xyz.astype(np.float32),
        dimensions=np.column_stack([traj.unitcell_lengths * 10, traj.unitcell_angles]),
        dt=1.5,
    )
    u.trajectory[1]
    txt = StringIO()
    app.PDBFile.writeHeader(top, txt)
    for i, x in enumerate(xyz):
        app.PDBFile.writeModel(
            top, x * unit.nanometer, txt, modelIndex=i + 1, keepIds=True
        )
    app.PDBFile.writeFooter(top, txt)
    pdb = app.PDBFile(StringIO(txt.getvalue()))
    return [
        (model, "mdtraj.Trajectory", [0, 0]),
        (pdb, "mdtraj.Trajectory", [2, 0, 2]),
        (u, "mdtraj.Trajectory", [2, 0, 2]),
        (traj, "openmm.Modeller", [2]),
        (top, "mdtraj.Topology", None),
        (md_topology, "openmm.Topology", None),
    ]


def _resident_facts(source, result, rows):
    """Compare to the source axes, including the chemistry absent from standalone Topology."""
    import MDAnalysis as mda
    import mdtraj as md
    import numpy as np
    from openmm import app, unit

    atoms = [0, 1, 3]
    pdb = isinstance(source, app.PDBFile)
    universe = isinstance(source, mda.Universe)
    topology = getattr(result, "topology", result)
    if isinstance(topology, md.Topology):
        labels = [
            (str(a.serial), a.name, str(a.residue.resSeq), a.residue.chain.chain_id)
            for a in topology.atoms
        ]
        charges = [a.formal_charge for a in topology.atoms]
        bonds = list(topology.bonds)
    else:
        labels = [
            (a.id, a.name, a.residue.id, a.residue.chain.id) for a in topology.atoms()
        ]
        charges = [a.formalCharge for a in topology.atoms()]
        bonds = list(topology.bonds())
    expected = [
        (str(i + 1 if pdb else 901 + 3 * i), f"A{i}", "13" if i < 2 else "20", "Z")
        for i in atoms
    ]
    observed = [(b[0].index, b[1].index, b.order, str(b.type)) for b in bonds]
    facts = dict(
        labels_match=labels == expected,
        formal_charges_match=charges == [-1, 0, 0 if universe else None],
        bonds_match=observed == [(0, 1, None, "None") if pdb else (0, 1, 1, "Single")],
    )
    if rows is None:
        return facts
    if isinstance(source, md.Trajectory):
        xyz = result.positions.value_in_unit(unit.nanometer)
        box = topology.getPeriodicBoxVectors()
        cells = None if box is None else box.value_in_unit(unit.nanometer)
        source_xyz = source.xyz[rows[0], atoms]
        source_cells = source.unitcell_vectors[rows[0]]
    else:
        xyz, cells = result.xyz, result.unitcell_vectors
        facts["output_time"] = result.time.tolist()
        if universe:
            source_xyz = source.trajectory.coordinate_array[rows][:, atoms] / 10
            source_cells = (
                np.stack(
                    [
                        mda.lib.mdamath.triclinic_vectors(d)
                        for d in source.trajectory.dimensions_array[rows]
                    ]
                )
                / 10
            )
            facts["time_matches"] = np.array_equal(result.time, np.array(rows) * 1.5)
            facts["cursor_restored"] = source.trajectory.frame == 1
        else:
            positions = [
                source.getPositions(frame=i) if pdb else source.positions for i in rows
            ]
            source_xyz = np.array([p.value_in_unit(unit.nanometer) for p in positions])[
                :, atoms
            ]
            cell = source.topology.getPeriodicBoxVectors().value_in_unit(unit.nanometer)
            source_cells = np.repeat([cell], len(rows), axis=0)

    def matches(a, b):
        return (
            a is not None
            and np.shape(a) == np.shape(b)
            and bool(np.allclose(a, b, atol=1e-6, rtol=0))
        )

    facts.update(
        coordinates_match=matches(xyz, source_xyz),
        box_matches=matches(cells, source_cells),
    )
    return facts


def resident_bridges(repetitions):
    """Compare direct dispatch and the explicit native paths on the same inputs."""
    import MDAnalysis
    import mdtraj
    import openmm

    import molsysmt as msm

    results = []
    for source, target, rows in _resident_examples():
        options = dict(selection=[3, 0, 1, 0])
        hubs = [None, "molsysmt.MolSys"]
        if rows is None:
            hubs.append("molsysmt.Topology")
        else:
            options["structure_indices"] = rows
        for hub in hubs:
            # Standalone native Topology requires unique positions.
            request = (
                dict(selection=[3, 0, 1]) if hub == "molsysmt.Topology" else options
            )

            def run(source=source, target=target, hub=hub, options=request):
                item = msm.convert(source, to_form=hub or target, **options)
                return item if hub is None else msm.convert(item, to_form=target)

            item, metrics = _measure(run, repetitions)
            facts = _resident_facts(source, item, rows)
            results.append(
                dict(
                    source=msm.get_form(source),
                    target=target,
                    via=hub,
                    selection=request["selection"],
                    **metrics,
                    **facts,
                )
            )
    return dict(
        mdtraj=mdtraj.__version__,
        openmm=openmm.__version__,
        MDAnalysis=MDAnalysis.__version__,
        repetitions=repetitions,
        routes=results,
    )


def chemical_bridges(repetitions):
    """Compare registered and native routes with explicit chemistry and selected rows."""
    import mdtraj
    import numpy as np
    import openff.toolkit
    import openmm
    import parmed as pmd
    import rdkit
    from openff.toolkit import Molecule
    from openff.units import unit
    from rdkit import Chem

    import molsysmt as msm

    structure = pmd.Structure()
    for i, (symbol, number, charge) in enumerate(
        zip("OCNS", [8, 6, 7, 16], [-1, 0, 1, None], strict=True)
    ):
        structure.add_atom(
            pmd.Atom(
                name=symbol,
                type=symbol,
                atomic_number=number,
                mass=2 * number,
                number=(17, 3, 45, 90)[i],
                formal_charge=charge,
                charge=(i - 1) * 0.1,
            ),
            "LIG",
            7 + i // 2,
            chain="Z",
            inscode="A" if i // 2 == 0 else "",
        )
    for i, order in enumerate([1, 2, 1]):
        structure.bonds.append(
            pmd.Bond(structure.atoms[i], structure.atoms[i + 1], order=order)
        )
    structure.coordinates = np.arange(36, dtype=float).reshape(3, 4, 3) * 0.1
    structure.box = np.array(
        [[20.0 + i, 31.0 + i, 42.0 + i, 88.0, 94.0, 100.0] for i in range(3)]
    )
    molecule = Molecule.from_smiles("F/C=C/[C@H](Cl)[NH3+]")
    molecule.partial_charges = (
        np.linspace(-0.1, 0.2, molecule.n_atoms) * unit.elementary_charge
    )
    for i, atom in enumerate(molecule.atoms):
        atom.name = "E" + str(i)
    for i in range(3):
        molecule.add_conformer(
            (
                np.arange(molecule.n_atoms * 3, dtype=np.float64).reshape(-1, 3) * 0.1
                + 5 * i
            )
            * unit.angstrom
        )
    targets = {
        "openmm.Topology": [0],
        "mdtraj.Topology": [0],
        "openmm.Modeller": [2],
        "mdtraj.Trajectory": [2, 0, 2],
    }
    routes = []

    def compare(source, target, options):
        for via in (None, "molsysmt.MolSys"):

            def run(via=via):
                item = msm.convert(source, to_form=via or target, **options)
                return msm.convert(item, to_form=target) if via else item

            item, metrics = _measure(run, repetitions)
            record = dict(
                source=msm.get_form(source), target=target, via=via, **metrics
            )
            routes.append(record)
            yield item, record

    for target, rows in targets.items():
        # Isolate one cell for a single-topology target on the native leg.
        options = dict(selection=[3, 0, 1, 0], structure_indices=rows)
        for item, record in compare(structure, target, options):
            topology = getattr(item, "topology", item)
            if target.startswith("openmm"):
                atoms = [(a.id, a.name, a.formalCharge) for a in topology.atoms()]
                bonds = list(topology.bonds())
                record["insertion_code"] = next(topology.residues()).insertionCode
                cell = topology.getPeriodicBoxVectors()
                vectors = (
                    None
                    if cell is None
                    else msm.pyunitwizard.get_value(cell, to_unit="nm")
                )
                record["cell_present"] = vectors is not None
            else:
                atoms = [
                    (str(a.serial), a.name, a.formal_charge) for a in topology.atoms
                ]
                bonds = list(topology.bonds)
            record["atoms_match"] = atoms == [
                ("17", "O", -1),
                ("3", "C", 0),
                ("90", "S", None),
            ]
            record["bonds_match"] = [
                (b[0].index, b[1].index, b.order) for b in bonds
            ] == [(0, 1, 1)]
            if target.endswith(".Topology"):
                continue
            if target == "openmm.Modeller":
                xyz = np.array(
                    [msm.pyunitwizard.get_value(item.positions, to_unit="nm")]
                )
                lengths = np.linalg.norm(vectors, axis=-1)[None]
            else:
                xyz = item.xyz
                lengths = item.unitcell_lengths
            np.testing.assert_allclose(
                xyz,
                structure.get_coordinates("all")[rows][:, [0, 1, 3]] / 10,
                atol=1e-6,
                rtol=0,
            )
            np.testing.assert_allclose(
                lengths, structure.get_box("all")[rows, :3] / 10, atol=1e-6, rtol=0
            )
    smiles = "[13CH3][C@H](F)Cl"
    for item, record in compare("smiles:" + smiles, "rdkit.Mol", {}):
        record["isomeric_graph_matches"] = Chem.MolToSmiles(item) == Chem.MolToSmiles(
            Chem.MolFromSmiles(smiles)
        )
    # An isomeric graph alone cannot detect atom-map or inventory changes.
    mapped = "[H:23][O:7][2H:19]"
    for item, record in compare("smiles:" + mapped, "rdkit.Mol", {}):
        record["fixture"] = "mapped_hydrogens"
        record["atom_map"] = [a.GetAtomMapNum() for a in item.GetAtoms()]
        record["isomeric_graph_matches"] = [
            (a.GetAtomicNum(), a.GetIsotope()) for a in item.GetAtoms()
        ] == [(1, 0), (8, 0), (1, 2)] and sorted(
            tuple(sorted((b.GetBeginAtomIdx(), b.GetEndAtomIdx())))
            for b in item.GetBonds()
        ) == [(0, 1), (1, 2)]
    rows = [2, 0, 2]
    reference = Chem.MolToSmiles(molecule.to_rdkit())
    for mapped_atoms in (False, True):
        if mapped_atoms:
            molecule.properties["atom_map"] = {0: 8, 4: 37}
        for item, record in compare(
            molecule, "rdkit.Mol", dict(structure_indices=rows)
        ):
            if mapped_atoms:
                record["fixture"] = "mapped_conformers"
                record["atom_map"] = [a.GetAtomMapNum() for a in item.GetAtoms()]
                for atom in item.GetAtoms():
                    atom.SetAtomMapNum(0)
            record["isomeric_graph_matches"] = Chem.MolToSmiles(item) == reference
            for conf, index in zip(item.GetConformers(), rows, strict=True):
                np.testing.assert_allclose(
                    conf.GetPositions(),
                    molecule.conformers[index].m_as("angstrom"),
                    atol=1e-12,
                    rtol=0,
                )
            roundtrip = msm.convert(item, to_form="openff.Molecule")
            record["openff_graph_matches"] = (
                roundtrip.to_smiles() == molecule.to_smiles()
            )
            np.testing.assert_allclose(
                roundtrip.partial_charges.m_as("elementary_charge"),
                molecule.partial_charges.m_as("elementary_charge"),
            )
    return dict(
        routes=routes,
        repetitions=repetitions,
        parmed=pmd.__version__,
        mdtraj=mdtraj.__version__,
        openmm=openmm.__version__,
        rdkit=rdkit.__version__,
        openff=openff.toolkit.__version__,
    )


def gromacs_bridges(repetitions):
    """Compare selected topology and parameter data from a GROMACS file."""
    import platform
    from hashlib import file_digest

    import mdtraj
    import numpy as np
    import openmm
    import parmed

    import molsysmt as msm

    path = (
        Path(__file__).resolve().parents[2]
        / "tests/form/parmed_GromacsTopologyFile/data/two_copies.top"
    )
    item = parmed.load_file(str(path))
    selection = [7, 4, 5, 4]
    retained = sorted(set(selection))
    names = [item.atoms[i].name for i in retained]
    charges = [item.atoms[i].charge for i in retained]
    positions = {index: j for j, index in enumerate(retained)}
    expected_bonds = sorted(
        (positions[bond.atom1.idx], positions[bond.atom2.idx])
        for bond in item.bonds
        if bond.atom1.idx in positions and bond.atom2.idx in positions
    )
    expected_pairs = [
        (positions[pair.atom1.idx], positions[pair.atom2.idx])
        for pair in item.adjusts
        if pair.atom1.idx in positions and pair.atom2.idx in positions
    ]
    native, report = msm.convert(item, selection=selection, return_report=True)
    np.testing.assert_array_equal(
        msm.get(native, element="atom", partial_charge=True), charges
    )
    rows = []
    for target in ("parmed.Structure", "openmm.Topology", "mdtraj.Topology"):
        for via in (None, "molsysmt.MolSys"):

            def convert(target=target, via=via):
                if via is None:
                    return msm.convert(item, selection=selection, to_form=target)
                return msm.convert(
                    msm.convert(item, selection=selection), to_form=target
                )

            result, cost = _measure(convert, repetitions)
            assert msm.get_form(result) == target
            topology = target != "parmed.Structure"
            is_openmm = target == "openmm.Topology"
            atoms = list(result.atoms() if is_openmm else result.atoms)
            np.testing.assert_array_equal([atom.name for atom in atoms], names)
            result_bonds = result.bonds() if is_openmm else result.bonds
            if topology:
                bonds = [(bond.atom1.index, bond.atom2.index) for bond in result_bonds]
                labels = [atom.id if is_openmm else atom.serial for atom in atoms]
                assignments = pairs = None
            else:
                bonds = [(bond.atom1.idx, bond.atom2.idx) for bond in result_bonds]
                labels = [atom.number for atom in atoms]
                assignments = [atom.charge for atom in atoms]
                np.testing.assert_array_equal(assignments, charges)
                pairs = [(pair.atom1.idx, pair.atom2.idx) for pair in result.adjusts]
            bonds = sorted(tuple(sorted(pair)) for pair in bonds)
            assert bonds == expected_bonds
            rows.append(
                dict(
                    target=target,
                    via=via,
                    atom_ids=[str(label) for label in labels],
                    bonded_pairs=bonds,
                    partial_charge_e=assignments,
                    explicit_pair_adjustments=pairs,
                    **cost,
                )
            )
    with path.open("rb") as source:
        fixture_sha256 = file_digest(source, "sha256").hexdigest()
    return dict(
        python=platform.python_version(),
        parmed=parmed.__version__,
        openmm=openmm.__version__,
        mdtraj=mdtraj.__version__,
        fixture_sha256=fixture_sha256,
        repetitions=repetitions,
        atom_selection=selection,
        source_atom_indices=retained,
        source_atom_ids=[str(item.atoms[i].number) for i in retained],
        source_adjustments=expected_pairs,
        native_projection_issues=sorted({issue.attribute for issue in report.issues}),
        routes=rows,
    )


def _matches_cryst1(observed, expected):
    """Compare the six independent CRYST1 fields at half a printed digit."""
    import numpy as np

    def parameters(matrix):
        lengths = np.linalg.norm(matrix, axis=1)
        directions = matrix / lengths[:, None]
        cosines = (directions @ directions.T)[[1, 2, 0], [2, 0, 1]]
        return lengths, np.degrees(np.arccos(np.clip(cosines, -1.0, 1.0)))

    a, angles = parameters(observed)
    b, reference = parameters(expected)
    return bool(
        np.allclose(a, b, rtol=0, atol=0.000050001)
        and np.allclose(angles, reference, rtol=0, atol=0.005001)
    )


def _runtime_projection(result, target, xyz, cell):
    """Compare to the selected atoms of the fixture, including chemistry and cell."""
    import numpy as np
    from openmm import app, unit

    if target == "file:pdb":
        result = app.PDBFile(result)
    top = result if target == "openmm.Topology" else result.topology
    atoms = list(top.atoms())
    box = top.getPeriodicBoxVectors()
    vectors = None if box is None else np.asarray(box.value_in_unit(unit.nanometer))
    facts = dict(
        labels_match=[
            (a.name, a.residue.name, a.residue.id, a.residue.chain.id) for a in atoms
        ]
        == [(name, "LIG", "29", "A") for name in ("C1", "O2", "S3")],
        serials=[a.id for a in atoms],
        insertion_codes=[a.residue.insertionCode.strip() for a in atoms],
        formal_charges=[a.formalCharge for a in atoms],
        bond_pairs=sorted(sorted((a.index, b.index)) for a, b in top.bonds()),
        bond_orders=[b.order for b in top.bonds()],
        box_nm=None if vectors is None else vectors.tolist(),
        max_box_error_nm=None
        if vectors is None
        else float(np.max(np.abs(vectors - cell))),
        box_matches=vectors is not None
        and (
            _matches_cryst1(vectors, cell)
            if target == "file:pdb"
            else np.array_equal(vectors, cell)
        ),
    )
    if target != "openmm.Topology":
        points = np.asarray(result.positions.value_in_unit(unit.nanometer))
        facts["max_error_nm"] = (
            float(np.max(np.abs(points - xyz))) if points.shape == xyz.shape else None
        )
    return facts


def runtime_bridges(repetitions):
    """Compare public State and Simulation exports with candidate native paths."""
    from tempfile import TemporaryDirectory

    import numpy as np
    import openmm as mm
    from openmm import app, unit

    import molsysmt as msm

    topology = app.Topology()
    group = topology.addResidue("LIG", topology.addChain("A"), "29", "B")
    system = mm.System()
    atoms = []
    for i, element in enumerate(
        (
            app.element.nitrogen,
            app.element.carbon,
            app.element.oxygen,
            app.element.sulfur,
        )
    ):
        atoms.append(
            topology.addAtom(
                element.symbol + str(i),
                element,
                group,
                str(i + 11),
                [0, 0, -1, None][i],
            )
        )
        system.addParticle(element.mass)
    for left, right in zip(atoms[:-1], atoms[1:], strict=True):
        topology.addBond(left, right, app.Single, 1)
    original = np.diag([3.0, 3.0, 3.0])
    topology.setPeriodicBoxVectors(original * unit.nanometer)
    simulation = app.Simulation(
        topology,
        system,
        mm.VerletIntegrator(0.001),
        mm.Platform.getPlatformByName("Reference"),
    )
    context = simulation.context
    xyz = np.arange(12).reshape(4, 3) / 7 + 0.123456789
    cell = np.array([[4.0, 0, 0], [0.2, 5.0, 0], [0.1, 0.3, 6.0]])
    context.setPositions(xyz * unit.nanometer)
    context.setVelocities((0.25 - xyz * 3) * unit.nanometer / unit.picosecond)
    context.setTime(3.75 * unit.picosecond)
    context.setStepCount(299)
    context.setPeriodicBoxVectors(*(cell * unit.nanometer))
    state = context.getState(getPositions=True, getVelocities=True)
    selection = [3, 2, 1, 3]
    targets = {
        "XYZ": ["molsysmt.Structures"],
        "openmm.Topology": ["molsysmt.Topology", "molsysmt.MolSys"],
        "openmm.Modeller": ["molsysmt.MolSys"],
        "pdbfixer.PDBFixer": ["molsysmt.MolSys"],
        "file:pdb": ["molsysmt.MolSys"],
    }
    rows = []
    with TemporaryDirectory() as tmp:
        for target, hubs in targets.items():
            for hub in [None, *hubs]:

                def run(target=target, hub=hub):
                    source = state if target == "XYZ" else simulation
                    options = dict(selection=selection)
                    if target == "XYZ":
                        options["structure_indices"] = [0, 0]
                    if hub is not None:
                        source = msm.convert(source, to_form=hub, **options)
                        options = {}
                    if target == "file:pdb":
                        options["output_filename"] = str(Path(tmp) / "snapshot.pdb")
                    return msm.convert(source, to_form=target, **options)

                result, metrics = _measure(run, repetitions)
                if target == "XYZ":
                    values = msm.pyunitwizard.get_value(result, to_unit="nm")
                    facts = {
                        "coordinates_exact": np.array_equal(
                            values, np.repeat(xyz[None, selection], 2, axis=0)
                        )
                    }
                else:
                    expected_cell = original if target == "openmm.Topology" else cell
                    facts = _runtime_projection(
                        result, target, xyz[[1, 2, 3]], expected_cell
                    )
                rows.append(dict(target=target, via=hub, **facts, **metrics))
    after = context.getState(getPositions=True, getVelocities=True)
    for getter, units in (
        ("getPositions", unit.nanometer),
        ("getVelocities", unit.nanometer / unit.picosecond),
        ("getPeriodicBoxVectors", unit.nanometer),
    ):
        np.testing.assert_array_equal(
            getattr(after, getter)(asNumpy=True).value_in_unit(units),
            getattr(state, getter)(asNumpy=True).value_in_unit(units),
        )
    np.testing.assert_array_equal(
        topology.getPeriodicBoxVectors().value_in_unit(unit.nanometer), original
    )
    if context.getStepCount() != 299 or context.getTime() != state.getTime():
        raise ValueError("Conversion advanced the source Context")
    return dict(
        openmm=mm.__version__, selection=selection, repetitions=repetitions, rows=rows
    )


def sequence_bridges(repetitions):
    """Check protein labels and record boundaries separately on the same inputs."""
    from tempfile import TemporaryDirectory

    import mdtraj
    from Bio.SeqUtils import seq1

    import molsysmt as msm
    from molsysmt.form.molsysmt_MolSys.to_file_h5msm import to_file_h5msm

    files = msm.systems["T4 lysozyme L99A"]
    labels = [
        line[17:20].title()
        for line in files["181l.pdb"].read_text().splitlines()
        if line.startswith("ATOM  ") and line[12:16].strip() == "CA" and line[21] == "A"
    ]
    if len(labels) != 162:
        raise ValueError("Expected 162 protein positions in the original 181L chain A.")
    three = "".join(labels)
    one = seq1(three)
    native = msm.convert(files["181l.h5msm"])
    rows = []

    def compare(item, target, expected):
        for hub in (None, "molsysmt.Topology", "molsysmt.MolSys"):

            def project(hub=hub):
                source = msm.convert(item, to_form=hub) if hub else item
                return msm.convert(source, to_form=target)

            value, cost = _measure(project, repetitions)
            records = value if isinstance(value, list) else [value]
            same_letters = "".join(records) == "".join(expected)
            if not same_letters or (
                records != expected and (hub is None or len(expected) == 1)
            ):
                raise ValueError(
                    f"Incorrect sequence for {msm.get_form(item)} through {hub}."
                )
            rows.append(
                dict(
                    source=msm.get_form(item),
                    target=target,
                    hub=hub,
                    lengths=list(map(len, records)),
                    same_letters=same_letters,
                    same_records=records == expected,
                    **cost,
                )
            )

    with TemporaryDirectory() as directory:
        legacy = str(Path(directory, "legacy.h5msm"))
        to_file_h5msm(native, output_filename=legacy)
        for item in (msm.convert(native, to_form="mdtraj.Topology"), legacy):
            compare(item, "string:amino_acids_1", [one])
            compare(item, "string:amino_acids_3", [three])
        fasta = Path(directory, "records.fasta")
        fasta.write_text(">same first\nAGW\n>same second\nLD\n", encoding="utf-8")
        compare(str(fasta), "string:amino_acids_1", ["AGW", "LD"])
    return dict(
        repetitions=repetitions,
        mdtraj=mdtraj.__version__,
        h5msm_version="0.4",
        reference="181l.pdb chain A alpha carbons",
        rows=rows,
    )


def main():
    if __package__ in (None, ""):
        sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    from devtools.scripts.audit_conversion_execution import declared_edges

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--routes",
        action="store_true",
        help="Include every external edge in the inventory.",
    )
    parser.add_argument(
        "--pilot",
        action="store_true",
        help="Measure selected public routes on pentalanine.",
    )
    parser.add_argument(
        "--pdb-xtc",
        action="store_true",
        help="Check and time PDB plus XTC conversion on rhodopsin.",
    )
    parser.add_argument(
        "--trajectory-metadata",
        action="store_true",
        help="Check XTC and DCD metadata and measure selected provider reads.",
    )
    parser.add_argument(
        "--resident-bridges",
        action="store_true",
        help="Measure OpenMM, MDTraj and MDAnalysis routes with selected atoms and structures.",
    )
    parser.add_argument(
        "--chemical-bridges",
        action="store_true",
        help="Check ParmEd, OpenFF and RDKit routes with charges, stereo and conformers.",
    )
    parser.add_argument(
        "--runtime-bridges",
        action="store_true",
        help="Compare OpenMM Simulation and State exports through native domains.",
    )
    parser.add_argument(
        "--gromacs-bridges",
        action="store_true",
        help="Compare selected ParmEd GROMACS exports through MolSys.",
    )
    parser.add_argument(
        "--sequence-bridges",
        action="store_true",
        help="Compare 181L protein sequences and FASTA record boundaries through native hubs.",
    )
    parser.add_argument("--repetitions", type=int, default=3)
    args = parser.parse_args()
    if args.repetitions < 1:
        parser.error("Specify a positive number of repetitions.")
    result = inventory(declared_edges())
    if not args.routes:
        result.pop("routes")
    if args.pilot:
        result["pilot"] = pilot(args.repetitions)
    if args.pdb_xtc:
        result["pdb_xtc"] = pdb_xtc_pilot(args.repetitions)
    if args.resident_bridges:
        result["resident_bridges"] = resident_bridges(args.repetitions)
    if args.runtime_bridges:
        result["runtime_bridges"] = runtime_bridges(args.repetitions)
    if args.chemical_bridges:
        result["chemical_bridges"] = chemical_bridges(args.repetitions)
    if args.gromacs_bridges:
        result["gromacs_bridges"] = gromacs_bridges(args.repetitions)
    if args.sequence_bridges:
        result["sequence_bridges"] = sequence_bridges(args.repetitions)
    if args.trajectory_metadata:
        result["trajectory_metadata"] = trajectory_metadata_pilot(args.repetitions)
    print(json.dumps(result, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
