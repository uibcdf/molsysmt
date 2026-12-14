form_name = "file:dcd"
form_type = "file"
form_info = ["", ""]

piped_topological_attribute = None
piped_structural_attribute = "molsysmt.Structures"
piped_any_attribute = None
bonds_are_explicit = False
bonds_can_be_computed = False

# Form metadata and export initialization retain their established import order.
# isort: off
from .._mdtraj_trajectory import (  # noqa: E402
    projected_system_attributes as _get_projected_system_attributes,  # noqa: F401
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
from .iterators import StructuresIterator  # noqa: E402
# isort: on


_convert_to = {
    "file:dcd": "to_file_dcd",
    "mdtraj.DCDTrajectoryFile": "to_mdtraj_DCDTrajectoryFile",
    "molsysmt.MolSys": "to_molsysmt_MolSys",
    "molsysmt.Structures": "to_molsysmt_Structures",
    "file:h5msm": "to_file_h5msm",
}
_heavy_support = {
    "coordinates": True,
    "box": True,
}

_conversion_opt_kwargs = {"file:dcd": ["output_name", "output_filename"]}
