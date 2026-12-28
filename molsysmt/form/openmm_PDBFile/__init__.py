form_name = "openmm.PDBFile"
form_type = "class"
form_info = ["", ""]

_system_vector_attributes = ("coordinates",)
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
    "openmm.PDBFile": "to_openmm_PDBFile",
    "mdtraj.Topology": "to_mdtraj_Topology",
    "molsysmt.MolSys": "to_molsysmt_MolSys",
    "molsysmt.Structures": "to_molsysmt_Structures",
    "molsysmt.Topology": "to_molsysmt_Topology",
    "openmm.Topology": "to_openmm_Topology",
    "openmm.Modeller": "to_openmm_Modeller",
    "mdtraj.Trajectory": "to_mdtraj_Trajectory",
}

# Public conversion resolves selection syntax before dispatching atom indices.
_conversion_opt_kwargs = {"mdtraj.Topology": ["syntax"]}

bonds_are_explicit = False
bonds_can_be_computed = False


def _can_get_without_conversion(item, element, requested_attributes, indices="all"):
    """Read system counts directly even when multiple fields are requested."""
    return element == "system" and frozenset(requested_attributes) <= {
        "n_atoms",
        "n_groups",
        "n_chains",
        "n_structures",
        "structure_index",
    }


def _get_bond_fields(adapter, item, element, indices, fields):
    """Keep the reader's live edge order and OpenMM labels for all bond queries."""
    from molsysmt.form._bond_projection import FIELDS

    requested = {
        key: True for key in fields if key in FIELDS and adapter.attributes[key]
    }
    if not requested:
        return None
    from molsysmt.basic import get

    return get(
        item.topology,
        element=element,
        selection=indices,
        output_type="dictionary",
        **requested,
    )
