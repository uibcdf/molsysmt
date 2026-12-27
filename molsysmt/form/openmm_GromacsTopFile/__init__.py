form_name = "openmm.GromacsTopFile"
form_type = "class"
form_info = ["GROMACS topology parsed by OpenMM", ""]

piped_topological_attribute = "molsysmt.MolSys"
piped_structural_attribute = None
piped_any_attribute = None

# Form metadata and export initialization retain their established import order.
# isort: off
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
    "molsysmt.MolSys": "to_molsysmt_MolSys",
    "openmm.GromacsTopFile": "to_openmm_GromacsTopFile",
    "openmm.Topology": "to_openmm_Topology",
    "molsysmt.Topology": "to_molsysmt_Topology",
}


bonds_are_explicit = True
bonds_can_be_computed = False


def _can_get_without_conversion(item, element, requested_attributes, indices="all"):
    """Keep the labels on the original OpenMM bond axis for combined queries."""
    return element == "bond" and all(
        f"get_{name}_from_bond" in globals() for name in requested_attributes
    )
