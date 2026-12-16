from numbers import Real

import numpy as np
import pandas as pd
from depdigest import dep_digest

from molsysmt import pyunitwizard as puw
from molsysmt._private.argdigest import arg_digest
from molsysmt._private.mechanics_parameters import (
    ATOM_UNITS,
    SETTING_UNITS,
    validate_setting,
)

# Preserve the legacy native mechanics module namespace.
from molsysmt._private.smonitor import *  # noqa: F403
from molsysmt._private.smonitor import ArgumentError
from molsysmt._recorda import captures_outputs, record_execution, recorded_call

_CALLER = "molsysmt.native.MolecularMechanics"


def _atom_values(name, value, size):
    """Check the positional axis before pandas can align or broadcast values."""
    if np.ma.isMaskedArray(value):
        raise ValueError("Supply explicit missing entries instead of a masked array.")
    if name != "atom_ff_type" and puw.is_quantity(value):
        from molsysmt._private.argdigest.argument._quantity_parsing import (
            charge_magnitude,
        )

        if puw.get_dimensionality(value) != puw.get_dimensionality(
            puw.quantity(1.0, ATOM_UNITS[name])
        ):
            raise ValueError("Supply an array of charges.")
        value = charge_magnitude(value)
    array = np.asarray(value, dtype=object)
    if array.ndim != 1 or (size is not None and len(array) != size):
        raise ValueError("Supply one value per atom on the current axis.")
    present = array[~pd.isna(array)]
    if name == "atom_ff_type":
        if any(not isinstance(v, str) for v in present):
            raise ValueError("Force-field types must be text or missing.")
        return pd.array(array, dtype="string[python]", copy=True)
    if any(not isinstance(v, Real) or isinstance(v, (bool, np.bool_)) for v in present):
        raise ValueError("Charges must be numbers or missing.")
    if not np.isfinite(present.astype(float)).all():
        raise ValueError("Charges must be finite or missing.")
    if name == "formal_charge" and any(int(v) != v for v in present):
        raise ValueError("Formal charges must be integral.")
    dtype = "Int64" if name == "formal_charge" else "Float64"
    return pd.array(array, dtype=dtype, copy=True)


def _normalize_parameter(name, value, size, caller):
    if value is None:
        return None
    try:
        if name in ATOM_UNITS:
            return _atom_values(name, value, size)
        if name in SETTING_UNITS and isinstance(value, str):
            from molsysmt._private.argdigest.argument._quantity_parsing import (
                parse_quantity_string,
            )

            value = parse_quantity_string(name, value, caller)
        validate_setting(name, value)
        if name in SETTING_UNITS:
            unit = SETTING_UNITS[name]
            return puw.quantity(float(puw.get_value(value, to_unit=unit)), unit)
        if isinstance(value, str) and not value.strip():
            raise ValueError("Supply a nonempty name or None.")
        return value.item() if isinstance(value, np.generic) else value
    except ArgumentError:
        raise
    except (TypeError, ValueError, OverflowError) as error:
        raise ArgumentError(
            name, caller=caller, cause=error, message=str(error)
        ) from error


def _update_evidence(changes):
    """Keep the actual scalar requests and bounded per-column coverage."""
    settings, coverage = {}, {}
    for name, value in changes.items():
        if value is None:
            continue
        if name == "particle_parameters":
            from ._particle_parameters import evidence

            settings[name] = evidence(value, None)
        elif name in ATOM_UNITS:
            coverage[name] = int(value.size - value.isna().sum())
        elif name in SETTING_UNITS:
            settings[name] = puw.QuantityRecord.from_quantity(
                value,
                field=f"molsysmt.MolecularMechanics/{name}",
                unit=SETTING_UNITS[name],
            ).to_dict()
        elif isinstance(value, str) and len(value) > 256:
            settings[name] = {"status": "omitted_by_size"}
        else:
            settings[name] = value
    return settings, coverage


