#!/usr/bin/env python3
# Tests for run history with rerun (panel-details item 2,
# founder 2026-12-03 ~05:28 PT).
#
# The contract:
#   - the Script tab lists the previous runs from the runs
#     root: each run's script, its verdict line, its time —
#     reduced by bin/forma-history from the persisted
#     receipts (the receipt IS the run envelope), never
#     invented by the panel;
#   - each row carries a Rerun press: the stored script
#     executes as a NEW run through forma-run (new receipt
#     + artifacts; the old run is never overwritten —
#     augment-only), with the row's subcommand and kernel
#     flag, so the rerun reproduces the original act;
#   - the SEE discipline (0.4.5) and the preview (item 1,
#     incl. its auto-open setting) apply to reruns as to
#     any operator-triggered run — they ride the same
#     runProcess terminal branches;
#   - a receipt that does not parse is counted and skipped,
#     never dressed as a run; a run whose script file is
#     gone keeps its row (verdict is history) with script
#     null and no working Rerun.
#
# Layers: verb tests against planted receipts (always
# run), structural pins on the panel wiring (always run),
# and the H2 actuation proof through the shared harness
# kit (stated skip when no rig is reachable): the real
# Panel.qml from a fixture tree — stub forma-history, stub
# forma-run — has loadHistory() and rerunRun() driven on
# its root, and the stub run verb's side-effect (the argv
# it was reached with, the stored script inside it) is
# asserted on disk.

import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
PLUGIN = os.path.dirname(HERE)
BIN = os.path.join(PLUGIN, "bin")
HISTORY = os.path.join(BIN, "forma-history")


def _panel():
    with open(os.path.join(PLUGIN, "Panel.qml")) as fh:
        return fh.read()


