form_name = "openmm.Simulation"
form_type = "class"
form_info = ["", ""]

piped_topological_attribute = "openmm.Topology"
piped_structural_attribute = None
piped_any_attribute = None
bonds_are_explicit = True
bonds_can_be_computed = True

# Form metadata and export initialization must retain their established order.
# The wildcard imports expose the form's getter and setter functions.
# isort: off
from .._bond_projection import borrowed_bulk as _get_bond_fields  # noqa: E402, F401
from .is_form import is_form  # noqa: E402

from .attributes import attributes  # noqa: E402
from .has_attribute import has_attribute  # noqa: E402

from .extract import extract  # noqa: E402
from .copy import copy  # noqa: E402
from .add import add  # noqa: E402
from .merge import merge  # noqa: E402
from .append_structures import append_structures  # noqa: E402
from .get_topological_attributes import *  # noqa: E402, F403
from .get_structural_attributes import *  # noqa: E402, F403
from .get_dynamical_attributes import *  # noqa: E402, F403
from .set import *  # noqa: E402, F403
from .iterators import StructuresIterator, TopologyIterator  # noqa: E402
# isort: on


_convert_to = {
    "openmm.Simulation": "to_openmm_Simulation",
    "file:pdb": "to_file_pdb",
    "openmm.Context": "to_openmm_Context",
    "openmm.Topology": "to_openmm_Topology",
    "molsysmt.MolSys": "to_molsysmt_MolSys",
    "molsysmt.Structures": "to_molsysmt_Structures",
    "molsysmt.Topology": "to_molsysmt_Topology",
    "openmm.Modeller": "to_openmm_Modeller",
    "pdbfixer.PDBFixer": "to_pdbfixer_PDBFixer",
}


def _snapshot_for_get(item, requested, *, expressions):
    from ..openmm_Context._runtime import snapshot_for_get
    from ._pose import check_particle_count

    spatial = any("within" in expression for expression in expressions)
    if spatial or "coordinates" in requested or "velocities" in requested:
        check_particle_count(item, "molsysmt.get")
    return snapshot_for_get(item.context, requested, spatial=spatial)


def _selection_from_snapshot(item, state):
    """Supply stable labels and the same cell and positions used for the result."""
    if state.getDataTypes() & state.Positions:
        return [item.topology, state]
    return item.topology
