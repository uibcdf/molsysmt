form_name = "mdtraj.HDF5TrajectoryFile"
form_type = "class"
form_info = ["", ""]

piped_topological_attribute = "molsysmt.MolSys"
piped_structural_attribute = "molsysmt.Structures"
piped_any_attribute = "molsysmt.MolSys"

# Form metadata and export initialization retain their established import order.
# isort: off
from .._mdtraj_hdf5_query import (  # noqa: E402
    present_attributes as _present_attributes,  # noqa: F401
    project_query as _project_numeric_query,  # noqa: F401
)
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
    "mdtraj.HDF5TrajectoryFile": "to_mdtraj_HDF5TrajectoryFile",
    "mdtraj.Topology": "to_mdtraj_Topology",
    "mdtraj.Trajectory": "to_mdtraj_Trajectory",
    "openmm.Topology": "to_openmm_Topology",
    "molsysmt.MolSys": "to_molsysmt_MolSys",
    "molsysmt.Topology": "to_molsysmt_Topology",
    "molsysmt.Structures": "to_molsysmt_Structures",
}

_conversion_opt_kwargs = {"mdtraj.Trajectory": ["chemical_state"]}

bonds_are_explicit = False
bonds_can_be_computed = False
