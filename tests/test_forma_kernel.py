#!/usr/bin/env python3
# Tests for the kernel lane (v0.4.0): the Forma-Pipe -> kernel
# recipe translator in bin/forma-run, the two-lane comparison
# envelope, bin/forma-kernel-install, and the probe's kernel
# standing. VM-side and headless, same posture as
# test_forma.py: fakes stand in for the real binaries (a
# shape-true fake forma whose invariants are the real
# engine's measured battery numbers, and a fake bridge that
# computes the recipe with plain AABB arithmetic). The REAL
# exercise — real forma 0.4.0 + the real OpenGeometry bridge,
# run on this VM — is recorded in BUILD.md (v0.4.0 section);
# this suite proves the plugin's own decisions.
#
# Run: python3 -m unittest discover -s tests -v

import importlib.machinery
import importlib.util
import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
PLUGIN = os.path.dirname(HERE)
BIN = os.path.join(PLUGIN, "bin")
FIXTURES = os.path.join(HERE, "fixtures")
KERNEL_PIN = "61c05b12790a534dbb3c7a8a94fd4f9d98ffac07"

_loader = importlib.machinery.SourceFileLoader(
    "forma_run_kernel", os.path.join(BIN, "forma-run"))
_spec = importlib.util.spec_from_loader("forma_run_kernel", _loader)
runmod = importlib.util.module_from_spec(_spec)
_loader.exec_module(runmod)

BOX = "part = box(2, 1, 0.5)\n"
SHELL = "part = box(2, 1, 0.5, z0=0) | shell(0.05, open_top=true)\n"
CUT = "part = box(2, 1, 0.5) | cut(box(0.4, 1.2, 0.6))\n"
BEVEL = "part = box(2, 1, 0.5) | bevel(vertical, 0.1, segs=1)\n"


def refusal(script):
    try:
        runmod.translate_script(script)
    except runmod._Refuse as r:
        return str(r)
    raise AssertionError("expected a refusal")


