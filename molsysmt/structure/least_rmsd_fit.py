import numpy as np
from smonitor import signal

from molsysmt import pyunitwizard as puw
from molsysmt._private import rust_backend as _kernels
from molsysmt._private.argdigest import arg_digest
from molsysmt._private.smonitor import (
    NotImplementedMethodError,
    StructuralInconsistencyError,
    warn,
)
from molsysmt._recorda import (
    captures_outputs,
    record_execution,
    record_selection,
    recorded_call,
)
from molsysmt.configure import with_configure_overrides


@signal(tags=["api", "structure"])
@recorded_call("molsysmt.structure.least_rmsd_fit", "rigid_fit")
@arg_digest()
@with_configure_overrides
def least_rmsd_fit(
    molecular_system=None,
    selection="all",
    selection_fit='atom_type!="H"',
    structure_indices="all",
    reference_molecular_system=None,
    reference_selection_fit=None,
    reference_structure_index=0,
    to_form=None,
    in_place=False,
    syntax="MolSysMT",
    engine="MolSysMT",
    parallel=None,
    num_threads=None,
    use_gpu=None,
    gpu_backend=None,
    precision=None,
    skip_digestion=False,
    *,
    return_report=False,
    return_recorda=False,
):
    """
    Superposing a molecular system by minimizing the RMSD of paired atoms.

    The fit minimizes the unweighted sum of squared distances between
    ``selection_fit`` atoms and their reference partners. The resulting proper
    rotation and translation are applied to ``selection``, which can include
    atoms outside the fit.


    Parameters
    ----------
    molecular_system : molecular system, default=None
        Molecular system in any supported MolSysMT format.
    selection : str, list, tuple, or numpy.ndarray, default='all'
        Selection string or boolean/integer array specifying elements.
    selection_fit : str, list, tuple, or numpy.ndarray, default='atom_type!="H"'
        Atoms from the input system used to determine the rigid fit.
    structure_indices : int, list, tuple, or numpy.ndarray, default='all'
        Structure indices (0-based) to include or process.
    reference_molecular_system : molecular system or None, default=None
        Reference molecular system; `None` uses the input molecular system.
    reference_selection_fit : str, list, tuple, or numpy.ndarray, or None, default=None
        Reference atoms paired with `selection_fit` during fitting.
    reference_structure_index : int, default=0
        Zero-based structure index selected from the reference system.
    to_form : str, list of str, or None, default=None
        Target molecular-system form; `None` preserves or infers the input form.
    in_place : bool, default=False
        Whether to modify the input molecular system in place.
    syntax : str, default='MolSysMT'
        Selection syntax used to evaluate `selection` (e.g., 'MolSysMT', 'MDTraj').
    engine : str, default='MolSysMT'
        Backend used to perform the calculation.
    parallel : bool or None, default=None
        Whether to use CPU parallelism, or `None` to use the configured default.
    num_threads : int or None, default=None
        Number of CPU worker threads, or `None` to use the configured default.
    use_gpu : bool or None, default=None
        A GPU request warns and uses the native CPU solver.
    gpu_backend : str or None, default=None
        Compatibility option. The supported solver runs on the CPU.
    precision : {'single', 'double'} or None, default=None
        Coordinate-publication precision, or ``None`` to inherit configuration.
        Native CPU fitting computes in float64 and diagnoses a single request.
        ``'single'`` retains final float32 coordinate quantization where the
        output form permits; native containers store those values as float64.
    skip_digestion : bool, default=False
        Whether to skip MolSysMT's internal argument digestion mechanism.
    return_report : bool, default=False
        Return explicit input pairs, moved atoms and replayable CPU transforms.
        Set use_gpu=False to request the native CPU implementation.
    return_recorda : bool, default=False
        Return the ordinary result together with the Recorda operation.

    Returns
    -------
    molecular system or None or dict or tuple
        A new molecular system with the fitted coordinates (optionally converted
        to ``to_form``) when ``in_place=False``; ``None`` when ``in_place=True``.
        Report mode wraps this value as ``molecular_system`` with a JSON
        ``report``. Anchor mismatch, insufficiency or degeneracy returns
        status 'rejected', a reason and no coordinates or edits.


    Raises
    ------
    NotImplementedMethodError
        If an unsupported engine is requested.
    StructuralInconsistencyError
        If the number of atoms resolved by ``selection_fit`` and
        ``reference_selection_fit`` differ, or if either fit selection is
        collinear and therefore cannot define a unique three-dimensional
        rigid transformation.


    Notes
    -----
    The Rust CPU kernel solves a symmetric 4 by 4 eigenproblem in float64.
    The eigenvector for the largest eigenvalue gives the unit quaternion
    of the optimal rotation. See `Horn (1987) <https://doi.org/10.1364/JOSAA.4.000629>`_
    and `Kearsley (1989) <https://doi.org/10.1107/S0108767388010128>`_.
    A single pair and multiple structures fitted to one reference use
    the same solver. Threading distributes independent fits. Reporting,
    coordinate publication precision and in-place updates preserve this
    choice. Recorda identifies the solver in ``fit_method``.

    A unique three-dimensional rotation requires at least three non-collinear
    fit atoms in both systems. A fit based on one atom, two atoms, or collinear
    atoms is rejected instead of returning an arbitrary rotation. Repeated atom
    centers do not supply independent anchors. Numerical rank is checked on
    differences from a represented fit point after aligning the length units;
    it uses NumPy's default rank tolerance, not a physical collinearity cutoff.
    All requested structures are validated before any in-place transformation.
    Replay row vectors in nm as ``(X - c) @ R.T + c + t`` using rotation_center,
    rotation and translation for each structure. RMSD measures the fitted
    anchors before any output precision cast. Structure and atom indices
    refer to the inputs.


    See Also
    --------
    :func:`molsysmt.structure.get_rmsd`
        Compute RMSD without changing coordinates.
    :func:`molsysmt.structure.rotate`
        Apply an explicit proper rotation.


    Examples
    --------
    >>> import molsysmt as msm
    >>> molsys = msm.convert(
    ...     msm.systems['pentalanine']['traj_pentalanine.h5msm'],
    ...     structure_indices=[0, 1],
    ... )
    >>> fitted = msm.structure.least_rmsd_fit(
    ...     molsys, selection_fit='atom_type!="H"', structure_indices=[0, 1],
    ...     reference_structure_index=0, use_gpu=False
    ... )
    >>> msm.get(fitted, element='system', n_structures=True)
    2
    >>> result = msm.structure.least_rmsd_fit(molsys, use_gpu=False, return_report=True)
    >>> result["report"]["structure_indices"]
    [0, 1]


    .. admonition:: Tutorial with more examples

       See :ref:`Tutorial_Least_rmsd_fit`.

    .. versionadded:: 1.0.0
    """

    if engine == "MolSysMT":
        import molsysmt.configure as config
        from molsysmt._private.gpu import resolve_use_gpu
        from molsysmt.basic import convert, copy, get, set
        from molsysmt.lib.structure._kernel_inputs import (
            align_coordinates_values_and_unit,
        )

        from . import _fit_report as audit
        from . import rotate, translate

        if reference_molecular_system is None:
            reference_molecular_system = molecular_system
        if reference_selection_fit is None:
            reference_selection_fit = selection_fit

        if return_report:
            moving = audit.atom_axis(
                molecular_system, selection, structure_indices, syntax
            )
            if not moving:
                from molsysmt._private.smonitor import ArgumentError

                raise ArgumentError(
                    "selection",
                    caller="molsysmt.structure.least_rmsd_fit",
                    message="Select at least one atom to move.",
                )
            report = audit.start_report(
                molecular_system, structure_indices, reference_structure_index, moving
            )
            selection_fit = audit.atom_axis(
                molecular_system, selection_fit, structure_indices, syntax
            )
            reference_selection_fit = audit.atom_axis(
                reference_molecular_system,
                reference_selection_fit,
                [reference_structure_index],
                syntax,
            )
            selection, syntax = moving, "MolSysMT"
            if len(selection_fit) != len(reference_selection_fit):
                return audit.rejected(report, "anchor_mismatch")
            report["atom_correspondence"] = [
                list(pair)
                for pair in zip(selection_fit, reference_selection_fit, strict=True)
            ]
            if len(selection_fit) < 3:
                return audit.rejected(report, "insufficient_anchors")
            report["group_correspondence"] = audit.pair_groups(
                molecular_system,
                reference_molecular_system,
                selection_fit,
                reference_selection_fit,
            )

        # Obtain query fit coordinates
        coordinates = get(
            molecular_system,
            element="atom",
            selection=selection_fit,
            structure_indices=structure_indices,
            syntax=syntax,
            coordinates=True,
        )

        # Obtain reference fit coordinates
        reference_coordinates = get(
            reference_molecular_system,
            element="atom",
            selection=reference_selection_fit,
            structure_indices=reference_structure_index,
            syntax=syntax,
            coordinates=True,
        )

        # Align coordinate arrays and units
        fit_coords, ref_coords, length_unit = align_coordinates_values_and_unit(
            coordinates,
            reference_coordinates,
        )

        if fit_coords.shape[1] != ref_coords.shape[1]:
            raise StructuralInconsistencyError(
                reason="reference selection and selection needs to have the same number of atoms",
                caller="molsysmt.structure.least_rmsd_fit",
            )

        def _has_unique_rotation(frame):
            if frame.shape[0] < 3:
                return False
            # Mean subtraction can introduce a spurious direction for duplicates.
            relative = frame - frame[0]
            return np.linalg.matrix_rank(relative) >= 2

        if not all(_has_unique_rotation(frame) for frame in fit_coords):
            if return_report:
                return audit.rejected(report, "degenerate_anchors")
            raise StructuralInconsistencyError(
                reason=(
                    "selection_fit must contain at least three non-collinear "
                    "points to define a unique three-dimensional rotation"
                ),
                caller="molsysmt.structure.least_rmsd_fit",
            )
        if not all(_has_unique_rotation(frame) for frame in ref_coords):
            if return_report:
                return audit.rejected(report, "degenerate_anchors")
            raise StructuralInconsistencyError(
                reason=(
                    "reference_selection_fit must contain at least three "
                    "non-collinear points to define a unique three-dimensional rotation"
                ),
                caller="molsysmt.structure.least_rmsd_fit",
            )

        # Estimate payload size and resolve GPU execution
        payload = fit_coords.shape[0] * fit_coords.shape[1]
        _use_gpu = resolve_use_gpu(use_gpu, payload)
        if return_report and _use_gpu:
            raise NotImplementedMethodError(
                method="GPU fit transform reports. Set use_gpu=False."
            )
        if captures_outputs():
            record_selection(
                "fit_selection",
                atom_indices=selection_fit,
                reference_atom_indices=reference_selection_fit,
                moving_atom_indices=selection,
                structure_indices=structure_indices,
            )
            record_execution(
                "fit_method",
                engine=engine,
                objective="unweighted_rigid_least_squares",
                solver="horn_kearsley_unit_quaternion" if not _use_gpu else None,
                device="gpu" if _use_gpu else "cpu",
                in_place=in_place,
                precision=config.precision,
                reference_structure_index=int(reference_structure_index),
            )

        fitted_coords = None

        if _use_gpu:
            # Extract coordinates for the selection to be moved
            selection_coordinates = get(
                molecular_system,
                element="atom",
                selection=selection,
                structure_indices=structure_indices,
                syntax=syntax,
                coordinates=True,
            )

            # Align coordinates to move to the fit length unit
            coords_dtype = np.float32 if config.precision == "single" else np.float64
            coords_to_move = np.asarray(
                puw.get_value(selection_coordinates, to_unit=length_unit),
                dtype=coords_dtype,
            )

            # Taichi Lang backend
            if config.gpu_backend == "taichi":
                try:
                    __import__("taichi")

                    taichi_available = True
                except ImportError:
                    taichi_available = False
                    from molsysmt._private.smonitor import GpuNotAvailableWarning

                    warn(
                        GpuNotAvailableWarning(
                            reason="the taichi package is not installed"
                        )
                    )

                if taichi_available:
                    from molsysmt.lib.structure.get_least_rmsd_taichi import (
                        least_rmsd_fit as _kernel,
                    )

                    fitted_coords = _kernel(coords_to_move, fit_coords, ref_coords)

            # Retired experimental CUDA branch.
            if fitted_coords is None:
                from molsysmt.lib.structure.get_least_rmsd_cuda import (
                    least_rmsd_fit as _kernel,
                )

                fitted_coords = _kernel(coords_to_move, fit_coords, ref_coords)

            # Wrap coordinates back to quantity
            fitted_coords = puw.quantity(fitted_coords, length_unit)
            del (
                coordinates,
                reference_coordinates,
                fit_coords,
                ref_coords,
                coords_to_move,
                selection_coordinates,
            )

            if in_place:
                set(
                    molecular_system,
                    selection=selection,
                    structure_indices=structure_indices,
                    syntax=syntax,
                    coordinates=fitted_coords,
                    skip_digestion=True,
                )
                del fitted_coords
                return None
            else:
                tmp_molecular_system = copy(molecular_system)
                set(
                    tmp_molecular_system,
                    selection=selection,
                    structure_indices=structure_indices,
                    syntax=syntax,
                    coordinates=fitted_coords,
                    skip_digestion=True,
                )
                del fitted_coords

                if config.precision == "single":
                    if puw.is_quantity(tmp_molecular_system):
                        tmp_molecular_system = puw.quantity(
                            puw.get_value(tmp_molecular_system).astype(np.float32),
                            puw.get_unit(tmp_molecular_system),
                        )

                if to_form is None:
                    return tmp_molecular_system
                else:
                    tmp_molecular_system = convert(
                        tmp_molecular_system, to_form=to_form
                    )
                    return tmp_molecular_system

        # Native CPU fitting pipeline
        if fitted_coords is None:
            fit_coords = fit_coords.astype(np.float64)
            ref_coords = ref_coords.astype(np.float64)

            if fit_coords.shape[0] == 1 and ref_coords.shape[0] > 1:
                rotation_center, rotation, translation = (
                    _kernels.get_least_rmsd_rotation_and_translation_with_single_reference_structure(
                        ref_coords, fit_coords[0]
                    )
                )
            elif fit_coords.shape[0] > 1 and ref_coords.shape[0] == 1:
                rotation_center, rotation, translation = (
                    _kernels.get_least_rmsd_rotation_and_translation_with_single_reference_structure(
                        fit_coords, ref_coords[0]
                    )
                )
            else:
                rotation_center, rotation, translation = (
                    _kernels.get_least_rmsd_rotation_and_translation(
                        fit_coords, ref_coords
                    )
                )

            if return_report:
                audit.transformations(
                    report,
                    fit_coords,
                    ref_coords,
                    length_unit,
                    rotation_center,
                    rotation,
                    translation,
                )
                audit.record_fit(report)

            rotation_center = puw.quantity(
                rotation_center, length_unit, standardized=True
            )
            translation = puw.quantity(translation, length_unit, standardized=True)

            del (coordinates, reference_coordinates, fit_coords, ref_coords)

            if in_place:
                rotate(
                    molecular_system,
                    rotation=rotation,
                    rotation_center=rotation_center,
                    selection=selection,
                    structure_indices=structure_indices,
                    syntax=syntax,
                    in_place=True,
                )

                translate(
                    molecular_system,
                    translation=translation,
                    selection=selection,
                    structure_indices=structure_indices,
                    syntax=syntax,
                    in_place=True,
                )

                # Post-apply precision settings if single precision is configured
                if config.precision == "single":
                    coords = get(
                        molecular_system,
                        element="atom",
                        selection=selection,
                        structure_indices=structure_indices,
                        syntax=syntax,
                        coordinates=True,
                        skip_digestion=True,
                    )
                    coords_val, coords_unit = puw.get_value_and_unit(coords)
                    set(
                        molecular_system,
                        selection=selection,
                        structure_indices=structure_indices,
                        syntax=syntax,
                        coordinates=puw.quantity(
                            coords_val.astype(np.float32), coords_unit
                        ),
                        skip_digestion=True,
                    )

                del (rotation, rotation_center, translation)
                return (
                    {"molecular_system": None, "report": report}
                    if return_report
                    else None
                )

            else:
                tmp_molecular_system = copy(molecular_system)

                rotate(
                    tmp_molecular_system,
                    rotation=rotation,
                    rotation_center=rotation_center,
                    selection=selection,
                    structure_indices=structure_indices,
                    syntax=syntax,
                    in_place=True,
                )

                translate(
                    tmp_molecular_system,
                    translation=translation,
                    selection=selection,
                    structure_indices=structure_indices,
                    syntax=syntax,
                    in_place=True,
                )

                # Post-apply precision settings if single precision is configured
                if config.precision == "single":
                    if puw.is_quantity(tmp_molecular_system):
                        tmp_molecular_system = puw.quantity(
                            puw.get_value(tmp_molecular_system).astype(np.float32),
                            puw.get_unit(tmp_molecular_system),
                        )
                    else:
                        coords = get(
                            tmp_molecular_system,
                            element="atom",
                            selection=selection,
                            structure_indices=structure_indices,
                            syntax=syntax,
                            coordinates=True,
                            skip_digestion=True,
                        )
                        coords_val, coords_unit = puw.get_value_and_unit(coords)
                        set(
                            tmp_molecular_system,
                            selection=selection,
                            structure_indices=structure_indices,
                            syntax=syntax,
                            coordinates=puw.quantity(
                                coords_val.astype(np.float32), coords_unit
                            ),
                            skip_digestion=True,
                        )

                del (rotation, rotation_center, translation)

                if to_form is not None:
                    tmp_molecular_system = convert(
                        tmp_molecular_system, to_form=to_form
                    )
                if return_report:
                    return {"molecular_system": tmp_molecular_system, "report": report}
                return tmp_molecular_system

    else:
        raise NotImplementedMethodError()
