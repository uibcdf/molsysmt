"""Identify the serialized OpenMM System shared by multiple producers."""

from hashlib import sha256


def system_sha256(system):
    """Hash the exact engine XML, including force and particle order."""
    from openmm import XmlSerializer

    return sha256(XmlSerializer.serialize(system).encode()).hexdigest()