class TranslatorTests(unittest.TestCase):
    def test_plain_box(self):
        t = runmod.translate_script(BOX)
        self.assertEqual(t["part"], "part")
        self.assertEqual(t["recipe"]["base"],
                         {"size": [2.0, 1.0, 0.5],
                          "center": [0.0, 0.0, 0.0]})
        self.assertEqual(t["recipe"]["ops"], [])

    def test_box_z0_sets_bottom(self):
        t = runmod.translate_script("box(2, 1, 0.5, z0=0)\n")
        self.assertEqual(t["recipe"]["base"]["center"],
                         [0.0, 0.0, 0.25])
        self.assertIsNone(t["part"])

    def test_box_at(self):
        t = runmod.translate_script("box(1, 1, 1, at=(2, 3, 4))")
        self.assertEqual(t["recipe"]["base"]["center"],
                         [2.0, 3.0, 4.0])

    def test_cut(self):
        t = runmod.translate_script(CUT)
        self.assertEqual(t["recipe"]["ops"],
                         [{"op": "cut", "size": [0.4, 1.2, 0.6],
                           "center": [0.0, 0.0, 0.0]}])

    def test_cut_at_override(self):
        t = runmod.translate_script(
            "box(2, 1, 0.5) | cut(box(0.4, 0.4, 0.6), at=(0.5, 0, 0))")
        self.assertEqual(t["recipe"]["ops"][0]["center"],
                         [0.5, 0.0, 0.0])

    def test_shell_open_top_default(self):
        t = runmod.translate_script("box(2, 1, 0.5) | shell(0.05)")
        op = t["recipe"]["ops"][0]
        self.assertEqual(op["op"], "shell")
        self.assertEqual(op["t"], 0.05)
        self.assertTrue(op["open_top"])
        self.assertEqual(op["size"], [2.0, 1.0, 0.5])

    def test_shell_closed(self):
        t = runmod.translate_script(SHELL.replace("true", "false"))
        self.assertFalse(t["recipe"]["ops"][0]["open_top"])

    def test_multiline_chain(self):
        t = runmod.translate_script(
            "part = box(2, 1, 0.5, z0=0)\n  | shell(0.05)\n")
        self.assertEqual(t["recipe"]["ops"][0]["op"], "shell")
        self.assertEqual(t["recipe"]["base"]["center"],
                         [0.0, 0.0, 0.25])

    def test_mat_is_a_note_not_an_op(self):
        t = runmod.translate_script(
            'part = box(1, 1, 1) | mat("steel", color=(0.5, 0.5, 0.5))')
        self.assertEqual(t["recipe"]["ops"], [])
        self.assertEqual(len(t["notes"]), 1)

    def test_bevel_refused(self):
        self.assertIn("no kernel equivalent", refusal(BEVEL))

    def test_cyl_base_refused(self):
        self.assertIn("box family", refusal("part = cyl(0.5, 1)"))

    def test_cyl_cutter_refused(self):
        self.assertIn("box cutters only",
                      refusal("box(2, 1, 0.5) | cut(cyl(0.5, 1))"))

    def test_shell_after_cut_refused(self):
        self.assertIn("plain base box",
                      refusal("box(2, 1, 0.5) | cut(box(0.4, 1.2, 0.6))"
                              " | shell(0.05)"))

    def test_add_refused(self):
        self.assertIn("subtraction only",
                      refusal("box(1, 1, 1) | add(box(1, 1, 1))"))

    def test_multi_statement_refused(self):
        self.assertIn("one statement",
                      refusal("a = box(1, 1, 1)\nb = box(2, 2, 2)\n"))

    def test_non_literal_refused(self):
        self.assertIn("not a numeric literal",
                      refusal("box(1 + 1, 1, 1)"))

    def test_panel_default_sample_refused(self):
        # The panel's shipped flange sample cuts with cylinders:
        # the lane must refuse it, by name, not approximate it.
        sample = ("flange = box(4, 2, 0.4)\n"
                  "  | cut(cyl(0.5, 1))\n")
        self.assertIn("box cutters only", refusal(sample))


