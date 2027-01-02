form_name = "MDAnalysis.AtomGroup"
form_type = "class"
form_info = ["", ""]

piped_topological_attribute = "molsysmt.MolSys"
piped_structural_attribute = "molsysmt.MolSys"
piped_any_attribute = "molsysmt.MolSys"
bonds_are_explicit = True
bonds_can_be_computed = True

_convert_to = {
    "MDAnalysis.AtomGroup": "extract",
    "molsysmt.MolSys": "to_molsysmt_MolSys",
    "molsysmt.Topology": "to_molsysmt_Topology",
    "MDAnalysis.Universe": "to_MDAnalysis_Universe",
    "mdtraj.Trajectory": "to_mdtraj_Trajectory",
}

# Form metadata and export initialization retain their established import order.
# isort: off
from ._query import query_source_axis as _get_on_source_axis  # noqa: E402, F401
from .is_form import is_form  # noqa: E402
from .attributes import attributes  # noqa: E402
from .get_topological_attributes import *  # noqa: E402, F403
from .get_structural_attributes import *  # noqa: E402, F403
from .has_attribute import has_attribute  # noqa: E402
from .copy import copy  # noqa: E402
from .extract import extract  # noqa: E402
from .iterators import StructuresIterator, TopologyIterator  # noqa: E402
# isort: on
