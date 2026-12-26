import numpy as np
from smonitor import signal

from molsysmt import pyunitwizard as puw
from molsysmt._private import rust_backend as _kernels
from molsysmt._private.argdigest import arg_digest
from molsysmt._private.execution import Reducer
from molsysmt._private.smonitor import (
    NotImplementedMethodError,
    StructuralInconsistencyError,
)
from molsysmt._private.variables import is_all


class _RMSDReducer(Reducer):
    """
    Reducer for get_rmsd heavy path.

    Reference coordinates are a single frame (n_atoms, 3), float64, in nm.
    Accumulates per-chunk RMSD arrays and concatenates on finalize.
    """

    def __init__(self, reference_coordinates):
        # reference_coordinates: (n_atoms, 3), float64, nm
        self._ref = reference_coordinates
        self._chunks = []

    def initialize(self, metadata):
        self._chunks = []

    def consume(self, chunk):
        coords = np.array(chunk["coordinates"], dtype=np.float64)  # writable copy
        rmsd_chunk = _kernels.get_rmsd_with_single_reference_structure(
            coords, self._ref
        )
        self._chunks.append(rmsd_chunk)

    def finalize(self):
        return np.concatenate(self._chunks, axis=0)

    # --- optional extensions ---

    def checkpoint(self):
        return {"chunks": [c.tolist() for c in self._chunks]}

    def restore(self, state):
        self._chunks = [np.array(c, dtype=np.float64) for c in state["chunks"]]

    def merge(self, other):
        self._chunks.extend(other._chunks)


# Keep this decorator import beside the public function below.
from molsysmt.configure import with_configure_overrides  # noqa: E402


