"""Internal access to the GROMACS TPR header and structural projection."""

from pathlib import Path

import numpy as np

from molsysmt import pyunitwizard as puw
from molsysmt._private.atom_types import ATOMIC_NUMBER_TO_SYMBOL
from molsysmt._private.smonitor import ArgumentError
from molsysmt._private.variables import is_all
from molsysmt._recorda import captures_outputs, record_conversion_result

_CALLER = "molsysmt.native.tpr_file_handler"


def source_stamp(path):
    state = path.stat()
    return (
        state.st_dev,
        state.st_ino,
        state.st_size,
        state.st_mtime_ns,
        state.st_ctime_ns,
    )


def _fill_topology(topology, data):
    """Assign molecules from compiled occurrences and retain source labels."""
    import pandas as pd

    atoms = data["atom_groups"]
    groups = data["group_molecules"]
    molecule_names = data["molecule_names"]
    symbols = np.asarray(data["symbols"], dtype=object)
    numbers = data["atomic_numbers"]
    elements = np.asarray(ATOMIC_NUMBER_TO_SYMBOL, dtype=object)
    valid = (numbers > 0) & (numbers < len(elements))
    topology.atoms["atom_type"] = elements[np.where(valid, numbers, 0)]
    topology.atoms["atom_name"] = symbols[data["atom_names"]]
    topology.atoms["group_index"] = pd.array(atoms, dtype="Int64")
    topology.groups["group_name"] = symbols[data["group_names"]]
    topology.groups["group_id"] = pd.array(data["group_ids"], dtype="string")
    topology.groups["molecule_index"] = pd.array(groups, dtype="Int64")
    topology.molecules["molecule_name"] = symbols[molecule_names]
    topology.rebuild_groups(redefine_ids=False)
    topology.rebuild_molecules(redefine_indices=False, redefine_names=False)


def _inventory_sizes(data):
    if data["inventory"] is None:
        raise ArgumentError(
            "item",
            caller=_CALLER,
            message="This TPR has no compiled molecular inventory.",
        )
    inventory = data["inventory"]
    return {
        "n_atoms": len(inventory["atom_groups"]),
        "n_groups": len(inventory["group_ids"]),
        "n_molecules": len(inventory["molecule_names"]),
    }


def _native_structures(data):
    from molsysmt.native import Structures

    header = data["header"]
    fields = {
        "coordinates": (data["coordinates"], "nm"),
        "velocities": (data["velocities"], "nm/ps"),
        "box": (header["box_nm"], "nm"),
    }
    kwargs = {
        name: puw.quantity(np.asarray(vector)[None, ...], unit)
        for name, (vector, unit) in fields.items()
        if vector is not None
    }
    return Structures(**kwargs)


def _native_molsys(data):
    from molsysmt.native import MolSys

    molsys = MolSys(**_inventory_sizes(data))
    inventory = data["inventory"]
    _fill_topology(molsys.topology, inventory)
    molsys.chemical_states._append_chemical_state_bonds(
        inventory["bonds"], bond_type="covalent", evidence="explicit"
    )
    molsys.chemical_states._states[0].connectivity_completeness = "partial"
    molsys.structures = _native_structures(data)
    return molsys


def _record_projection(data, output_atoms, atom_indices, *, domain):
    if not captures_outputs():
        return
    header = data["header"]
    if is_all(atom_indices):
        particle_map = "identity"
    else:
        from molsysmt._private.atom_maps import map_sha256

        rows = np.asarray(atom_indices, dtype=np.int64)
        rows = np.where(rows < 0, rows + header["n_atoms"], rows)
        if domain != "molsysmt.Structures":
            rows = np.sort(rows)
        particle_map = {
            "output_to_source_particle_sha256": map_sha256(
                {
                    "n_source_atoms": header["n_atoms"],
                    "output_to_source_atom_indices": rows,
                }
            ),
            "sample": rows[:16].tolist(),
        }
    record_conversion_result(
        "tpr_read",
        engine="molsysmt.rust",
        format="tpr",
        version=header["version"],
        generation=header["generation"],
        precision_bytes=header["precision_bytes"],
        domain=domain,
        source_particles=header["n_atoms"],
        output_atoms=output_atoms,
        output_to_source_particles=particle_map,
        source_has_coordinates=header["has_coordinates"],
        source_has_velocities=header["has_velocities"],
        omitted_input_record=header["has_input_record"],
        omitted_forces=header["has_forces"],
        parameterization_transferred=False,
    )


class TprFileHandler:
    """Reading the versioned TPR header or the compiled structural projection."""

    def __init__(self, filename):
        from molsysmt._rust import read_tpr_header

        self.filename = Path(filename)
        self._header = read_tpr_header(self.filename)

    @property
    def n_atoms(self):
        return self._header["n_atoms"]

    @property
    def n_structures(self):
        return int(
            self._header["has_coordinates"]
            or self._header["has_velocities"]
            or self._header["box_nm"] is not None
        )

    def read_header(self):
        """Returning a detached header, with box vectors in rows and in nm."""
        from copy import deepcopy

        return deepcopy(self._header)

    def read_structure(
        self, *, include_inventory=True, include_vectors=True, include_parameters=False
    ):
        """Reading the supported TPX inventory, coordinates and velocities."""
        from molsysmt._rust import read_tpr_structure

        return read_tpr_structure(
            self.filename, include_inventory, include_vectors, include_parameters
        )

    def to_structures(self, atom_indices="all", structure_indices="all"):
        """Projecting the initial structure with native length and velocity units."""
        data = self.read_structure(include_inventory=False)
        output = _native_structures(data).extract(
            atom_indices=atom_indices,
            structure_indices=structure_indices,
            copy_if_all=False,
            skip_digestion=True,
        )
        _record_projection(
            data, output.n_atoms, atom_indices, domain="molsysmt.Structures"
        )
        return output

    def to_molsys(self, atom_indices="all", structure_indices="all"):
        """Projecting the stored topology and initial structure in particle order."""
        data = self.read_structure()
        molsys = _native_molsys(data)
        selected = molsys.extract(
            atom_indices=atom_indices,
            structure_indices=structure_indices,
            copy_if_all=False,
            skip_digestion=True,
        )
        _record_projection(
            data, selected.topology.n_atoms, atom_indices, domain="molsysmt.MolSys"
        )
        return selected

    def to_topology(self, atom_indices="all"):
        """Projecting stable inventory without materializing coordinate vectors."""
        from molsysmt.native import Topology

        data = self.read_structure(include_vectors=False)
        topology = Topology(**_inventory_sizes(data))
        _fill_topology(topology, data["inventory"])
        topology = topology.extract(
            atom_indices=atom_indices, copy_if_all=False, skip_digestion=True
        )
        _record_projection(
            data, topology.n_atoms, atom_indices, domain="molsysmt.Topology"
        )
        return topology
