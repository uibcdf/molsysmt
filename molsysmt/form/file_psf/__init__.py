form_name = "file:psf"
form_type = "file"
form_info = [
    "CHARMM Protein Structure File (PSF).",
    "https://www.ks.uiuc.edu/Training/Tutorials/namd/namd-tutorial-unix-html/node23.html",
]

piped_topological_attribute = "molsysmt.MolSys"
piped_structural_attribute = None
piped_any_attribute = "molsysmt.MolSys"
bonds_are_explicit = True
bonds_can_be_computed = False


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
from .get_mechanical_attributes import *  # noqa: E402, F403
from .set import *  # noqa: E402, F403
from .iterators import TopologyIterator  # noqa: E402
# isort: on


_convert_to = {
    "file:psf": "to_file_psf",
    "molsysmt.MolSys": "to_molsysmt_MolSys",
    "molsysmt.Topology": "to_molsysmt_Topology",
    "openmm.CharmmPsfFile": "to_openmm_CharmmPsfFile",
    "openmm.Topology": "to_openmm_Topology",
}


def _snapshot_for_get(item, requested, *, expressions):
    """Read a single PSF for all assignments and their selection context."""
    fields = {"partial_charge", "atom_ff_type"}
    if not fields.intersection(requested) or not all(
        attributes.get(k) for k in requested
    ):
        return None
    if not expressions and fields.issuperset(requested):
        from ..openmm_CharmmPsfFile._projection import assignments
        from .to_openmm_CharmmPsfFile import to_openmm_CharmmPsfFile

        return assignments(
            to_openmm_CharmmPsfFile(item, skip_digestion=True)
        ), requested

    from .to_molsysmt_MolSys import to_molsysmt_MolSys

    return to_molsysmt_MolSys(item, skip_digestion=True), requested


def _selection_from_snapshot(item, native):
    return native
