#!/usr/bin/env python3
# Tests for the RUNS FOLDER (the output root): runs are the
# operator's work product, so they land in a visible folder —
# ~/Forma/runs by default, or the panel's runsDir setting —
# never in the state dir's plumbing. Fixtures per the build
# brief:
#   - a run under a fixture HOME lands its full artifact set
#     + receipt in ~/Forma/runs, nothing run-shaped in the
#     state dir;
#   - a changed setting redirects the NEXT run; the runs
#     already made stay where they are (augment-only);
#   - an unwritable root refuses the run BEFORE the act,
#     naming the folder — no forma invocation, no silent
#     fallback to the state dir;
#   - the receipt's own fields resolve to real files in the
#     output root;
#   - the probe reports the output root and its writability,
#     and counts receipts there.
#
# Run: python3 -m unittest discover -s tests -v

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
PLUGIN = os.path.dirname(HERE)
BIN = os.path.join(PLUGIN, "bin")
FIXTURES = os.path.join(HERE, "fixtures")
PIN = "ead121e73d28bb0b7fd02a2b6e63fa5e7c076fb8"
REPO = "https://example.invalid/forma.git"


class RunsDirCase(unittest.TestCase):
    """Isolated forma state dir + fixture HOME + fake
    toolchain, forma installed through the real installer."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = self.tmp.name
        self.state_dir = os.path.join(root, "forma-state")
        self.home = os.path.join(root, "home")
        self.toolbin = os.path.join(root, "toolbin")
        self.fakebin = os.path.join(root, "fakebin")
        for d in (self.home, self.toolbin, self.fakebin):
            os.makedirs(d)
        for name, src in (("git", "fake-git"),
                          ("cargo", "fake-cargo")):
            dst = os.path.join(self.toolbin, name)
            shutil.copy(os.path.join(FIXTURES, src), dst)
            os.chmod(dst, 0o755)
        # The installer resolves the toolchain the way the
        # probe does (PATH, then the rustup home): under this
        # fixture HOME the rustup home is empty, so a fake
        # rustc stands on PATH beside the fake cargo.
        rustc = os.path.join(self.toolbin, "rustc")
        with open(rustc, "w") as fh:
            fh.write("#!/bin/sh\necho 'rustc 1.88.0 (fake)'\n")
        os.chmod(rustc, 0o755)
        for name, src in (("forma", "fake-forma"),
                          ("forma-server", "fake-forma-server"),
                          ("forma-mcp", "fake-forma-mcp")):
            dst = os.path.join(self.fakebin, name)
            shutil.copy(os.path.join(FIXTURES, src), dst)
            os.chmod(dst, 0o755)
        self.argv_log = os.path.join(root, "argv.log")
        self.env = dict(os.environ)
        self.env.update({
            "FORMA_STATE_DIR": self.state_dir,
            "HOME": self.home,
            "FORMA_REPO_URL": REPO,
            "FAKE_FORMA_FIXTURE": os.path.join(FIXTURES,
                                               "fixture-tree"),
            "FAKE_FORMA_BIN": self.fakebin,
            "FAKE_FORMA_HEAD": PIN,
            "FORMA_FAKE_ARGV_LOG": self.argv_log,
            "TESSERA_HOME": os.path.join(root, "no-tessera"),
            "PATH": self.toolbin + os.pathsep + os.environ["PATH"],
        })
        out = self.sh(os.path.join(BIN, "forma-install"))
        self.assertEqual(out.returncode, 0, out.stderr + out.stdout)
        self.assertTrue(json.loads(out.stdout)["ok"])

    def tearDown(self):
        self.tmp.cleanup()

    def sh(self, *argv, env=None, stdin=""):
        return subprocess.run(argv, env=env or self.env,
                              input=stdin, capture_output=True,
                              text=True, timeout=60)

    def run_verb(self, *args):
        out = self.sh(os.path.join(BIN, "forma-run"), *args)
        self.assertEqual(out.returncode, 0, out.stderr)
        return json.loads(out.stdout)

    def state(self, *args):
        out = self.sh(os.path.join(BIN, "forma-state"), *args)
        self.assertEqual(out.returncode, 0, out.stderr)
        return out

    def probe(self):
        out = self.sh(os.path.join(BIN, "forma-probe"))
        self.assertEqual(out.returncode, 0, out.stderr)
        return json.loads(out.stdout)

    def default_root(self):
        return os.path.join(self.home, "Forma", "runs")

    def argv_log_text(self):
        if not os.path.isfile(self.argv_log):
            return ""
        with open(self.argv_log) as fh:
            return fh.read()


class DefaultRootTests(RunsDirCase):

    def test_runs_land_in_home_forma_runs_not_state_dir(self):
        env = self.run_verb("eval", "--script", "box(1, 1, 1)")
        self.assertTrue(env["ok"], env)
        root = self.default_root()
        self.assertEqual(env["runsDir"], root)
        # The full artifact set: script, GLB, receipt.
        self.assertTrue(env["script"].startswith(root), env)
        self.assertTrue(os.path.isfile(env["script"]))
        glb = env["outputs"][0]["path"]
        self.assertTrue(glb.startswith(root), env)
        self.assertTrue(os.path.isfile(glb))
        self.assertTrue(env["receipt"].startswith(root), env)
        self.assertTrue(os.path.isfile(env["receipt"]))
        # Nothing run-shaped in the state dir.
        self.assertFalse(os.path.exists(
            os.path.join(self.state_dir, "runs")))

    def test_render_and_draw_land_in_the_root(self):
        env = self.run_verb("render", "--script", "box(1, 1, 1)")
        self.assertTrue(env["ok"], env)
        self.assertTrue(env["render"].startswith(
            self.default_root()), env)
        self.assertTrue(os.path.isfile(env["render"]))
        env = self.run_verb("draw", "--script", "box(1, 1, 1)")
        self.assertTrue(env["ok"], env)
        self.assertTrue(env["draw"].startswith(
            self.default_root()), env)
        self.assertTrue(os.path.isfile(env["draw"]))

    def test_receipt_fields_resolve_to_real_files(self):
        env = self.run_verb("render", "--script", "box(1, 1, 1)")
        self.assertTrue(env["ok"], env)
        with open(env["receipt"]) as fh:
            receipt = json.load(fh)
        # The persisted receipt is the envelope: every path it
        # names resolves, and none points into the state dir.
        for path in [receipt["script"], env["receipt"],
                     receipt["render"],
                     receipt["outputs"][0]["path"]]:
            self.assertTrue(os.path.isfile(path), path)
            self.assertFalse(path.startswith(self.state_dir), path)
            self.assertTrue(path.startswith(self.default_root()),
                            path)


class SettingTests(RunsDirCase):

    def test_state_default_and_roundtrip(self):
        s = json.loads(self.state("get").stdout)
        self.assertEqual(s["runsDir"], "")
        self.state("set", "runsDir", "/tmp/somewhere/else")
        s = json.loads(self.state("get").stdout)
        self.assertEqual(s["runsDir"], "/tmp/somewhere/else")
        self.state("set", "runsDir", "")
        s = json.loads(self.state("get").stdout)
        self.assertEqual(s["runsDir"], "")

    def test_changed_setting_redirects_the_next_run_only(self):
        first = self.run_verb("eval", "--script", "box(1, 1, 1)")
        self.assertTrue(first["ok"], first)
        custom = os.path.join(self.tmp.name, "my-runs")
        self.state("set", "runsDir", custom)
        second = self.run_verb("eval", "--script", "box(2, 2, 2)")
        self.assertTrue(second["ok"], second)
        self.assertEqual(second["runsDir"], custom)
        self.assertTrue(second["receipt"].startswith(custom))
        self.assertTrue(os.path.isfile(second["receipt"]))
        # Augment-only: the earlier run stays where it landed,
        # unmoved and unrewritten.
        self.assertTrue(os.path.isfile(first["receipt"]))
        self.assertTrue(first["receipt"].startswith(
            self.default_root()))

    def test_tilde_in_setting_expands(self):
        self.state("set", "runsDir", "~/elsewhere")
        env = self.run_verb("eval", "--script", "box(1, 1, 1)")
        self.assertTrue(env["ok"], env)
        self.assertEqual(env["runsDir"],
                         os.path.join(self.home, "elsewhere"))
        self.assertTrue(os.path.isfile(env["receipt"]))


class UnwritableRootTests(RunsDirCase):

    def test_blocked_root_refuses_before_the_act(self):
        # A regular file where a parent folder must be: the
        # root cannot be created, whatever the uid.
        blocker = os.path.join(self.tmp.name, "blocker")
        with open(blocker, "w") as fh:
            fh.write("not a folder\n")
        root = os.path.join(blocker, "runs")
        self.state("set", "runsDir", root)
        before = self.argv_log_text()
        env = self.run_verb("eval", "--script", "box(1, 1, 1)")
        self.assertFalse(env["ok"], env)
        # The refusal names the folder and the setting.
        self.assertIn(root, env["error"])
        self.assertIn("runsDir", env["error"])
        # Before the act: forma was never invoked for this run.
        self.assertEqual(self.argv_log_text(), before)
        # And no silent fallback: nothing run-shaped appeared
        # in the state dir instead.
        self.assertFalse(os.path.exists(
            os.path.join(self.state_dir, "runs")))

    @unittest.skipIf(os.geteuid() == 0,
                     "root bypasses directory write bits")
    def test_readonly_root_refuses_before_the_act(self):
        root = os.path.join(self.tmp.name, "frozen")
        os.makedirs(root)
        os.chmod(root, 0o500)
        try:
            self.state("set", "runsDir", root)
            before = self.argv_log_text()
            env = self.run_verb("eval", "--script", "box(1, 1, 1)")
            self.assertFalse(env["ok"], env)
            self.assertIn(root, env["error"])
            self.assertIn("not writable", env["error"])
            self.assertEqual(self.argv_log_text(), before)
        finally:
            os.chmod(root, 0o700)


class ProbeTests(RunsDirCase):

    def test_probe_reports_the_output_root(self):
        p = self.probe()
        self.assertEqual(p["output"]["root"], self.default_root())
        self.assertIs(p["output"]["writable"], True)
        self.assertEqual(p["records"]["runReceipts"], 0)
        env = self.run_verb("eval", "--script", "box(1, 1, 1)")
        self.assertTrue(env["ok"], env)
        p = self.probe()
        self.assertEqual(p["records"]["runReceipts"], 1)
        self.assertGreater(p["footprint"]["entries"]["runs"], 0)

    def test_footprint_separates_output_from_state(self):
        # The State tab's two numbers never sum: the state
        # dir's total is machine records only, and a run
        # landing in the output root does not move it — the
        # run's size shows under the runs entry alone.
        before = self.probe()
        env = self.run_verb("eval", "--script", "box(1, 1, 1)")
        self.assertTrue(env["ok"], env)
        after = self.probe()
        self.assertEqual(after["footprint"]["totalBytes"],
                         before["footprint"]["totalBytes"])
        self.assertGreater(after["footprint"]["entries"]["runs"],
                           0)
        self.assertEqual(after["records"]["runReceipts"], 1)

    def test_probe_reports_an_unwritable_root(self):
        blocker = os.path.join(self.tmp.name, "blocker")
        with open(blocker, "w") as fh:
            fh.write("not a folder\n")
        root = os.path.join(blocker, "runs")
        self.state("set", "runsDir", root)
        p = self.probe()
        self.assertEqual(p["output"]["root"], root)
        self.assertIs(p["output"]["writable"], False)


class HistoryReadsTheOutputRootTests(RunsDirCase):
    """bin/forma-history (v0.5.3's reader) resolves the
    same roots the writers do — the sequencing warning's
    fixture: a run written to ~/Forma/runs appears in its
    rows, legacy state-dir runs merge in, and a receipt
    present in both roots reads once, from the root the
    resolution order names first."""

    def history(self):
        out = self.sh(os.path.join(BIN, "forma-history"))
        self.assertEqual(out.returncode, 0, out.stderr)
        return json.loads(out.stdout)

    def test_run_in_output_root_appears_in_history(self):
        env = self.run_verb("eval", "--script", "box(1, 1, 1)")
        rows = self.history()["runs"]
        self.assertEqual(len(rows), 1)
        self.assertTrue(rows[0]["receipt"].startswith(
            self.default_root() + os.sep), rows[0]["receipt"])
        stamp = os.path.basename(env["receipt"])[
            :-len(".receipt.json")]
        self.assertEqual(rows[0]["stamp"], stamp)
        self.assertEqual(rows[0]["script"], "box(1, 1, 1)")

    def test_history_merges_legacy_state_runs(self):
        self.run_verb("eval", "--script", "box(1, 1, 1)")
        legacy = os.path.join(self.state_dir, "runs")
        os.makedirs(legacy)
        with open(os.path.join(
                legacy, "20200101-000000-1111.forma"), "w") as fh:
            fh.write("box(2, 2, 2)")
        with open(os.path.join(
                legacy, "20200101-000000-1111.receipt.json"),
                "w") as fh:
            json.dump({"ok": True, "subcommand": "eval", "ms": 5,
                       "script": os.path.join(
                           legacy, "20200101-000000-1111.forma")},
                      fh)
        rows = self.history()["runs"]
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[1]["stamp"], "20200101-000000-1111")
        self.assertTrue(rows[1]["receipt"].startswith(
            self.state_dir + os.sep), rows[1]["receipt"])
        self.assertEqual(rows[1]["script"], "box(2, 2, 2)")

    def test_history_dedupes_a_receipt_in_both_roots(self):
        env = self.run_verb("eval", "--script", "box(1, 1, 1)")
        legacy = os.path.join(self.state_dir, "runs")
        os.makedirs(legacy)
        shutil.copy(env["receipt"], os.path.join(
            legacy, os.path.basename(env["receipt"])))
        rows = self.history()["runs"]
        self.assertEqual(len(rows), 1)
        self.assertTrue(rows[0]["receipt"].startswith(
            self.default_root() + os.sep), rows[0]["receipt"])


class PanelShapeTests(unittest.TestCase):

    def test_panel_carries_the_runs_folder_setting(self):
        # The setting is a panel control (panel-editing law):
        # the Server tab's Settings seat a Runs folder field
        # persisted through bin/forma-state, and Probe.qml
        # exposes the probe's output block the field and the
        # State tab read.
        with open(os.path.join(PLUGIN, "Panel.qml")) as fh:
            panel = fh.read()
        self.assertIn('"Runs folder"', panel)
        self.assertIn('saveSetting("runsDir", text)', panel)
        self.assertIn("probe.outputRoot", panel)
        self.assertIn("probe.outputWritable", panel)
        with open(os.path.join(PLUGIN, "Probe.qml")) as fh:
            probe = fh.read()
        self.assertIn("outputRoot", probe)
        self.assertIn("outputWritable", probe)
        self.assertIn("cfgRunsDir", probe)

    def test_panel_answers_where_did_it_go(self):
        # The panel answers "where did it go" on its own
        # face: the Script tab states the resolved runs root
        # beside the run controls, a completed run's block
        # names the folder its envelope reported with an
        # Open act aimed at the output root, and the State
        # tab's footprint separates work product from
        # machine records.
        with open(os.path.join(PLUGIN, "Panel.qml")) as fh:
            panel = fh.read()
        self.assertIn("probe.outputRoot", panel)
        self.assertIn("lastRunDir", panel)
        self.assertIn('r.runsDir', panel)
        self.assertIn('"this run landed in: " + root.lastRunDir',
                      panel)
        self.assertIn('"Open runs folder"', panel)
        self.assertIn("openRunsFolder", panel)
        self.assertIn('"xdg-open", dir', panel)
        self.assertIn('"Runs folder (your work product): "',
                      panel)
        self.assertIn('"State dir (machine records): "',
                      panel)


if __name__ == "__main__":
    unittest.main()
