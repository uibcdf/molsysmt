"""Admitted fields of the native MolecularMechanicsDict form."""

from molsysmt._private.mechanics_parameters import ATOM_UNITS, SETTINGS

molecular_mechanics_parameters = SETTINGS | set(ATOM_UNITS)
