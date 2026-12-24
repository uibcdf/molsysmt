"""Exercise the shared result controls with changing output capabilities."""

import shutil
import subprocess

import pytest

from molsysviewer_molsysmt._panel_widgets import RESULT_MARKUP, SHARED_JS


@pytest.mark.skipif(
    shutil.which("node") is None, reason="Node is required for panel checks"
)
def test_result_buttons_follow_the_current_output():
    script = (
        SHARED_JS
        + r"""
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';

const markup = readFileSync(0, 'utf8');
const controls = new Map();
const actions = [];
const parent = {
  insertBefore(button, next) {
    actions.splice(actions.indexOf(button), 1);
    actions.splice(actions.indexOf(next), 0, button);
  },
};
for (const [, key] of markup.matchAll(/data-([a-z-]+)/g)) {
  const control = {
    key, parentNode: parent,
    get nextElementSibling() { return actions[actions.indexOf(this) + 1]; },
    toggleAttribute(name, value) { this[name] = value; },
    addEventListener(event, handler) { this[event] = handler; },
  };
  controls.set(key, control);
  if (key.startsWith('show-') || key === 'new-result') actions.push(control);
}
const el = {querySelector: selector => controls.get(selector.slice(6, -1))};
const result = {id: 'result-1', n_atoms: 4, n_structures: 1, structure_indices: [0]};
const calls = [];
const model = {present_view(...args) { calls.push(args); }};
let busy = false, status;
const render = resultCard(el, model, {}, {
  result: () => result, busy: () => busy,
  update(value, message) { busy = value; status = message; },
});
const host = ['notebook', 'window'];
function check(expected) {
  render(result, {}, host, busy);
  const visible = actions.filter(b => b.key.startsWith('show-') && !b.hidden);
  assert.deepEqual(visible.map(b => b.key.slice(5)), expected);
  assert.deepEqual(visible.filter(b => b['data-preferred']), visible.slice(0, 1));
  assert.ok(visible.every(b => b.disabled === busy));
}
check(host);
let current = ['tab', 'notebook', 'window'];
model.presentation_destinations = () => current;
check(current);
await controls.get('show-tab').click();
assert.deepEqual(calls, [['result-1', 'tab']]);
assert.equal(status, 'Result shown in a tab.');
current = ['window'];
check(current);
current = [];
check([]);
current = ['window', 'notebook'];
busy = true;
check(current);
await controls.get('show-window').click();
assert.equal(calls.length, 1);
"""
    )
    completed = subprocess.run(
        ["node", "--input-type=module", "-e", script],
        input=RESULT_MARKUP,
        text=True,
        capture_output=True,
        timeout=10,
    )
    assert completed.returncode == 0, completed.stderr
