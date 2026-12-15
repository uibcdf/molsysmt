form_name = "openmm.Modeller"
form_type = "class"
form_info = ["", ""]

_system_vector_attributes = ("coordinates",)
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
from .set import *  # noqa: E402, F403
from .iterators import StructuresIterator, TopologyIterator  # noqa: E402
# isort: on


_convert_to = {
    "openmm.Modeller": "to_openmm_Modeller",
    "file:pdb": "to_file_pdb",
    "molsysmt.MolSys": "to_molsysmt_MolSys",
    "molsysmt.Topology": "to_molsysmt_Topology",
    "molsysmt.Structures": "to_molsysmt_Structures",
    "mdtraj.Topology": "to_mdtraj_Topology",
    "mdtraj.Trajectory": "to_mdtraj_Trajectory",
    "openmm.System": "to_openmm_System",
    "openmm.Simulation": "to_openmm_Simulation",
    "openmm.Topology": "to_openmm_Topology",
    "pdbfixer.PDBFixer": "to_pdbfixer_PDBFixer",
}

_conversion_opt_kwargs = {
    "openmm.System": [
        "non_bonded_cutoff",
        "rigid_water",
        "remove_cm_motion",
        "hydrogen_mass",
        "flexible_constraints",
    ],
    "openmm.Simulation": ["collisions_rate", "integration_timestep"],
}
