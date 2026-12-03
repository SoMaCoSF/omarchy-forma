#!/usr/bin/env python3
# Tests for the token meter (v0.5.6, founder 2026-12-03:
# "can it calc the token size in real time in a widget
# and show it").
#
# The contract:
#   - ONE arithmetic: bin/forma-chat's compute_budget is
#     the only window computation; verb_ask and the
#     estimate verb both call it, and the estimate's
#     numbers equal the ask's recorded budget exactly for
#     identical inputs (fixture-proven in
#     tests/test_forma_chat.py, EstimateAgreementTests);
#   - THE METER in the Chat tab beside the ask box: three
#     live numbers (prompt, window, answer budget) from
#     forma-chat estimate, repriced on the draft's
#     text-changed signal; overflow stated in words
#     BEFORE Ask is pressed; a down lane or an unstated
#     window is named, never papered over with invented
#     numbers;
#   - THE WIDGET: the token-pressure declaration in
#     forma's widget set, sourced from the probe's
#     tokenPressure block (fixture-proven in
#     tests/test_forma_widgets.py).
#
# Layers: structural pins on the sources (always run)
# and the rig scenarios in tests/qml_meter_check.py
# (skip with the reason stated when no rig is
# reachable). The shell's real rendering stays
# UNVERIFIED until the founder's box, as every wave.

import json
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
PLUGIN = os.path.dirname(HERE)
CHECK = os.path.join(HERE, "qml_meter_check.py")


def _read(name):
    with open(os.path.join(PLUGIN, name)) as fh:
        return fh.read()


class MeterWiringTests(unittest.TestCase):
    """The panel side, pinned on the source: the meter
    exists beside the ask box, is fed by the estimate
    verb through its own Process, and reprices on the
    draft's text-changed signal."""

    def test_one_computation_two_callers(self):
        chat = _read(os.path.join("bin", "forma-chat"))
        # compute_budget is defined once and called by
        # both the ask and the estimate — no second
        # estimator anywhere in the verb.
        self.assertEqual(chat.count("def compute_budget"), 1)
        self.assertGreaterEqual(
            chat.count("compute_budget("), 3)  # def + 2 calls
        self.assertEqual(
            chat.count("def estimate_prompt_tokens"), 1)
        self.assertIn("def verb_estimate", chat)
        self.assertIn('"estimate"', chat)

    def test_meter_beside_the_ask_box(self):
        qml = _read("Panel.qml")
        self.assertIn('objectName: "chatMeter"', qml)
        self.assertIn("text: root.meterText()", qml)
        # The meter sits after the ask row, before the
        # thread-awareness caption.
        ask = qml.index('text: chatAskProcess.running '
                        '? "…" : "Ask"')
        meter = qml.index('objectName: "chatMeter"')
        caption = qml.index('"Thread-aware: each ask sends '
                            'the last "')
        self.assertLess(ask, meter)
        self.assertLess(meter, caption)

    def test_reprice_triggers(self):
        qml = _read("Panel.qml")
        # The draft's own signal.
        self.assertIn("onTextChanged: root.scheduleEstimate()",
                      qml)
        # The estimate rides its own waitForEnd Process
        # (one small JSON object — safe, unlike docs).
        self.assertIn("id: estimateProcess", qml)
        self.assertIn('"estimate",', qml)
        self.assertIn("root.onEstimateResult(text)", qml)
        # The debounce coalesces keystrokes.
        self.assertIn("id: chatEstimateTimer", qml)
        self.assertIn("onTriggered: root.refreshEstimate()",
                      qml)

    def test_meter_states_the_unknowns(self):
        qml = _read("Panel.qml")
        self.assertIn("the Tessera lane is ", qml)
        self.assertIn("the lane reports no window", qml)
        self.assertIn("would refuse before sending", qml)
        # The overflow face uses the chat's existing
        # failure red — and the meter adds NO new gold.
        self.assertIn('"#c0392b"', qml)
        self.assertEqual(qml.count('"#C9A227"'), 4)

    def test_probe_carries_the_standing_block(self):
        probe = _read(os.path.join("bin", "forma-probe"))
        self.assertIn("tokenPressure", probe)
        self.assertIn('"$here/forma-chat" estimate', probe)
        self.assertIn("promptEstimate: .promptEstimate",
                      probe)


def _find_rig():
    env = os.environ.get("FORMA_QML_RIG")
    candidates = []
    if env:
        candidates.append(env)
    candidates.append(os.path.join(os.path.dirname(PLUGIN),
                                   "qml-rig"))
    for path in candidates:
        python = os.path.join(path, "venv", "bin", "python")
        if os.path.isfile(os.path.join(path, "render.py")) \
                and os.path.isfile(python):
            return path
    return None


RIG = _find_rig()

RIGGED = unittest.skipUnless(
    RIG is not None,
    "no qml-rig reachable (FORMA_QML_RIG unset and no "
    "../qml-rig sibling) — the meter scenarios skip; the "
    "wiring is still pinned by the structural tests above")


@RIGGED
class TestMeterInRig(unittest.TestCase):

    def _scenario(self, name):
        python = os.path.join(RIG, "venv", "bin", "python")
        env = dict(os.environ)
        env["FORMA_QML_RIG"] = RIG
        syslibs = os.path.join(
            RIG, "syslibs", "usr", "lib", "x86_64-linux-gnu")
        if os.path.isdir(syslibs):
            env["LD_LIBRARY_PATH"] = syslibs + os.pathsep + \
                env.get("LD_LIBRARY_PATH", "")
        with tempfile.TemporaryDirectory() as home:
            env["HOME"] = home
            proc = subprocess.run(
                [python, CHECK, name], env=env,
                capture_output=True, text=True, timeout=300)
        rows = []
        for line in proc.stdout.splitlines():
            line = line.strip()
            if line.startswith("{"):
                rows.append(json.loads(line))
        self.assertEqual(len(rows), 1,
                         "meter check did not report; stdout:\n"
                         + proc.stdout + "\nstderr tail:\n"
                         + proc.stderr[-2000:])
        row = rows[0]
        self.assertTrue(
            row["ok"],
            "meter scenario %s failed: %s\nstderr tail:\n%s"
            % (name, json.dumps(row, indent=2),
               proc.stderr[-2000:]))
        self.assertEqual(proc.returncode, 0)

    def test_standing_scenario(self):
        self._scenario("standing")

    def test_overflow_scenario(self):
        self._scenario("overflow")

    def test_nocapacity_scenario(self):
        self._scenario("nocapacity")

    def test_down_scenario(self):
        self._scenario("down")


if __name__ == "__main__":
    unittest.main()
