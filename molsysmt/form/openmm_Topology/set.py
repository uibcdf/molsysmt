from molsysmt import pyunitwizard as puw
from molsysmt._private.argdigest import arg_digest
from molsysmt._private.smonitor import (
    ArgumentError,
    ArgumentLengthError,
)
from molsysmt._private.smonitor import (
    FormatError as FormatError,
)
from molsysmt._private.smonitor import (
    InternalAlgorithmError as InternalAlgorithmError,
)
from molsysmt._private.smonitor import (
    StructuralInconsistencyError as StructuralInconsistencyError,
)
from molsysmt._private.variables import is_all

## System


@arg_digest(form="openmm.Topology")
def set_box_to_system(item, structure_indices="all", value=None, skip_digestion=False):
    """
    Replacing or clearing the periodic cell of an OpenMM topology.


    Parameters
    ----------
    item : openmm.Topology
        Inventory whose periodic box vectors will be updated.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Target the single cell using 'all' or [0].
    value : quantity or None, default=None
        One length matrix of shape (1, 3, 3), converted to nm.
        None clears the periodic box vectors.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.

    .. versionadded:: 1.0.0
    """
    if not is_all(structure_indices) and (
        structure_indices is None or list(structure_indices) != [0]
    ):
        raise ArgumentError(
            "structure_indices",
            caller=set_box_to_system,
            message="Select the single topology box with 'all' or [0].",
        )
    if value is None:
        item.setPeriodicBoxVectors(None)

    else:
        box = puw.convert(value, to_unit="nanometers", to_form="openmm.unit")

        n_structures = box.shape[0]

        if n_structures == 1:
            item.setPeriodicBoxVectors(box[0])

        else:
            raise ArgumentLengthError(
                argument="value (box frames)",
                expected=1,
                actual=n_structures,
                caller="molsysmt.form.openmm_Topology.set.set_box_to_system",
                message="openmm.Topology only accepts a single-frame box.",
            )

        pass
