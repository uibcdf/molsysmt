"""Declaring the redesigned tools addon without importing a browser at startup."""

from argdigest import arg_digest
from smonitor import signal


def _create_tools(view):
    """Import the expert API when a view first requests its tools."""
    from ._api import _MolSysMTTools

    return _MolSysMTTools(view)


@signal(tags=["addon"])
@arg_digest(config="molsysviewer_molsysmt._argdigest")
def get_addon(*, skip_digestion=False):
    """Declaring MolSysMT tools for the compatible Viewer host.

    Parameters
    ----------
    skip_digestion : bool, default=False
        Whether to skip argument digestion for a trusted internal call.

    Returns
    -------
    molsysviewer.AddonSpec
        A lazy per-view expert facade and Studio panels organized by MolSysMT module.

    Raises
    ------
    RuntimeError
        If the host lacks the view-lifetime boundary required by the facade.
    """
    from molsysviewer import AddonPanelSpec, AddonSpec, AddonWorkspaceSpec, MolSysView

    from molsysmt import __version__

    from ._module_panels import MODULE_PANELS

    if not isinstance(getattr(MolSysView, "closed", None), property):
        raise RuntimeError(
            "MolSysMT tools require a Viewer host with the closed-view lifecycle "
            "boundary. Update MolSysViewer to a qualified compatible version."
        )
    return AddonSpec(
        name="molsysmt",
        package="molsysmt",
        version=__version__,
        description="MolSysMT scientific tools bound to this view's molecular system.",
        state_factory=_create_tools,
        workspaces=(
            AddonWorkspaceSpec(
                id="molsysmt",
                title="MolSysMT",
                entry_panel="basic",
                description="MolSysMT tools for this molecular system.",
                order=10,
            ),
        ),
        panels=(
            AddonPanelSpec(
                id="basic",
                title="Basic",
                order=10,
                widget_class="molsysviewer_molsysmt._panel._SystemPanel",
                description="Remove atoms, extract a subset or copy the molecular system independently.",
            ),
            *(
                AddonPanelSpec(
                    id=panel.module,
                    title=panel.title,
                    order=10 * order,
                    widget_class=f"{panel.__module__}.{panel.__name__}",
                    description=panel.description,
                )
                for order, panel in enumerate(MODULE_PANELS, 2)
            ),
        ),
        meta={"status": "experimental"},
    )
