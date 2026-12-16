from numbers import Integral

from molsysmt._private.smonitor import ArgumentError


def digest_group_templates(group_templates, caller=None):
    if (
        isinstance(group_templates, dict)
        and (
            group_templates
            or caller
            == "molsysmt.third_party.openmm.build_parameterized_system.build_parameterized_system"
        )
        and all(
            isinstance(index, Integral)
            and not isinstance(index, bool)
            and index >= 0
            and isinstance(template, str)
            and template.strip()
            for index, template in group_templates.items()
        )
    ):
        return {int(index): template for index, template in group_templates.items()}
    raise ArgumentError("group_templates", value=group_templates, caller=caller)
