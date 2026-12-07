from collections.abc import Mapping

from ...smonitor import ArgumentError


def digest_platform_properties(platform_properties, caller=None):
    if platform_properties is None:
        return None
    if isinstance(platform_properties, Mapping):
        properties = dict(platform_properties)
        if all(
            isinstance(name, str) and name.strip() and isinstance(value, str)
            for name, value in properties.items()
        ):
            return properties
    raise ArgumentError(
        "platform_properties",
        value=platform_properties,
        caller=caller,
        message="platform_properties must map nonblank property names to string values.",
    )
