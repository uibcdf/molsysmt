"""Drive the same module and editor routes as the Studio controls."""

from molsysviewer_molsysmt._module_panels import MODULE_PANELS

TASK_MODULES = {
    (group, task): panel.module
    for panel in MODULE_PANELS
    for group, (_, tasks) in panel.groups.items()
    for task in tasks
}


def active_editor(view, endpoint=None):
    widget = view._active_panel_widgets[endpoint][2]
    return getattr(widget, "_editor", widget)


def route_action(view, action, payload, *, endpoint=None):
    _, panel, widget = view._active_panel_widgets[endpoint]
    if panel != "basic":
        if action != "switch_group":
            action = f"{widget._group}.{action}"
        payload = {"activation": widget._activation, **payload}
    view._handle_frontend_event(
        {
            "event": "addon_panel_action",
            "addon": "molsysmt",
            "panel": panel,
            "_panel_endpoint_id": endpoint,
            "content": {"type": "action", "id": action, "payload": payload},
        }
    )


def mount_editor(view, module, group=None, *, endpoint=None, reuse=False):
    active = view._active_panel_widgets.get(endpoint)
    if not reuse or active is None or active[1] != module:
        view._handle_frontend_event(
            {
                "event": "panel_navigate",
                "addon": "molsysmt",
                "panel": module,
                "_panel_endpoint_id": endpoint,
            }
        )
    widget = view._active_panel_widgets[endpoint][2]
    if group is not None and widget._group != group:
        route_action(view, "switch_group", {"group": group}, endpoint=endpoint)
    return active_editor(view, endpoint)


def route_task(view, group, parameters, *, endpoint=None):
    task = parameters.get("task") if isinstance(parameters, dict) else None
    module = TASK_MODULES.get((group, task)) if isinstance(task, str) else None
    if module is not None:
        mount_editor(view, module, group, endpoint=endpoint, reuse=True)