class MolecularMechanics:
    """Container for molecular mechanics force-field settings.

    Per-atom force-field parameters (formal_charge, partial_charge,
    atom_ff_type) are grouped in the ``atoms_ff`` DataFrame, indexed by
    atom position (0..n_atoms-1).  The DataFrame is None when no per-atom
    FF data has been assigned. The constructor and property setters convert
    charge quantities to elementary charge and interpret bare numbers in that
    unit. Supply unmasked numeric magnitudes. Use explicit missing entries
    in a bare vector for an incomplete assignment. Columns follow input
    order and must match any existing atom axis,
    including the atom map of a particle table or a saved set.
    ``partial_charge_assignment`` holds an optional detached named-model report.
    ``atom_type_assignment`` holds optional named chemical typing provenance.
    Replacing either property clears its report. Copying retains producer versions.
    H5MSM 1.0 stores this experimental domain on its declared atom axis.
    A parent MolSys can save multiple sets against chemical states.
    ``n_parameter_sets`` counts them separately from the working fields.
    ``particle_parameters`` optionally maps each atom to a distinct particle
    and holds the complete particle mass, charge, sigma and epsilon vectors.
    It can include an explicit combining rule and effective pair exceptions.
    Ordered harmonic bonds, harmonic angles and periodic torsions use
    particle indices. Distance constraints and virtual site definitions
    use the same axis. They leave chemical connectivity unchanged.
    Additional particles can carry charge. These vectors are independent of
    atom masses, partial-charge assignments and the current chemical state.
    The flat ``to_dict()`` projection omits both particles and saved sets.
    H5MSM 1.0 preserves both. H5MSM 0.6 supports legacy working fields alone.

    Notes
    -----
    ``forcefield`` identifies the solute parameterization separately from
    ``implicit_solvent`` (for example, OBC1 or OBC2). These are physical-model
    requests, independent of a simulation engine. An execution adapter selects
    its resources or rejects unsupported combinations. Public conversion uses
    supported stored settings before defaults; explicit keywords, including
    ``implicit_solvent=None``, override stored choices without editing them.
    Storing a request does not certify completed parameterization. The current
    construction adapter rejects unsupported nonempty tuning/per-atom requests
    rather than dropping them. Use molecular_mechanics.get_model_recipe for
    requested/default origins and inspected compiled settings.

    Examples
    --------
    >>> import molsysmt as msm
    >>> from molsysmt.native import MolecularMechanics
    >>> q = msm.pyunitwizard.quantity
    >>> ions = MolecularMechanics(partial_charge=q([1.602176634e-19, -1.602176634e-19], "coulomb"))
    >>> [round(value, 12) for value in ions.partial_charge]
    [1.0, -1.0]
    >>> model = MolecularMechanics(particle_parameters={
    ...     "atom_to_particle": [2, 0],
    ...     "mass": q([1., 0., 16.], "Da"),
    ...     "charge": q([0.4, -0.8, 0.4], "elementary_charge"),
    ...     "sigma": q([0., 0., 0.3], "nm"),
    ...     "epsilon": q([0., 0., 0.5], "kJ/mol"),
    ... })
    >>> msm.get(model, n_atoms=True, n_particles=True)
    [2, 3]
    >>> model.particle_parameters["particle_to_atom"].tolist()
    [1, -1, 0]
    >>> table = msm.get(model, particle_parameters=True)
    >>> table["harmonic_bonds"] = dict(
    ...     particle_indices=[[2, 0]], length=q([0.1], "nm"),
    ...     force_constant=q([1000.], "kJ/mol/nm**2"), pbc=False)
    >>> msm.set(model, particle_parameters=table)
    >>> model.particle_parameters["harmonic_bonds"]["particle_indices"].tolist()
    [[2, 0]]
    """

    def __repr__(self):
        """Summarizing stored metadata without reading or rendering payloads."""
        from ._repr import size, summary

        data = vars(self)
        block = data.get("_particle_parameters") or {}
        atoms = size(data.get("atoms_ff"))
        if atoms is None:
            atoms = size(block.get("atom_to_particle"))
        if atoms is None and data.get("_parameter_sets"):
            atoms = data["_parameter_sets"][0][0]["n_atoms"]
        return summary(
            self,
            n_atoms=atoms,
            n_particles=size(block.get("mass")),
            n_parameter_sets=size(data.get("_parameter_sets")) or 0,
            forcefield=data.get("forcefield") is not None,
        )

    def __init__(
        self,
        forcefield=None,
        water_model=None,
        implicit_solvent=None,
        non_bonded_method=None,
        cutoff_distance=None,
        switch_distance=None,
        dispersion_correction=None,
        ewald_error_tolerance=None,
        constraints=None,
        flexible_constraints=None,
        rigid_water=None,
        hydrogen_mass=None,
        salt_concentration=None,
        kappa=None,
        solute_dielectric=None,
        solvent_dielectric=None,
        formal_charge=None,
        partial_charge=None,
        atom_ff_type=None,
        *,
        particle_parameters=None,
    ):
        """Initialize molecular mechanics parameters."""

        # default values:
        # non_bonded_method='no_cutoff'
        # use_dispersion_correction=False
        # ewald_error_tolerance=0.0001
        # flexible_constraints=False
        # rigid_water=True
        # ignore_external_bonds=False
        # implicit_solvent_salt_conc=0.0 mol/L
        # implicit_solvent_kappa=0.0 1/nm
        # solute_dielectric=1.0
        # solvent_dielectric=78.5

        # Per-atom FF parameters: stored in atoms_ff DataFrame
        self.atoms_ff = None
        self._parameter_sets = None
        self._particle_parameters = None
        self.partial_charge_assignment = None
        self.atom_type_assignment = None
        if formal_charge is not None:
            self.formal_charge = formal_charge
        if partial_charge is not None:
            self.partial_charge = partial_charge
        if atom_ff_type is not None:
            self.atom_ff_type = atom_ff_type

        if particle_parameters is not None:
            self.particle_parameters = particle_parameters
        self.forcefield = forcefield

        self.non_bonded_method = non_bonded_method
        self.cutoff_distance = cutoff_distance
        self.switch_distance = switch_distance
        self.dispersion_correction = dispersion_correction
        self.ewald_error_tolerance = ewald_error_tolerance

        self.hydrogen_mass = hydrogen_mass

        self.constraints = constraints
        self.flexible_constraints = flexible_constraints

        self.water_model = water_model
        self.rigid_water = rigid_water
        # self.residue_templates = residue_templates
        # self.ignore_external_bonds = ignore_external_bonds

        self.implicit_solvent = implicit_solvent
        self.solute_dielectric = solute_dielectric
        self.solvent_dielectric = solvent_dielectric
        self.salt_concentration = salt_concentration
        self.kappa = kappa

    def __setstate__(self, state):
        """Restore current storage or stage legacy charge arrays for MolSys."""

        legacy_formal_charge = state.pop("formal_charge", None)
        legacy_partial_charge = state.pop("partial_charge", None)
        restored = type(self)()
        self.__dict__.update(restored.__dict__)
        self.__dict__.update(state)
        if legacy_formal_charge is not None:
            self._legacy_formal_charge = legacy_formal_charge
        if legacy_partial_charge is not None:
            self._legacy_partial_charge = legacy_partial_charge

    def __copy__(self):
        """Copying independent mechanics state without running restoration."""
        return self.__deepcopy__({})

    def __deepcopy__(self, memo):
        """Copying stored parameters and producer metadata with one graph memo."""
        from ._copy import _clone

        return _clone(self, memo)

    # ------------------------------------------------------------------
    # atoms_ff helpers
    # ------------------------------------------------------------------

    def _ensure_atoms_ff(self, n_atoms):
        """Create atoms_ff DataFrame if it does not exist yet."""
        if self.atoms_ff is None:
            self.atoms_ff = pd.DataFrame(index=range(n_atoms))

    def _atom_count(self):
        """Return the shared positional axis even after clearing working columns."""
        if self.atoms_ff is not None:
            return len(self.atoms_ff)
        if self._parameter_sets:
            return self._parameter_sets[0][0]["n_atoms"]
        if self._particle_parameters is not None:
            return len(self._particle_parameters["atom_to_particle"])
        return None

    def _get_atoms_ff_column(self, column):
        """Return the column values, or None if absent/all-null."""
        if self.atoms_ff is None or column not in self.atoms_ff.columns:
            return None
        col = self.atoms_ff[column]
        if col.isnull().all():
            return None
        return col.to_numpy(dtype=object)

    def _set_atoms_ff_column(self, column, value):
        """Check direct writes before pandas can strip units or align labels."""
        values = _normalize_parameter(column, value, self._atom_count(), _CALLER)
        self._store_atom_column(column, values)

    def _store_atom_column(self, column, value):
        """Commit a normalized positional column and invalidate its evidence."""
        if value is None:
            if self.atoms_ff is not None and column in self.atoms_ff.columns:
                self.atoms_ff = self.atoms_ff.drop(columns=column)
                if self.atoms_ff.shape[1] == 0:
                    self.atoms_ff = None
        else:
            self._ensure_atoms_ff(len(value))
            self.atoms_ff[column] = value
        if column == "partial_charge":
            self.partial_charge_assignment = None
        elif column == "atom_ff_type":
            self.atom_type_assignment = None

    # ------------------------------------------------------------------
    # Per-atom properties (backed by atoms_ff)
    # ------------------------------------------------------------------

    @property
    def formal_charge(self):
        return self._get_atoms_ff_column("formal_charge")

    @formal_charge.setter
    def formal_charge(self, value):
        self._set_atoms_ff_column("formal_charge", value)

    @property
    def partial_charge(self):
        return self._get_atoms_ff_column("partial_charge")

    @partial_charge.setter
    def partial_charge(self, value):
        self._set_atoms_ff_column("partial_charge", value)

    @property
    def atom_ff_type(self):
        return self._get_atoms_ff_column("atom_ff_type")

    @atom_ff_type.setter
    def atom_ff_type(self, value):
        self._set_atoms_ff_column("atom_ff_type", value)

    # ------------------------------------------------------------------

    @property
    def n_particles(self):
        """Counting the working particles, including those without an atom."""
        if self._particle_parameters is None:
            return None
        return len(self._particle_parameters["mass"])

    @property
    def particle_parameters(self):
        """Returning the complete working particle table or None.

        Read and replace all fields together. ``atom_to_particle`` gives
        distinct zero-based particle positions in atom order. The derived
        ``particle_to_atom`` uses -1 for an extra particle. When supplied,
        the inverse must agree. All vectors use particle order. Mass (Da),
        charge (elementary charge), Lennard-Jones sigma (nm) and epsilon
        (kJ/mol) require finite quantities. Only charges can be negative.

        Supply ``combining_rule`` and ``exceptions`` together for pair queries.
        Use ``"lorentz-berthelot"`` or ``"geometric"``. A complete exception
        table contains unique unordered ``particle_pairs`` and aligned
        quantities ``charge_product`` (squared elementary charge), ``sigma``
        (nm) and ``epsilon`` (kJ/mol). Each row replaces the three mixed
        values. Use an empty dictionary for a known absence of exceptions.
        Omit both fields when the pair model is unknown.

        Optionally include ``harmonic_bonds``, ``harmonic_angles`` and
        ``periodic_torsions`` independently. Each table contains ordered
        ``particle_indices`` (two, three or four distinct indices per row)
        and ``pbc`` (a Boolean or a Boolean per row for spatial wrapping).
        Supply ``length`` (nm) or ``angle`` (radians) and ``force_constant``
        (kJ/mol/nm² or kJ/mol/radian²) for half the constant times the
        squared displacement. For torsions supply positive integer
        ``periodicity``, ``phase`` (radians), signed ``amplitude`` (kJ/mol)
        and ``kind`` (proper, improper or unknown) for each row. Each term
        adds ``amplitude * (1 + cos(periodicity * phi - phase))``. Repeated
        rows contribute separately. Use an empty dictionary for a known
        empty table. Omit a table to leave that family unspecified.

        Supply ``distance_constraints`` as unique unordered pairs in
        ``particle_indices`` with positive ``distance`` targets in nm.
        Supply ``virtual_sites`` as a list of tables with ``kind``,
        ``site_indices``, ordered ``parent_indices`` and parameters for the
        chosen construction. Each site has zero mass and exactly one
        definition. Sites may depend on other sites without cycles.
        Constraints cannot involve dependent sites. Use an empty dictionary
        for zero constraints and an empty list for zero sites. Omit either
        field for unknown coverage.
        """
        from ._particle_parameters import public_values

        return public_values(self._particle_parameters)

    @particle_parameters.setter
    def particle_parameters(self, value):
        from ._particle_parameters import normalize

        self._particle_parameters = normalize(value, self._atom_count(), _CALLER)

    @property
    def n_parameter_sets(self):
        """Returning the number of saved parameter sets, excluding working values."""
        return len(self._parameter_sets or ())

    def to_dict(self):
        """Projecting the legacy working fields without particle data or saved sets."""

        tmp_dict = {
            "formal_charge": self.formal_charge,
            "partial_charge": self.partial_charge,
            "atom_ff_type": self.atom_ff_type,
            "forcefield": self.forcefield,
            "non_bonded_method": self.non_bonded_method,
            "cutoff_distance": self.cutoff_distance,
            "switch_distance": self.switch_distance,
            "dispersion_correction": self.dispersion_correction,
            "ewald_error_tolerance": self.ewald_error_tolerance,
            "hydrogen_mass": self.hydrogen_mass,
            "constraints": self.constraints,
            "flexible_constraints": self.flexible_constraints,
            "water_model": self.water_model,
            "rigid_water": self.rigid_water,
            "implicit_solvent": self.implicit_solvent,
            "solute_dielectric": self.solute_dielectric,
            "solvent_dielectric": self.solvent_dielectric,
            "salt_concentration": self.salt_concentration,
            "kappa": self.kappa,
        }

        return tmp_dict

    @arg_digest()
    def copy(self, *, skip_digestion=False):
        """Copying stored mechanics parameters and producer metadata independently.

        Parameters
        ----------
        skip_digestion : bool, default=False
            Skip argument digestion only for inputs already satisfying this contract.

        Returns
        -------
        MolecularMechanics
            Independent parameters preserving the concrete native type.

        Notes
        -----
        Parameter tables, settings, assignment reports and supported extension
        state are retained with one copy memo, without construction or legacy
        restoration. Canonical tables copy eagerly. This does not add force-field
        calculation or mechanics persistence to H5MSM 0.5.

        Examples
        --------
        >>> mechanics = MolecularMechanics(forcefield='example')
        >>> duplicate = mechanics.copy()
        >>> duplicate is mechanics
        False
        >>> duplicate.forcefield
        'example'

        .. admonition:: User guide

           See :ref:`user-foundations-resident-copying` for native and payload copy contracts.

        .. versionadded:: 1.0.0
        """
        from ._copy import _copy_independently

        return _copy_independently(self, skip_digestion)

    @recorded_call(_CALLER + ".set_parameters", "molecular_mechanics")
    @arg_digest(digestion_source=None, strictness="ignore")
    def set_parameters(
        self, return_non_processed=False, *, return_recorda=False, **kwargs
    ):
        """Updating stored mechanics fields together after validating the complete request.

        Parameters
        ----------
        return_non_processed : bool, default=False
            Return unrecognized keywords with their original spelling and values.
        return_recorda : bool, default=False
            Return the operation record alongside the ordinary result.
        **kwargs : dict
            Case-insensitive MolecularMechanicsDict fields. Supply unit-bearing
            quantities or quantity strings for physical settings. Use positional
            vectors for charges (in elementary charge) and atom types. None
            clears a field. Supply ``particle_parameters`` as a complete
            atom-to-particle map with four quantity vectors, as shown in the
            class example. Include any combining rule, exceptions and bonded
            terms in the same replacement. Unknown keys are left unprocessed.

        Returns
        -------
        None, dict or tuple
            None or the unprocessed keywords, optionally paired with a Recorda view.

        Raises
        ------
        ArgumentError
            If a field is repeated, has incompatible units or type, or uses
            a different atom axis. A failed validation leaves the object intact.

        Notes
        -----
        The first per-atom vector defines the axis of an empty table. Manual
        changes to partial charges or atom types invalidate their own assignment
        reports. The legacy formal_charge column does not edit ChemicalStates.
        Resource and engine support are checked at lookup or construction.

        Examples
        --------
        >>> from molsysmt.native import MolecularMechanics
        >>> settings = MolecularMechanics()
        >>> settings.set_parameters(forcefield="AMBER14", cutoff_distance="10 angstroms")
        >>> settings.set_parameters(True, rigid_water=True, platform="CPU")
        {'platform': 'CPU'}

        .. admonition:: User guide

           See :ref:`user-foundations-native-world-classes-molsysmt-molecularmechanics`.

        .. versionadded:: 1.0.0
        """
        from .molecular_mechanics_dict import molecular_mechanics_parameters

        caller = _CALLER + ".set_parameters"
        if type(return_non_processed) is not bool:
            raise ArgumentError("return_non_processed", caller=caller)
        # This method also partitions mixed keyword dictionaries. Unknown keys
        # must survive digestion so that the caller can pass them on unchanged.
        changes, remaining = {}, {}
        size = self._atom_count()
        for key, value in kwargs.items():
            name = key.lower()
            if (
                name not in molecular_mechanics_parameters
                and name != "particle_parameters"
            ):
                remaining[key] = value
                continue
            if name in changes:
                raise ArgumentError(
                    name, caller=caller, message="Repeated mechanics setting."
                )
            if name == "particle_parameters":
                from ._particle_parameters import normalize

                changes[name] = normalize(value, size, caller)
                if value is not None:
                    size = len(changes[name]["atom_to_particle"])
                continue
            changes[name] = _normalize_parameter(name, value, size, caller)
            if name in ATOM_UNITS and value is not None and size is None:
                size = len(changes[name])

        # Stage column writes on a detached table. Other attributes, including
        # unchanged assignment reports, are only read during this operation.
        staged = MolecularMechanics()
        vars(staged).update(vars(self))
        if self.atoms_ff is not None and changes.keys() & ATOM_UNITS.keys():
            staged.atoms_ff = self.atoms_ff.copy(deep=True)
        for name, value in changes.items():
            if name == "particle_parameters":
                staged._particle_parameters = value
            elif name in ATOM_UNITS:
                staged._store_atom_column(name, value)
            else:
                setattr(staged, name, value)
        if captures_outputs():
            settings, coverage = _update_evidence(changes)
            record_execution(
                "mechanics_update",
                settings=settings,
                n_present_by_column=coverage,
                assigned=sorted(k for k, v in changes.items() if v is not None),
                cleared=sorted(k for k, v in changes.items() if v is None),
                invalidated_reports=[
                    key
                    for key in ("partial_charge_assignment", "atom_type_assignment")
                    if getattr(self, key) is not None and getattr(staged, key) is None
                ],
                n_atoms=staged._atom_count(),
                n_unprocessed=len(remaining),
            )
        vars(self).update(vars(staged))
        return remaining if return_non_processed else None

    def _resources(self, engine):
        from molsysmt.molecular_mechanics import get_engine_forcefield

        return get_engine_forcefield(
            self.forcefield,
            engine=engine,
            water_model=self.water_model,
            implicit_solvent=self.implicit_solvent,
        )

    @arg_digest()
    def get_leap_parameters(self):
        """Looking up the registered LEaP resources for the stored settings.

        Returns
        -------
        dict
            Independent list of leaprc names under forcefield, together with
            the stored water_model and implicit_solvent requests.

        Notes
        -----
        This lookup does not run LEaP or set a simulation's implicit solvent.

        Examples
        --------
        >>> from molsysmt.native import MolecularMechanics
        >>> MolecularMechanics(forcefield="AMBER14").get_leap_parameters()["forcefield"]
        ['leaprc.protein.ff14SB']

        .. admonition:: User guide

           See :ref:`Tutorial_Get_engine_forcefield` for available resources.

        .. versionadded:: 1.0.0
        """
        return dict(
            forcefield=self._resources("LEaP"),
            water_model=self.water_model,
            implicit_solvent=self.implicit_solvent,
        )

    @arg_digest()
    def get_openmm_forcefield_names(self):
        """Looking up OpenMM XML resources without importing OpenMM.

        Returns
        -------
        list of str
            Independent resource names in loading order. A stored implicit
            model takes precedence over a water model.

        Examples
        --------
        >>> from molsysmt.native import MolecularMechanics
        >>> settings = MolecularMechanics(forcefield="AMBER14", water_model="TIP3P")
        >>> settings.get_openmm_forcefield_names()
        ['amber14-all.xml', 'amber14/tip3p.xml']

        .. admonition:: User guide

           See :ref:`Tutorial_Get_engine_forcefield` for the registry.

        .. versionadded:: 1.0.0
        """
        return self._resources("OpenMM")

    @recorded_call(_CALLER + ".to_openmm_ForceField", "molecular_mechanics")
    @arg_digest()
    @dep_digest("openmm")
    def to_openmm_ForceField(self, *, return_recorda=False):
        """Loading an independent OpenMM ForceField from the stored request.

        Parameters
        ----------
        return_recorda : bool, default=False
            Return the operation record alongside the loaded force field.

        Returns
        -------
        openmm.app.ForceField or tuple
            Loaded templates, optionally paired with the Recorda view. A
            topology and a separate construction step are needed for a System.

        Examples
        --------
        >>> from molsysmt.native import MolecularMechanics
        >>> from openmm.app import ForceField
        >>> settings = MolecularMechanics(forcefield="AMBER14")
        >>> isinstance(settings.to_openmm_ForceField(), ForceField)
        True

        .. admonition:: User guide

           See :ref:`Tutorial_Get_engine_forcefield` for loading resources.

        .. versionadded:: 1.0.0
        """
        from openmm import app, version

        from molsysmt._private.scientific_attribution import credit_executed_software

        names = self.get_openmm_forcefield_names()
        field = app.ForceField(*names)
        credit_executed_software(
            "openmm",
            version.version,
            _CALLER + ".to_openmm_ForceField",
            method="ForceField",
            recipe_files=names,
        )
        record_execution(
            "forcefield_resources",
            engine="OpenMM",
            version=version.version,
            resources=names,
            forcefield=self.forcefield,
            water_model=self.water_model,
            implicit_solvent=self.implicit_solvent,
            outcome="templates_loaded",
        )
        return field

    @arg_digest()
    @dep_digest("openmm")
    def get_openmm_System_parameters(self, *, skip_digestion=False):
        """Translating stored options into legacy OpenMM constructor keywords.

        Parameters
        ----------
        skip_digestion : bool, default=False
            Skip argument digestion only for already validated inputs.

        Returns
        -------
        dict
            New keyword dictionary containing OpenMM constants and stored
            settings. Constraint names use the same translation as public
            conversion: None/'none', 'hbonds', 'all bonds' and 'h angles',
            including space, underscore and hyphen spellings.

        Raises
        ------
        ArgumentChoiceError
            If the stored constraint policy is unsupported.
        LibraryNotFoundError
            If the optional OpenMM dependency is unavailable.

        Notes
        -----
        This legacy engine-specific translation does not construct a model or
        certify that every returned keyword is supported by every OpenMM
        constructor. Stored fields remain unchanged. Public conversion and
        force evaluation retain their own capability/refusal contracts; an
        effective engine-neutral recipe is tracked separately under #582.

        Examples
        --------
        >>> from molsysmt.native import MolecularMechanics
        >>> from openmm import app
        >>> settings = MolecularMechanics(
        ...     non_bonded_method='no_cutoff', constraints='all_bonds')
        >>> settings.get_openmm_System_parameters()['constraints'] is app.AllBonds
        True

        .. versionadded:: 1.0.0
        """

        from openmm import app

        parameters = {}

        if self.non_bonded_method == "no_cutoff":
            parameters["nonbondedMethod"] = app.NoCutoff
        elif self.non_bonded_method == "cutoff_non_periodic":
            parameters["nonbondedMethod"] = app.CutoffNonPeriodic
        elif self.non_bonded_method == "cutoff_periodic":
            parameters["nonbondedMethod"] = app.CutoffPeriodic
        elif self.non_bonded_method == "Ewald":
            parameters["nonbondedMethod"] = app.Ewald
        elif self.non_bonded_method == "PME":
            parameters["nonbondedMethod"] = app.PME
        elif self.non_bonded_method == "LJPME":
            parameters["nonbondedMethod"] = app.LJPME
        else:
            raise NotImplementedError()

        if self.cutoff_distance is not None:
            parameters["nonbondedCutoff"] = puw.convert(
                self.cutoff_distance, to_form="openmm.unit", to_unit="nm"
            )

        if self.switch_distance is not None:
            parameters["switchDistance"] = puw.convert(
                self.switch_distance, to_form="openmm.unit", to_unit="nm"
            )

        from molsysmt._private.engine_constraints import openmm_constraints

        parameters["constraints"] = openmm_constraints(
            self.constraints,
            caller="molsysmt.native.MolecularMechanics.get_openmm_System_parameters",
        )

        parameters["hydrogenMass"] = self.hydrogen_mass
        parameters["rigidWater"] = self.rigid_water
        # parameters['removeCMMotion']=self.remove_cm_motion
        parameters["flexibleConstraints"] = self.flexible_constraints

        if self.implicit_solvent is not None:
            if self.implicit_solvent == "HCT":
                parameters["implicitSolvent"] = app.HCT
            elif self.implicit_solvent == "OBC1":
                parameters["implicitSolvent"] = app.OBC1
            elif self.implicit_solvent == "OBC2":
                parameters["implicitSolvent"] = app.OBC2
            elif self.implicit_solvent == "GBn":
                parameters["implicitSolvent"] = app.GBn
            elif self.implicit_solvent == "GBn2":
                parameters["implicitSolvent"] = app.GBn2
            else:
                raise NotImplementedError

            parameters["implicitSolventSaltConc"] = puw.convert(
                self.salt_concentration, to_unit="mole/liter", to_form="openmm.unit"
            )
            parameters["implicitSolventKappa"] = puw.convert(
                self.kappa, to_unit="1/nm", to_form="openmm.unit"
            )
            parameters["soluteDielectric"] = self.solute_dielectric
            parameters["solventDielectric"] = self.solvent_dielectric

        else:
            parameters["implicitSolvent"] = None

        return parameters