class LaneCase(unittest.TestCase):
    """forma-run with the fake forma + fake bridge in place."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.state_dir = os.path.join(self.tmp.name, "forma-state")
        bin_dir = os.path.join(self.state_dir, "bin")
        os.makedirs(bin_dir)
        for name, fixture in (("forma", "fake-forma-measures"),
                              ("forma-og-bridge", "fake-og-bridge")):
            dst = os.path.join(bin_dir, name)
            shutil.copy(os.path.join(FIXTURES, fixture), dst)
            os.chmod(dst, 0o755)
        self._env = os.environ.get("FORMA_STATE_DIR")
        os.environ["FORMA_STATE_DIR"] = self.state_dir
        for var in ("FORMA_FAKE_BRIDGE_DIVERGE", "FORMA_FAKE_BRIDGE_FAIL"):
            os.environ.pop(var, None)
        # Runs land in the runs folder (the runsDir setting,
        # ~/Forma/runs by default): point the setting at a
        # fixture folder so no test run writes the real home.
        env = dict(os.environ)
        out = subprocess.run(
            [os.path.join(BIN, "forma-state"), "set", "runsDir",
             os.path.join(self.tmp.name, "runs-out")],
            env=env, capture_output=True, text=True, timeout=60)
        self.assertEqual(out.returncode, 0, out.stderr)

    def tearDown(self):
        if self._env is None:
            os.environ.pop("FORMA_STATE_DIR", None)
        else:
            os.environ["FORMA_STATE_DIR"] = self._env
        for var in ("FORMA_FAKE_BRIDGE_DIVERGE", "FORMA_FAKE_BRIDGE_FAIL"):
            os.environ.pop(var, None)
        self.tmp.cleanup()


class LaneTests(LaneCase):
    def test_compared_pass_and_receipt_carries_both_lanes(self):
        env = runmod.run("eval", BOX, kernel=True)
        self.assertTrue(env["ok"])
        k = env["kernel"]
        self.assertEqual(k["status"], "compared")
        self.assertEqual(k["verdict"], "PASS")
        self.assertAlmostEqual(k["delta"]["volume"], 0.0, places=9)
        self.assertEqual(k["kernel_lane"]["pin"], KERNEL_PIN)
        kinds = [o["kind"] for o in env["outputs"]]
        self.assertIn("kernel-glb", kinds)
        receipt = json.load(open(env["receipt"]))
        self.assertEqual(receipt["kernel"]["verdict"], "PASS")
        self.assertIn("kernel_lane", receipt["kernel"])
        self.assertIn("forma", receipt["kernel"])

    def test_shell_compared_pass(self):
        env = runmod.run("eval", SHELL, kernel=True)
        self.assertEqual(env["kernel"]["verdict"], "PASS")
        self.assertAlmostEqual(env["kernel"]["forma"]["volume"],
                               0.2305, places=9)

    def test_cut_compared_pass(self):
        env = runmod.run("eval", CUT, kernel=True)
        self.assertEqual(env["kernel"]["verdict"], "PASS")

    def test_bevel_refused_but_forma_run_ok(self):
        env = runmod.run("eval", BEVEL, kernel=True)
        self.assertTrue(env["ok"])
        self.assertEqual(env["kernel"]["status"], "refused")
        self.assertIn("bevel", env["kernel"]["reason"])

    def test_bridge_missing_is_unavailable(self):
        os.remove(os.path.join(self.state_dir, "bin",
                               "forma-og-bridge"))
        env = runmod.run("eval", BOX, kernel=True)
        self.assertEqual(env["kernel"]["status"], "unavailable")
        self.assertIn("forma-kernel-install",
                      env["kernel"]["reason"])

    def test_divergence_is_named(self):
        os.environ["FORMA_FAKE_BRIDGE_DIVERGE"] = "1"
        env = runmod.run("eval", BOX, kernel=True)
        k = env["kernel"]
        self.assertEqual(k["status"], "compared")
        self.assertEqual(k["verdict"], "DIVERGED")
        self.assertTrue(k["problems"])

    def test_bridge_failure_is_failed_not_silent(self):
        os.environ["FORMA_FAKE_BRIDGE_FAIL"] = "1"
        env = runmod.run("eval", BOX, kernel=True)
        self.assertEqual(env["kernel"]["status"], "failed")
        self.assertIn("fake bridge failure", env["kernel"]["reason"])

    def test_kernel_on_render_is_refused_in_the_block(self):
        env = runmod.run("render", BOX, kernel=True)
        self.assertEqual(env["kernel"]["status"], "refused")
        self.assertIn("eval", env["kernel"]["reason"])

    def test_no_kernel_flag_no_block(self):
        env = runmod.run("eval", BOX)
        self.assertNotIn("kernel", env)


class KernelInstallTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = self.tmp.name
        self.state_dir = os.path.join(root, "forma-state")
        self.toolbin = os.path.join(root, "toolbin")
        os.makedirs(self.toolbin)
        cargo = os.path.join(self.toolbin, "cargo")
        shutil.copy(os.path.join(FIXTURES, "fake-cargo-kernel"), cargo)
        os.chmod(cargo, 0o755)
        self.env = dict(os.environ)
        self.env["FORMA_STATE_DIR"] = self.state_dir
        self.env["PATH"] = self.toolbin + os.pathsep + os.environ["PATH"]
        self.env["FAKE_BRIDGE_SRC"] = os.path.join(
            FIXTURES, "fake-og-bridge")

    def tearDown(self):
        self.tmp.cleanup()

    def _install(self, extra_env=None):
        env = dict(self.env)
        if extra_env:
            env.update(extra_env)
        proc = subprocess.run(
            [os.path.join(BIN, "forma-kernel-install")],
            capture_output=True, text=True, env=env, timeout=60)
        return proc, json.loads(proc.stdout)

    def test_install_ok_receipt_and_probe(self):
        proc, result = self._install()
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertTrue(result["ok"])
        self.assertEqual(result["pin"], KERNEL_PIN)
        receipt = json.load(open(os.path.join(
            self.state_dir, "kernel-install.json")))
        self.assertEqual(receipt["pin"], KERNEL_PIN)
        self.assertIn("MPL-2.0", receipt["license"])
        self.assertTrue(os.access(os.path.join(
            self.state_dir, "bin", "forma-og-bridge"), os.X_OK))
        probe = subprocess.run(
            [os.path.join(BIN, "forma-probe")],
            capture_output=True, text=True, env=self.env, timeout=30)
        standing = json.loads(probe.stdout)
        self.assertTrue(standing["kernel"]["installed"])
        self.assertTrue(standing["kernel"]["pinCurrent"])
        self.assertEqual(standing["kernel"]["crateVersion"], "3.0.1")

    def test_unpinned_lock_refused(self):
        crate = os.path.join(self.tmp.name, "crate")
        shutil.copytree(os.path.join(PLUGIN, "kernel-lane"), crate)
        lock = os.path.join(crate, "Cargo.lock")
        text = open(lock).read().replace(
            KERNEL_PIN, "0000000000000000000000000000000000000000")
        open(lock, "w").write(text)
        proc, result = self._install({"FORMA_KERNEL_SRC": crate})
        self.assertEqual(proc.returncode, 1)
        self.assertFalse(result["ok"])
        self.assertIn("refusing to build an unpinned kernel",
                      result["error"])

    # --- the kernel install state as data (marker pair) ---

    def _probe(self):
        probe = subprocess.run(
            [os.path.join(BIN, "forma-probe")],
            capture_output=True, text=True, env=self.env, timeout=30)
        return json.loads(probe.stdout)

    def _write_state_file(self, name, obj):
        os.makedirs(self.state_dir, exist_ok=True)
        with open(os.path.join(self.state_dir, name), "w") as fh:
            json.dump(obj, fh)

    def test_install_success_clears_marker_and_failure(self):
        proc, result = self._install()
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertTrue(result["ok"])
        self.assertFalse(os.path.exists(os.path.join(
            self.state_dir, "kernel-install-inflight.json")))
        self.assertFalse(os.path.exists(os.path.join(
            self.state_dir, "kernel-install-failed.json")))
        kernel = self._probe()["kernel"]
        self.assertEqual(kernel["state"], "installed")
        receipt = json.load(open(os.path.join(
            self.state_dir, "kernel-install.json")))
        self.assertEqual(kernel["since"], receipt["builtAt"])
        self.assertIsNone(kernel["error"])

    def test_install_refusal_before_marker_persists_nothing(self):
        # The unpinned-lock refusal lands BEFORE the marker
        # is written (the pin is verified before the act
        # starts): no marker, no failure record — the state
        # stays absent, and the refusal is stdout-only.
        crate = os.path.join(self.tmp.name, "crate")
        shutil.copytree(os.path.join(PLUGIN, "kernel-lane"), crate)
        lock = os.path.join(crate, "Cargo.lock")
        text = open(lock).read().replace(
            KERNEL_PIN, "0000000000000000000000000000000000000000")
        open(lock, "w").write(text)
        proc, result = self._install({"FORMA_KERNEL_SRC": crate})
        self.assertEqual(proc.returncode, 1)
        self.assertFalse(os.path.exists(os.path.join(
            self.state_dir, "kernel-install-inflight.json")))
        self.assertFalse(os.path.exists(os.path.join(
            self.state_dir, "kernel-install-failed.json")))
        self.assertEqual(self._probe()["kernel"]["state"], "absent")

    def test_install_failure_after_marker_persists_record(self):
        # A bridge that derives the wrong volume fails the
        # smoke AFTER the marker landed: the failure converts
        # into the persisted record the probe then reports.
        bad_bridge = os.path.join(self.tmp.name, "bad-bridge")
        with open(bad_bridge, "w") as fh:
            fh.write("#!/bin/bash\n"
                     "echo '{\"ok\":true,\"volume\":2.0,"
                     "\"kernel\":{\"version\":\"3.0.1\"}}'\n")
        os.chmod(bad_bridge, 0o755)
        proc, result = self._install({"FAKE_BRIDGE_SRC": bad_bridge})
        self.assertEqual(proc.returncode, 1)
        self.assertIn("does not derive a unit box", result["error"])
        self.assertFalse(os.path.exists(os.path.join(
            self.state_dir, "kernel-install-inflight.json")))
        record = json.load(open(os.path.join(
            self.state_dir, "kernel-install-failed.json")))
        self.assertEqual(record["pin"], KERNEL_PIN)
        self.assertIn("does not derive a unit box", record["error"])
        self.assertTrue(record["failedAt"])
        kernel = self._probe()["kernel"]
        self.assertEqual(kernel["state"], "failed")
        self.assertEqual(kernel["since"], record["failedAt"])
        self.assertEqual(kernel["error"], record["error"])

    def test_probe_kernel_state_installing(self):
        self._write_state_file("kernel-install-inflight.json", {
            "startedAt": "2026-12-03T04:00:00-08:00",
            "pin": KERNEL_PIN, "pid": 4242, "act": "kernel"})
        kernel = self._probe()["kernel"]
        self.assertEqual(kernel["state"], "installing")
        self.assertEqual(kernel["since"],
                         "2026-12-03T04:00:00-08:00")
        self.assertIsNone(kernel["error"])
        self.assertFalse(kernel["installed"])

    def test_probe_fresh_state_kernel_absent(self):
        probe = subprocess.run(
            [os.path.join(BIN, "forma-probe")],
            capture_output=True, text=True, env=self.env, timeout=30)
        standing = json.loads(probe.stdout)
        self.assertFalse(standing["kernel"]["installed"])
        self.assertEqual(standing["kernel"]["pinTarget"], KERNEL_PIN)

    def test_kernel_install_verb_executable(self):
        self.assertTrue(os.access(os.path.join(
            BIN, "forma-kernel-install"), os.X_OK))

    # --- the answer contract + toolchain resolution ----------

    def _bare_env(self):
        """An env where the toolchain exists ONLY where the
        test plants it: PATH is the bare system dirs, HOME
        and CARGO_HOME point at empty dirs the test owns."""
        home = os.path.join(self.tmp.name, "bare-home")
        cargo_home = os.path.join(self.tmp.name, "bare-cargo-home")
        os.makedirs(home, exist_ok=True)
        os.makedirs(cargo_home, exist_ok=True)
        env = dict(self.env)
        env["PATH"] = "/usr/bin:/bin"
        env["HOME"] = home
        env["CARGO_HOME"] = cargo_home
        return env, home, cargo_home

    def _run_kernel_install(self, env):
        return subprocess.run(
            [os.path.join(BIN, "forma-kernel-install")],
            capture_output=True, text=True, env=env, timeout=60)

    def test_install_missing_cargo_names_routes(self):
        env, home, cargo_home = self._bare_env()
        if shutil.which("cargo", path=env["PATH"]):
            self.skipTest("a real cargo is on the bare PATH here")
        proc = self._run_kernel_install(env)
        self.assertEqual(proc.returncode, 1)
        # One line, and it is the object (the answer contract).
        self.assertNotIn("\n", proc.stdout.strip())
        result = json.loads(proc.stdout)
        self.assertFalse(result["ok"])
        self.assertIn("cargo not found", result["error"])
        self.assertIn(os.path.join(cargo_home, "bin"),
                      result["error"])
        self.assertIn(os.path.join(home, ".cargo", "bin"),
                      result["error"])
        # Pre-marker: nothing persisted, the state stays absent.
        self.assertFalse(os.path.exists(os.path.join(
            self.state_dir, "kernel-install-inflight.json")))
        self.assertFalse(os.path.exists(os.path.join(
            self.state_dir, "kernel-install-failed.json")))
        self.assertEqual(self._probe()["kernel"]["state"],
                         "absent")

    def test_install_cargo_resolved_from_rustup_home(self):
        # The probe's resolution, mirrored: cargo standing in
        # ~/.cargo/bin (off PATH, no CARGO_HOME) is found and
        # the kernel install completes through it.
        env, home, cargo_home = self._bare_env()
        env.pop("CARGO_HOME", None)
        if shutil.which("cargo", path=env["PATH"]):
            self.skipTest("a real cargo is on the bare PATH here")
        bindir = os.path.join(home, ".cargo", "bin")
        os.makedirs(bindir)
        cargo = os.path.join(bindir, "cargo")
        shutil.copy(os.path.join(FIXTURES, "fake-cargo-kernel"),
                    cargo)
        os.chmod(cargo, 0o755)
        rustc = os.path.join(bindir, "rustc")
        with open(rustc, "w") as fh:
            fh.write("#!/bin/bash\necho 'rustc 1.88.0 (fake)'\n")
        os.chmod(rustc, 0o755)
        proc = self._run_kernel_install(env)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        result = json.loads(proc.stdout)
        self.assertTrue(result["ok"])
        self.assertTrue(os.path.exists(os.path.join(
            self.state_dir, "kernel-install.json")))

    def test_install_killed_mid_build_answers_and_records(self):
        # SIGTERM to the process group mid-build: the EXIT
        # trap answers (one line, the stage named) and the
        # marker converts into the kernel failure record.
        cargo = os.path.join(self.toolbin, "cargo")
        with open(cargo, "w") as fh:
            fh.write("#!/bin/bash\n"
                     "touch \"$FORMA_STATE_DIR/kbuilding\"\n"
                     "sleep 60\n")
        os.chmod(cargo, 0o755)
        proc = subprocess.Popen(
            [os.path.join(BIN, "forma-kernel-install")],
            env=self.env, stdout=subprocess.PIPE,
            stderr=subprocess.PIPE, text=True,
            start_new_session=True)
        sentinel = os.path.join(self.state_dir, "kbuilding")
        deadline = time.time() + 15
        while not os.path.exists(sentinel) and time.time() < deadline:
            time.sleep(0.05)
        self.assertTrue(os.path.exists(sentinel),
                        "the build never started")
        os.killpg(os.getpgid(proc.pid), signal.SIGTERM)
        out, _err = proc.communicate(timeout=15)
        self.assertEqual(proc.returncode, 143)
        result = json.loads(out.strip().splitlines()[-1])
        self.assertFalse(result["ok"])
        self.assertIn("stopped before it could answer",
                      result["error"])
        self.assertIn("building forma-og-bridge with cargo",
                      result["error"])
        record = json.loads(open(os.path.join(
            self.state_dir, "kernel-install-failed.json")).read())
        self.assertEqual(record["error"], result["error"])
        self.assertFalse(os.path.exists(os.path.join(
            self.state_dir, "kernel-install-inflight.json")))
        self.assertFalse(os.path.exists(os.path.join(
            self.state_dir, "kernel-install.json")))

    def test_install_receipt_write_failure_is_named(self):
        proc, result = self._install()
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertTrue(result["ok"])
        receipt = os.path.join(self.state_dir,
                               "kernel-install.json")
        os.remove(receipt)
        os.makedirs(receipt)
        proc = self._run_kernel_install(self.env)
        self.assertEqual(proc.returncode, 1)
        result = json.loads(proc.stdout)
        self.assertFalse(result["ok"])
        self.assertIn("kernel install receipt", result["error"])
        record = json.loads(open(os.path.join(
            self.state_dir, "kernel-install-failed.json")).read())
        self.assertIn("kernel install receipt", record["error"])


if __name__ == "__main__":
    unittest.main()