@signal(tags=["api", "structure"])
@arg_digest()
@with_configure_overrides
def get_rmsd(
    molecular_system,
    selection='atom_type!="H"',
    structure_indices="all",
    reference_molecular_system=None,
    reference_selection=None,
    reference_structure_index=0,
    syntax="MolSysMT",
    engine="MolSysMT",
    heavy_mode="auto",
    use_gpu=None,
    parallel=None,
    num_threads=None,
):
    """
    Computing the RMSD between structures without prior superposition.

    The function measures the root-mean-square deviation of atomic positions
    relative to a reference frame.  No rotation or translation is applied; use
    ``get_least_rmsd`` if you want the optimal superposition (Kabsch) RMSD, or
    ``least_rmsd_fit`` to align the coordinates first.

    For large trajectories a chunked execution path is activated automatically
    (``heavy_mode='auto'``) to keep memory usage bounded.

    The function handles three broadcasting scenarios:

    * Many query structures vs. one reference — each query frame is compared
      to the single reference frame.
    * One query structure vs. many reference frames — the single query is
      compared to each reference frame.
    * Equal numbers of frames on both sides — frame-by-frame comparison.


    Parameters
    ----------
    molecular_system : molecular system
        Molecular system in any supported MolSysMT format.
    selection : str, list, tuple, or numpy.ndarray, default='atom_type!="H"'
        Selection string or boolean/integer array specifying elements.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Structure indices (0-based) to include or process.
    reference_molecular_system : molecular system or None, default=None
        Reference molecular system; `None` uses the input molecular system.
    reference_selection : str, list, tuple, or numpy.ndarray, or None, default=None
        Atoms selected from the reference molecular system.
    reference_structure_index : int, default=0
        Zero-based structure index selected from the reference system.
    syntax : str, default='MolSysMT'
        Selection syntax used to evaluate `selection` (e.g., 'MolSysMT', 'MDTraj').
    engine : str, default='MolSysMT'
        Backend used to perform the calculation.
    heavy_mode : {'auto', 'force', 'off'}, default='auto'
        Policy controlling the chunked path for memory-intensive calculations.
        Chunk coordinates and the reference are converted explicitly to nm;
        the returned quantity follows the session's length-unit policy.
    use_gpu : bool, default=None
        Whether to perform computation using GPU acceleration.
    parallel : bool or None, default=None
        Whether to use CPU parallelism, or `None` to use the configured default.
    num_threads : int or None, default=None
        Number of CPU worker threads, or `None` to use the configured default.

    Returns
    -------
    quantity
        PyUnitWizard length quantity of shape ``(n_structures,)`` containing the
        RMSD values in the standard length unit (nm).


    Raises
    ------
    NotImplementedMethodError
        If an unsupported engine is requested.
    StructuralInconsistencyError
        If the number of atoms resolved by ``selection`` and ``reference_selection``
        differ.

    Examples
    --------
    >>> import molsysmt as msm
    >>> molsys = msm.convert(msm.systems["caffeine"]["caffeine.sdf"])
    >>> moved = msm.structure.translate(molsys, translation="[1., 0., 0.] nm")
    >>> rmsd = msm.structure.get_rmsd(moved, reference_molecular_system=molsys)
    >>> msm.pyunitwizard.get_value(rmsd, to_unit="nm").round(6).tolist()
    [1.0]

    .. versionadded:: 1.0.0
    """

    if reference_molecular_system is None:
        reference_molecular_system = molecular_system

    if reference_selection is None:
        reference_selection = selection

    if engine == "MolSysMT":
        from molsysmt.basic import get, select
        from molsysmt.lib.structure._kernel_inputs import (
            align_coordinates_values_and_unit,
        )

        # Always load reference eagerly — it is a single frame
        reference_coordinates = get(
            reference_molecular_system,
            element="atom",
            selection=reference_selection,
            structure_indices=reference_structure_index,
            syntax=syntax,
            coordinates=True,
        )

        # Validate atom counts before going heavy
        n_atoms_sel = len(select(molecular_system, selection=selection, syntax=syntax))
        n_atoms_ref = len(
            select(
                reference_molecular_system, selection=reference_selection, syntax=syntax
            )
        )

        if n_atoms_sel != n_atoms_ref:
            raise StructuralInconsistencyError(
                reason=f"Selection ({n_atoms_sel} atoms) and reference ({n_atoms_ref} atoms) counts mismatch.",
                caller="molsysmt.structure.get_rmsd",
            )

        n_structures = get(molecular_system, element="system", n_structures=True)

        from molsysmt._private.execution.memory_policy import (
            decide_mode,
            estimate_footprint,
        )
        from molsysmt.basic import get_form

        form = get_form(molecular_system)
        footprint = estimate_footprint(n_atoms_sel, n_structures)
        mode = decide_mode(footprint, heavy_mode)

        if mode == "heavy":
            # Extract reference as float64 numpy array in canonical length unit (nm)
            ref_val = puw.get_value(
                reference_coordinates, to_unit="nm", dtype=np.float64
            )
            # ref_val shape may be (1, n_atoms, 3) — squeeze to (n_atoms, 3)
            ref_val = np.squeeze(ref_val, axis=0) if ref_val.ndim == 3 else ref_val

            atom_indices = select(molecular_system, selection=selection, syntax=syntax)
            reducer = _RMSDReducer(reference_coordinates=ref_val)

            from molsysmt._private.execution import ChunkedExecutor

            executor = ChunkedExecutor(
                molecular_system=molecular_system,
                form=form,
                operation="get_rmsd",
                reducer=reducer,
                atom_indices=atom_indices,
                structure_indices=None
                if is_all(structure_indices)
                else structure_indices,
                heavy_mode=heavy_mode,
                attributes=["coordinates"],
            )
            rmsd_val = executor.execute()  # (n_structures,), float64, nm
            return puw.standardize(puw.quantity(rmsd_val, "nm"))

        else:
            coordinates = get(
                molecular_system,
                element="atom",
                selection=selection,
                structure_indices=structure_indices,
                syntax=syntax,
                coordinates=True,
            )

            coordinates, reference_coordinates, length_unit = (
                align_coordinates_values_and_unit(coordinates, reference_coordinates)
            )

            n_atoms = coordinates.shape[1]
            n_atoms_ref_check = reference_coordinates.shape[1]

            if n_atoms != n_atoms_ref_check:
                raise StructuralInconsistencyError(
                    reason=f"Selection ({n_atoms} atoms) and reference ({n_atoms_ref_check} atoms) counts mismatch.",
                    caller="molsysmt.structure.get_rmsd",
                )

            from molsysmt._private.gpu import resolve_use_gpu

            payload = coordinates.shape[0] * coordinates.shape[1] * 3
            _use_gpu = resolve_use_gpu(use_gpu, payload)

            if _use_gpu:
                from molsysmt.lib.structure.get_rmsd_cuda import (
                    get_rmsd as _gpu_rmsd,
                )
                from molsysmt.lib.structure.get_rmsd_cuda import (
                    get_rmsd_with_single_reference_structure as _gpu_rmsd_single,
                )

                if reference_coordinates.shape[0] == 1:
                    rmsd_val = _gpu_rmsd_single(coordinates, reference_coordinates[0])
                elif coordinates.shape[0] == 1:
                    rmsd_val = _gpu_rmsd_single(reference_coordinates, coordinates[0])
                else:
                    rmsd_val = _gpu_rmsd(coordinates, reference_coordinates)
            else:
                if reference_coordinates.shape[0] == 1:
                    rmsd_val = _kernels.get_rmsd_with_single_reference_structure(
                        coordinates, reference_coordinates[0]
                    )
                elif coordinates.shape[0] == 1:
                    rmsd_val = _kernels.get_rmsd_with_single_reference_structure(
                        reference_coordinates, coordinates[0]
                    )
                else:
                    rmsd_val = _kernels.get_rmsd(coordinates, reference_coordinates)

            rmsd_val = puw.quantity(rmsd_val, length_unit)

            del coordinates, reference_coordinates, length_unit

            return rmsd_val

    else:
        raise NotImplementedMethodError()
