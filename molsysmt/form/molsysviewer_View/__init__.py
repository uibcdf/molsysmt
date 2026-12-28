# Form metadata and export initialization retain their established import order.
# isort: off
from molsysmt._private.argdigest import arg_digest

form_name = "molsysviewer.View"
form_type = "class"
item_class_keys = [
    ["molsysviewer", "View"],
    ["molsysviewer", "IframeMarkup"],
]
form_info = ["MolSysViewer visualization native object."]

piped_topological_attribute = "molsysmt.MolSys"
piped_structural_attribute = "molsysmt.MolSys"
piped_any_attribute = "molsysmt.MolSys"
bonds_are_explicit = True
bonds_can_be_computed = True

_convert_to = {
    "molsysviewer.View": "to_molsysviewer_View",
    "molsysmt.MolSys": "to_molsysmt_MolSys",
}

from .is_form import is_form  # noqa: E402
from .has_attribute import has_attribute  # noqa: E402
from .attributes import attributes  # noqa: E402
from .extract import extract  # noqa: E402
from .append_structures import append_structures  # noqa: E402
from .copy import copy  # noqa: E402
from .get_topological_attributes import *  # noqa: E402, F403
from .get_structural_attributes import *  # noqa: E402, F403
from .get_mechanical_attributes import *  # noqa: E402, F403
# isort: on


@arg_digest(form=form_name)
def get(
    item,
    element="system",
    selection="all",
    syntax="MolSysMT",
    structure_indices="all",
    output_type="values",
    skip_digestion=False,
    **kwargs,
):
    from molsysmt.basic import get as msm_get

    return msm_get(
        item,
        element=element,
        selection=selection,
        syntax=syntax,
        structure_indices=structure_indices,
        output_type=output_type,
        skip_digestion=True,
        **kwargs,
    )


def _can_get_without_conversion(item, element, keys, indices):
    """Route compatible bulk reads directly through the stored attributes."""
    return all(callable(globals().get(f"get_{key}_from_{element}")) for key in keys)
