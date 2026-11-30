"""Preserve runnable Studio tasks and isolate drafts and reviews by module."""

from collections import Counter

import molsysviewer as msv
import numpy as np

import molsysmt as msm
from molsysviewer_molsysmt._analysis_panel import _METHODS as analysis_tasks
from molsysviewer_molsysmt._chemistry_panel import (
    _ASSESSMENTS,
    PREPARATION_TASKS,
)
from molsysviewer_molsysmt._chemistry_panel import (
    _METHODS as chemistry_tasks,
)
from molsysviewer_molsysmt._geometry_panel import _OPERATIONS
from molsysviewer_molsysmt.tools import get_addon
from tests.molsysviewer_molsysmt.panel_routes import mount_editor, route_action
from tests.molsysviewer_molsysmt.test_system_panel import state, transport


def test_registered_modules_open_all_existing_tasks_once():
    expected = {
        "geometry": set(_OPERATIONS),
        "chemistry": set(chemistry_tasks) | PREPARATION_TASKS | _ASSESSMENTS,
        "analysis": set(analysis_tasks),
    }
    routed = Counter()
    with msv.new_view() as view:
        sent = transport(view)
        for panel in get_addon().panels:
            mount_editor(view, panel.id)
            if panel.id == "basic":
                continue
            widget = view._active_panel_widget[2]
            for group, (_, tasks) in widget.groups.items():
                if group != widget._group:
                    route_action(view, "switch_group", {"group": group})
                assert state(sent)["parameters"]["task"] == tasks[0]
                assert widget._editor._allowed_tasks == tasks
                routed.update((group, task) for task in tasks)
    assert routed == Counter(
        (group, task) for group, tasks in expected.items() for task in tasks
    )


def test_switching_structure_tools_keeps_drafts_and_retires_review():
    with msv.demo["pentalanine"] as seed:
        with msv.new_view(seed.molsys, structure_indices=[0]) as view:
            sent = transport(view)
            editor = mount_editor(view, "structure", "geometry")

            def coordinates():
                return msm.pyunitwizard.get_value(
                    view.molsys.structures.coordinates, to_unit="nm"
                )

            coords = coordinates().copy()
            activation = view._active_panel_widget[2]._activation
            route_action(
                view,
                "review",
                {
                    "request_id": 1,
                    "draft": {"source": "all"},
                    "parameters": {"task": "wrap"},
                },
            )
            assert state(sent)["stage"] == "error"
            assert "available in this MolSysMT module" in state(sent)["message"]
            route_action(
                view,
                "review",
                {
                    "request_id": 2,
                    "draft": {"source": "all"},
                    "parameters": {"task": "translate", "dx": "0.1"},
                },
            )
            review = state(sent)
            assert review["stage"] == "review", review["message"]
            route_action(view, "switch_group", {"group": "analysis"})
            assert editor._review is None
            assert state(sent)["parameters"]["task"] == "distances"
            route_action(view, "switch_group", {"group": "geometry"})
            restored = state(sent)
            assert restored["parameters"]["dx"] == "0.1"
            assert restored["draft"]["source"] == "all"
            assert restored["stage"] == "select"

            route_action(
                view,
                "apply",
                {
                    "activation": activation,
                    "request_id": 3,
                    "token": review["review"]["token"],
                },
            )
            assert state(sent) is restored
            np.testing.assert_array_equal(coordinates(), coords)