class HistoryVerbTests(unittest.TestCase):
    """bin/forma-history against planted receipts."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.state = os.path.join(self.tmp.name, "forma-state")
        self.runs = os.path.join(self.state, "runs")
        os.makedirs(self.runs)
        self.env = dict(os.environ)
        self.env["FORMA_STATE_DIR"] = self.state
        # v0.5.7: the verb reads every runs root (the
        # output root included), so the fixture HOME is
        # isolated too — an unisolated HOME lets the
        # operator's real ~/Forma/runs into the rows.
        self.env["HOME"] = os.path.join(self.tmp.name, "home")
        os.makedirs(self.env["HOME"])

    def tearDown(self):
        self.tmp.cleanup()

    def plant(self, stamp, envelope, script_text="box(1, 1, 1)",
              age=0):
        script_path = os.path.join(self.runs, stamp + "-eval.forma")
        if script_text is not None:
            with open(script_path, "w") as fh:
                fh.write(script_text)
            envelope.setdefault("script", script_path)
        receipt = os.path.join(self.runs, stamp + ".receipt.json")
        with open(receipt, "w") as fh:
            json.dump(envelope, fh)
        if age:
            old = time.time() - age
            os.utime(receipt, (old, old))
        return receipt

    def history(self, *args):
        out = subprocess.run([HISTORY, *args], env=self.env,
                             capture_output=True, text=True,
                             timeout=30)
        self.assertEqual(out.returncode, 0, out.stderr)
        return json.loads(out.stdout)

    def test_rows_newest_first_with_verdict_and_script(self):
        self.plant("20261203-040000-1111", {
            "ok": True, "subcommand": "eval", "ms": 42,
            "measures": {"volume": 1.0, "watertight": True,
                         "verts": 8, "faces": 6},
            "outputs": [{"kind": "glb", "path": "/x/a.glb",
                         "bytes": 10}],
        }, script_text="box(1, 1, 1)", age=3600)
        self.plant("20261203-050000-2222", {
            "ok": True, "subcommand": "render", "ms": 87,
            "render": os.path.join(self.runs,
                                   "20261203-050000-2222.png"),
            "measures": {"volume": 2.88786, "watertight": True,
                         "verts": 72, "faces": 144},
        }, script_text="flange = box(4, 2, 0.4)")
        rows = self.history()["runs"]
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0]["stamp"], "20261203-050000-2222")
        self.assertEqual(rows[0]["script"], "flange = box(4, 2, 0.4)")
        self.assertIn("volume 2.88786", rows[0]["verdict"])
        self.assertIn("72 verts / 144 faces", rows[0]["verdict"])
        self.assertTrue(rows[0]["image"].endswith(".png"))
        self.assertEqual(rows[1]["stamp"], "20261203-040000-1111")
        self.assertIn("eval · ok · 42 ms", rows[1]["verdict"])

    def test_kernel_flag_and_verdict_ride_the_row(self):
        self.plant("20261203-050000-3333", {
            "ok": True, "subcommand": "eval", "ms": 50,
            "kernel": {"status": "compared", "verdict": "PASS",
                       "forma": {"volume": 3.0, "watertight": True,
                                 "verts": 8, "faces": 6}},
        })
        row = self.history()["runs"][0]
        self.assertIs(row["kernel"], True)
        self.assertIn("kernel PASS", row["verdict"])
        self.assertIn("volume 3.0", row["verdict"])

    def test_failed_run_keeps_its_row(self):
        self.plant("20261203-050000-4444", {
            "ok": False, "subcommand": "eval",
            "error": "forma eval exited 3",
        })
        row = self.history()["runs"][0]
        self.assertIs(row["ok"], False)
        self.assertIn("FAILED", row["verdict"])
        self.assertIsNotNone(row["script"])

    def test_missing_script_file_keeps_row_with_null_script(self):
        self.plant("20261203-050000-5555", {
            "ok": True, "subcommand": "eval", "ms": 1,
            "script": os.path.join(self.runs, "gone.forma"),
        }, script_text=None)
        row = self.history()["runs"][0]
        self.assertIsNone(row["script"])
        self.assertIn("eval · ok", row["verdict"])

    def test_unreadable_receipt_counted_and_skipped(self):
        self.plant("20261203-050000-6666", {
            "ok": True, "subcommand": "eval", "ms": 1})
        bad = os.path.join(self.runs,
                           "20261203-060000-7777.receipt.json")
        with open(bad, "w") as fh:
            fh.write("{not json")
        result = self.history()
        self.assertEqual(len(result["runs"]), 1)
        self.assertEqual(result["unreadable"], 1)

    def test_empty_and_absent_runs_root(self):
        self.assertEqual(self.history(),
                         {"runs": [], "unreadable": 0})
        env = dict(self.env)
        env["FORMA_STATE_DIR"] = os.path.join(self.tmp.name,
                                              "no-such-state")
        out = subprocess.run([HISTORY], env=env,
                             capture_output=True, text=True,
                             timeout=30)
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertEqual(json.loads(out.stdout),
                         {"runs": [], "unreadable": 0})

    def test_limit_bounds_the_list(self):
        for i in range(5):
            self.plant("20261203-05000%d-%d" % (i, i), {
                "ok": True, "subcommand": "eval", "ms": i},
                age=100 - i)
        self.assertEqual(len(self.history("--limit", "2")["runs"]), 2)
        self.assertEqual(len(self.history()["runs"]), 5)


class HistoryBindingTests(unittest.TestCase):
    """The panel wiring, pinned structurally."""

    def test_history_seat_and_verbs(self):
        qml = _panel()
        self.assertIn('title: "Previous runs"', qml)
        self.assertIn('objectName: "runHistoryEmpty"', qml)
        self.assertIn("no previous runs yet", qml)
        self.assertIn("function loadHistory()", qml)
        self.assertIn("historyProcess.command = [historyPath]", qml)
        self.assertIn('readonly property string historyPath', qml)
        self.assertIn("bin/forma-history", qml)

    def test_rerun_reproduces_the_act(self):
        qml = _panel()
        self.assertIn("function rerunRun(row)", qml)
        # The editor takes the stored script, then the run
        # proceeds with the row's subcommand + kernel flag.
        self.assertIn("scriptField.text = row.script", qml)
        self.assertIn('root.runForma(String(row.subcommand || "eval"),',
                      qml)
        self.assertIn("row.kernel === true", qml)
        # The press is bound to the row, and disabled without
        # a script or while a run is in flight.
        self.assertIn("onClicked: root.rerunRun(modelData)", qml)
        self.assertIn('typeof modelData.script === "string"', qml)

    def test_history_refreshes_with_the_runs(self):
        qml = _panel()
        # On open, and after every runProcess terminal branch
        # (beside the finishRunPreview calls), plus the
        # section's own Refresh press.
        self.assertGreaterEqual(qml.count("root.loadHistory()"), 4)
        self.assertIn("onClicked: root.loadHistory()", qml)


def _kit():
    rig_env = os.environ.get("FORMA_QML_RIG")
    candidates = []
    if rig_env:
        candidates.append(rig_env)
    candidates.append(os.path.join(os.path.dirname(PLUGIN), "qml-rig"))
    for path in candidates:
        if os.path.isfile(os.path.join(path, "harness_kit.py")):
            if path not in sys.path:
                sys.path.insert(0, path)
            import harness_kit
            return harness_kit, path
    return None, None


kit, RIG = _kit()

HISTORY_STUB = """#!/usr/bin/env python3
import json, sys
print(json.dumps({"runs": [{
  "stamp": "20261203-050000-2222", "at": "2026-12-03 05:00:00",
  "subcommand": "render", "ok": True, "ms": 87,
  "verdict": "render · ok · 87 ms · volume 2.88786",
  "script": %s,
  "image": "", "kernel": False, "receipt": "/fixture/r.receipt.json"
}], "unreadable": 0}))
"""

RUN_STUB = """#!/bin/sh
printf '%s\\n' "$@" >> "$ACT_MARKER"
printf '{"ok": true, "subcommand": "render", "ms": 12, "outputs": []}\\n'
"""


@unittest.skipIf(kit is None, "harness_kit not importable")
class TestRerunActuationProof(unittest.TestCase):
    """H2's proof for Rerun: the press reaches the verb,
    carrying the stored script; a scriptless row actuates
    nothing."""

    def setUp(self):
        rig = kit.find_rig(PLUGIN, "FORMA_QML_RIG")
        if rig is None:
            self.skipTest("no qml-rig reachable (FORMA_QML_RIG "
                          "unset and no ../qml-rig sibling)")
        self.rig = rig
        self.tmp = tempfile.mkdtemp(prefix="forma-hist-")
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.home = os.path.join(self.tmp, "home")
        os.makedirs(self.home)
        self.marker = os.path.join(self.tmp, "marker.txt")

    def _fixture_tree(self, script):
        tree = os.path.join(self.tmp, "tree")
        os.makedirs(os.path.join(tree, "bin"))
        for name in os.listdir(PLUGIN):
            if name.endswith(".qml"):
                shutil.copy(os.path.join(PLUGIN, name),
                            os.path.join(tree, name))
        hist = os.path.join(tree, "bin", "forma-history")
        with open(hist, "w", encoding="utf-8") as fh:
            fh.write(HISTORY_STUB % json.dumps(script))
        os.chmod(hist, 0o755)
        run = os.path.join(tree, "bin", "forma-run")
        with open(run, "w", encoding="utf-8") as fh:
            fh.write(RUN_STUB)
        os.chmod(run, 0o755)
        return tree

    def _drive(self, tree):
        return kit.drive(self.rig, {
            "qml": os.path.join(tree, "Panel.qml"),
            "home": self.home,
            "env": {"ACT_MARKER": self.marker},
            "calls": ["loadHistory()", "rerunRun(runHistory[0])"],
            "between_ms": 3000,
            "wait_expr": "previewHasRun === true",
            "wait_ms": 15000,
            "pump_ms": 1500,
            "reads": ["runSummary", "previewHasRun"],
        })

    def test_rerun_reaches_the_verb_with_the_stored_script(self):
        tree = self._fixture_tree("flange = box(4, 2, 0.4)")
        result = self._drive(tree)
        self.assertTrue(result["created"])
        self.assertTrue(result["wait_held"], result)
        kit.assert_side_effect(self, self.marker,
                               "flange = box(4, 2, 0.4)")
        with open(self.marker) as fh:
            argv = fh.read()
        self.assertIn("render", argv)
        self.assertIn("--script", argv)
        self.assertTrue(result["reads"]["previewHasRun"])

    def test_scriptless_row_actuates_nothing(self):
        tree = self._fixture_tree(None)
        result = self._drive(tree)
        self.assertTrue(result["created"])
        self.assertFalse(os.path.exists(self.marker),
                         "a row with no script must not reach "
                         "the run verb")


if __name__ == "__main__":
    unittest.main()
