form_name = "molsysmt.MolecularMechanicsDict"
form_type = "class"
form_info = ["", ""]

piped_topological_attribute = None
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
from .get_mechanical_attributes import *  # noqa: E402, F403
from .set import *  # noqa: E402, F403
# isort: on
# from .iterators import


_convert_to = {
    "molsysmt.MolecularMechanicsDict": "to_molsysmt_MolecularMechanicsDict",
    "molsysmt.MolecularMechanics": "to_molsysmt_MolecularMechanics",
}


piped_topological_attribute = None
piped_structural_attribute = None
piped_any_attribute = None
bonds_are_explicit = False
bonds_can_be_computed = False

_conversion_opt_kwargs = {
    "molsysmt.MolecularMechanicsDict": ["format_version"],
}
