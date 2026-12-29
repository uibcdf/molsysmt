from molsysmt.form._bond_projection import chemical_bulk as _get_bond_fields

form_name = "molsysmt.ChemicalStates"
form_type = "class"
form_info = ["Native ordered collection of discrete chemical states.", ""]
piped_topological_attribute = None
piped_structural_attribute = None
piped_any_attribute = None
bonds_are_explicit = True
bonds_can_be_computed = False
provides_primary_topology = False
provides_atom_domain = True

from .attributes import attributes  # noqa: E402
from .get_chemical_attributes import *  # noqa: E402, F403
from .get_topological_attributes import *  # noqa: E402, F403
from .has_attribute import has_attribute  # noqa: E402
from .is_form import is_form  # noqa: E402
from .iterators import TopologyIterator  # noqa: E402
from .set import *  # noqa: E402, F403

_convert_to = {
    "molsysmt.ChemicalStates": "to_molsysmt_ChemicalStates",
    "molsysmt.ChemicalStatesDict": "to_molsysmt_ChemicalStatesDict",
}
