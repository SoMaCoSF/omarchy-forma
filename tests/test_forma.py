#!/usr/bin/env python3
# Tests for somacomarchy.forma's logic: the settings store
# (bin/forma-state), the installer (bin/forma-install), the
# server lifecycle (bin/forma-server-ctl), the status probe
# (bin/forma-probe) and the run verb (bin/forma-run, imported
# as a module). VM-side and headless: a fake toolchain (fake
# git + fake cargo materializing fake forma / forma-mcp /
# forma-server binaries) stands in for the real Rust build —
# this VM has no cargo, so the real build path is graded
# UNVERIFIED in BUILD.md; what is exercised here is every
# decision the plugin's own scripts make. QML device
# rendering is likewise UNVERIFIED (no QML runtime here).
#
# Run: python3 -m unittest discover -s tests -v

import importlib.machinery
import importlib.util
import json
import os
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import time
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
PLUGIN = os.path.dirname(HERE)
BIN = os.path.join(PLUGIN, "bin")
FIXTURES = os.path.join(HERE, "fixtures")
PIN = "ead121e73d28bb0b7fd02a2b6e63fa5e7c076fb8"
REPO = "https://example.invalid/forma.git"

_loader = importlib.machinery.SourceFileLoader(
    "forma_run", os.path.join(BIN, "forma-run"))
_spec = importlib.util.spec_from_loader("forma_run", _loader)
runmod = importlib.util.module_from_spec(_spec)
_loader.exec_module(runmod)


def free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


class EnvCase(unittest.TestCase):
    """Base: isolated forma state dir + fake toolchain on PATH."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = self.tmp.name
        self.state_dir = os.path.join(root, "forma-state")
        self.toolbin = os.path.join(root, "toolbin")
        self.fakebin = os.path.join(root, "fakebin")
        os.makedirs(self.toolbin)
        os.makedirs(self.fakebin)
        for name, src in (("git", "fake-git"), ("cargo", "fake-cargo")):
            dst = os.path.join(self.toolbin, name)
            shutil.copy(os.path.join(FIXTURES, src), dst)
            os.chmod(dst, 0o755)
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
            "FORMA_REPO_URL": REPO,
            "FAKE_FORMA_FIXTURE": os.path.join(FIXTURES, "fixture-tree"),
            "FAKE_FORMA_BIN": self.fakebin,
            "FAKE_FORMA_HEAD": PIN,
            "FORMA_FAKE_ARGV_LOG": self.argv_log,
            "TESSERA_HOME": os.path.join(root, "no-tessera"),
            "PATH": self.toolbin + os.pathsep + os.environ["PATH"],
        })

    def tearDown(self):
        # Never leak a fake server into the next test.
        subprocess.run([os.path.join(BIN, "forma-server-ctl"), "stop"],
                       env=self.env, capture_output=True)
        self.tmp.cleanup()

    def sh(self, *argv, env=None, stdin=""):
        return subprocess.run(argv, env=env or self.env,
                              input=stdin, capture_output=True,
                              text=True, timeout=60)

    def state(self, *args):
        return self.sh(os.path.join(BIN, "forma-state"), *args)

    def get_settings(self):
        out = self.state("get")
        self.assertEqual(out.returncode, 0, out.stderr)
        return json.loads(out.stdout)

    def install(self):
        return self.sh(os.path.join(BIN, "forma-install"))

    def install_ok(self):
        out = self.install()
        self.assertEqual(out.returncode, 0, out.stderr + out.stdout)
        result = json.loads(out.stdout)
        self.assertTrue(result["ok"], result)
        return result


class StateTests(EnvCase):
    def test_defaults(self):
        s = self.get_settings()
        self.assertEqual(s["serverPort"], 8791)
        self.assertEqual(s["serverWorkers"], 4)
        self.assertIs(s["strictDefault"], True)
        self.assertEqual(s["renderSize"], 512)
        self.assertIs(s["autoStartServer"], False)
        self.assertIs(s["expanded"], False)

    def test_round_trip_each_key(self):
        for key, value in (("serverPort", "9100"),
                           ("serverWorkers", "9"),
                           ("renderSize", "1024"),
                           ("strictDefault", "false"),
                           ("autoStartServer", "true"),
                           ("expanded", "true")):
            out = self.state("set", key, value)
            self.assertEqual(out.returncode, 0, out.stderr)
        s = self.get_settings()
        self.assertEqual(s["serverPort"], 9100)
        self.assertEqual(s["serverWorkers"], 9)
        self.assertEqual(s["renderSize"], 1024)
        self.assertIs(s["strictDefault"], False)
        self.assertIs(s["autoStartServer"], True)
        self.assertIs(s["expanded"], True)

    def test_clamping(self):
        self.state("set", "serverPort", "80")
        self.assertEqual(self.get_settings()["serverPort"], 1024)
        self.state("set", "serverPort", "70000")
        self.assertEqual(self.get_settings()["serverPort"], 65535)
        self.state("set", "serverWorkers", "0")
        self.assertEqual(self.get_settings()["serverWorkers"], 1)
        self.state("set", "serverWorkers", "99")
        self.assertEqual(self.get_settings()["serverWorkers"], 32)
        self.state("set", "renderSize", "1")
        self.assertEqual(self.get_settings()["renderSize"], 128)

    def test_unknown_key_and_bad_values(self):
        self.assertEqual(self.state("set", "nope", "1").returncode, 2)
        self.assertEqual(
            self.state("set", "strictDefault", "yes").returncode, 2)
        self.assertEqual(
            self.state("set", "serverPort", "abc").returncode, 2)

    def test_corrupt_state_preserved(self):
        os.makedirs(self.state_dir, exist_ok=True)
        path = os.path.join(self.state_dir, "ui-state.json")
        with open(path, "w") as fh:
            fh.write("{not json")
        out = self.state("set", "serverPort", "9101")
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertIn("preserved", out.stderr)
        aside = [f for f in os.listdir(self.state_dir)
                 if f.startswith("ui-state.json.corrupt-")]
        self.assertEqual(len(aside), 1)
        self.assertEqual(self.get_settings()["serverPort"], 9101)


class InstallTests(EnvCase):
    def test_install_ok_and_receipt(self):
        result = self.install_ok()
        self.assertEqual(result["pin"], PIN)
        self.assertEqual(result["version"], "forma 0.4.0")
        receipt = json.loads(open(os.path.join(
            self.state_dir, "install.json")).read())
        self.assertEqual(receipt["pin"], PIN)
        self.assertEqual(receipt["repo"], REPO)
        self.assertEqual(receipt["binaries"],
                         ["forma", "forma-mcp", "forma-server"])
        for b in ("forma", "forma-mcp", "forma-server"):
            path = os.path.join(self.state_dir, "bin", b)
            self.assertTrue(os.access(path, os.X_OK), path)

    def test_install_idempotent_update_path(self):
        self.install_ok()
        result = self.install_ok()  # second run: fetch + checkout
        self.assertEqual(result["pin"], PIN)

    def _bare_env(self):
        """An env where the toolchain exists ONLY where the
        test plants it: PATH carries the fake git and the
        system dirs (guarded — a system cargo would defeat
        the planting), HOME and CARGO_HOME point at empty
        dirs the test owns, so the rustup-home routes the
        verb searches are exactly the ones under test."""
        gitbin = os.path.join(self.tmp.name, "gitbin")
        os.makedirs(gitbin, exist_ok=True)
        dst = os.path.join(gitbin, "git")
        shutil.copy(os.path.join(FIXTURES, "fake-git"), dst)
        os.chmod(dst, 0o755)
        home = os.path.join(self.tmp.name, "bare-home")
        cargo_home = os.path.join(self.tmp.name, "bare-cargo-home")
        os.makedirs(home, exist_ok=True)
        os.makedirs(cargo_home, exist_ok=True)
        env = dict(self.env)
        env["PATH"] = gitbin + os.pathsep + "/usr/bin:/bin"
        env["HOME"] = home
        env["CARGO_HOME"] = cargo_home
        return env, home, cargo_home

    def _skip_if_system_tool(self, env, name):
        if shutil.which(name, path=env["PATH"]):
            self.skipTest("a real %s is on the bare PATH here"
                          % name)

    def test_install_missing_cargo_is_honest(self):
        env, home, cargo_home = self._bare_env()
        self._skip_if_system_tool(env, "cargo")
        out = self.sh(os.path.join(BIN, "forma-install"), env=env)
        self.assertEqual(out.returncode, 1)
        # The answer contract: ONE line on stdout, and it is
        # the JSON object — the fleet CLI parses exactly the
        # last line, so a pretty-printed object (whose last
        # line is its closing brace) reads as no answer.
        self.assertNotIn("\n", out.stdout.strip())
        result = json.loads(out.stdout)
        self.assertFalse(result["ok"])
        self.assertIn("cargo not found", result["error"])
        # The refusal names the routes searched: the rustup
        # home under CARGO_HOME and under HOME.
        self.assertIn(os.path.join(cargo_home, "bin"),
                      result["error"])
        self.assertIn(os.path.join(home, ".cargo", "bin"),
                      result["error"])
        # A pre-marker refusal persists nothing (the probe's
        # absent grading depends on it).
        self.assertFalse(os.path.exists(os.path.join(
            self.state_dir, "install-inflight.json")))
        self.assertFalse(os.path.exists(os.path.join(
            self.state_dir, "install-failed.json")))

    def test_install_missing_rustc_is_named(self):
        # Cargo stands (the fake, on PATH) but rustc stands
        # nowhere: the refusal names rustc and the routes —
        # cargo alone cannot build, and "cargo build failed"
        # an hour later would be the opaque version of this.
        env, home, cargo_home = self._bare_env()
        env["PATH"] = self.toolbin + os.pathsep + "/usr/bin:/bin"
        self._skip_if_system_tool(env, "rustc")
        out = self.sh(os.path.join(BIN, "forma-install"), env=env)
        self.assertEqual(out.returncode, 1)
        self.assertNotIn("\n", out.stdout.strip())
        result = json.loads(out.stdout)
        self.assertFalse(result["ok"])
        self.assertIn("rustc not found", result["error"])
        self.assertIn(os.path.join(home, ".cargo", "bin"),
                      result["error"])
        self.assertFalse(os.path.exists(os.path.join(
            self.state_dir, "install-failed.json")))

    def test_install_missing_jq_answers_one_line(self):
        # jq missing is the one refusal that cannot be built
        # BY jq: it is a printf, and it still answers — one
        # line, parseable, naming jq.
        env = dict(self.env)
        env["PATH"] = self.toolbin  # git + cargo fakes, no jq
        if shutil.which("jq", path=env["PATH"]):
            self.skipTest("jq is in the toolbin here")
        out = self.sh(os.path.join(BIN, "forma-install"), env=env)
        self.assertEqual(out.returncode, 1)
        self.assertNotIn("\n", out.stdout.strip())
        result = json.loads(out.stdout)
        self.assertFalse(result["ok"])
        self.assertIn("jq not found", result["error"])

    def _plant_rustup_toolchain(self, bindir):
        """A cargo + rustc pair standing in a rustup home's
        bin dir, off PATH. The cargo wrapper records how
        cargo and rustc resolve INSIDE the build it runs
        (the verb must put the resolved dir on PATH), then
        delegates to the fixture cargo."""
        os.makedirs(bindir, exist_ok=True)
        log = os.path.join(self.tmp.name, "resolve.log")
        cargo = os.path.join(bindir, "cargo")
        with open(cargo, "w") as fh:
            fh.write(
                "#!/bin/bash\n"
                "{ command -v cargo; command -v rustc; } > \""
                + log + "\"\n"
                "exec \"" + os.path.join(FIXTURES, "fake-cargo")
                + "\" \"$@\"\n")
        os.chmod(cargo, 0o755)
        rustc = os.path.join(bindir, "rustc")
        with open(rustc, "w") as fh:
            fh.write("#!/bin/bash\necho 'rustc 1.88.0 (fake)'\n")
        os.chmod(rustc, 0o755)
        return log

    def test_install_cargo_resolved_from_rustup_home(self):
        # The founder's box shape (2026-12-03): cargo exists
        # in ~/.cargo/bin, the shell never sourced
        # ~/.cargo/env, PATH has no cargo — and Preflight's
        # probe grades the toolchain PRESENT from the same
        # home. The verb resolves it the probe's way.
        env, home, cargo_home = self._bare_env()
        env.pop("CARGO_HOME", None)
        bindir = os.path.join(home, ".cargo", "bin")
        log = self._plant_rustup_toolchain(bindir)
        self._skip_if_system_tool(env, "cargo")
        out = self.sh(os.path.join(BIN, "forma-install"), env=env)
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertTrue(json.loads(out.stdout)["ok"])
        resolved = open(log).read().splitlines()
        self.assertEqual(resolved[0], os.path.join(bindir, "cargo"))
        self.assertEqual(resolved[1], os.path.join(bindir, "rustc"))

    def test_install_cargo_resolved_from_cargo_home(self):
        # The same resolution through $CARGO_HOME/bin, with
        # HOME's own .cargo empty.
        env, home, cargo_home = self._bare_env()
        bindir = os.path.join(cargo_home, "bin")
        log = self._plant_rustup_toolchain(bindir)
        self._skip_if_system_tool(env, "cargo")
        out = self.sh(os.path.join(BIN, "forma-install"), env=env)
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertTrue(json.loads(out.stdout)["ok"])
        resolved = open(log).read().splitlines()
        self.assertEqual(resolved[0], os.path.join(bindir, "cargo"))
        self.assertEqual(resolved[1], os.path.join(bindir, "rustc"))

    def test_install_killed_mid_build_answers_and_records(self):
        # A verb killed mid-build (SIGTERM to its process
        # group — the terminal case) still answers: the EXIT
        # trap's fallback is the last stdout line, naming the
        # stage, and the marker converts into the failure
        # record with the same words. (SIGKILL cannot be
        # trapped by any verb; that case is the caller's —
        # the CLI carries the captured output tail instead.)
        cargo = os.path.join(self.toolbin, "cargo")
        with open(cargo, "w") as fh:
            fh.write("#!/bin/bash\n"
                     "touch \"$FORMA_STATE_DIR/building\"\n"
                     "sleep 60\n")
        os.chmod(cargo, 0o755)
        proc = subprocess.Popen(
            [os.path.join(BIN, "forma-install")], env=self.env,
            stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            text=True, start_new_session=True)
        sentinel = os.path.join(self.state_dir, "building")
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
        self.assertIn("building forma with cargo", result["error"])
        record = json.loads(open(os.path.join(
            self.state_dir, "install-failed.json")).read())
        self.assertEqual(record["error"], result["error"])
        self.assertFalse(os.path.exists(os.path.join(
            self.state_dir, "install-inflight.json")))
        self.assertFalse(os.path.exists(os.path.join(
            self.state_dir, "install.json")))

    def test_install_receipt_write_failure_is_named(self):
        # The receipt write is guarded like every other step:
        # a receipt path that cannot be written (a directory
        # squats on it) refuses by name instead of printing
        # ok:true over a state no surface would grade
        # installed.
        self.install_ok()
        receipt = os.path.join(self.state_dir, "install.json")
        os.remove(receipt)
        os.makedirs(receipt)
        out = self.install()
        self.assertEqual(out.returncode, 1)
        result = json.loads(out.stdout)
        self.assertFalse(result["ok"])
        self.assertIn("install receipt", result["error"])
        record = json.loads(open(os.path.join(
            self.state_dir, "install-failed.json")).read())
        self.assertIn("install receipt", record["error"])

    def test_install_copy_failure_is_named(self):
        # The copy step is guarded: a cp that fails on the
        # state bin dir refuses by name (before this, the
        # copy was unguarded — a failed copy over a standing
        # binary would have sailed through the version check
        # on the OLD binary and printed ok:true).
        stubbin = os.path.join(self.tmp.name, "stubbin")
        os.makedirs(stubbin)
        stub = os.path.join(stubbin, "cp")
        with open(stub, "w") as fh:
            fh.write(
                "#!/bin/bash\n"
                "for a in \"$@\"; do\n"
                "  case \"$a\" in */forma-state/bin/*)\n"
                "    echo 'cp: stubbed copy failure' >&2; exit 1;;\n"
                "  esac\n"
                "done\n"
                "exec /bin/cp \"$@\"\n")
        os.chmod(stub, 0o755)
        env = dict(self.env)
        env["PATH"] = stubbin + os.pathsep + env["PATH"]
        out = self.sh(os.path.join(BIN, "forma-install"), env=env)
        self.assertEqual(out.returncode, 1)
        result = json.loads(out.stdout)
        self.assertFalse(result["ok"])
        self.assertIn("copying it into", result["error"])
        record = json.loads(open(os.path.join(
            self.state_dir, "install-failed.json")).read())
        self.assertIn("copying it into", record["error"])
        self.assertFalse(os.path.exists(os.path.join(
            self.state_dir, "install.json")))

    def test_install_wrong_remote_refused(self):
        self.install_ok()
        env = dict(self.env)
        env["FORMA_REPO_URL"] = "https://example.invalid/other.git"
        out = self.sh(os.path.join(BIN, "forma-install"), env=env)
        self.assertEqual(out.returncode, 1)
        result = json.loads(out.stdout)
        self.assertFalse(result["ok"])
        self.assertIn("points at", result["error"])

    def test_install_marker_present_during_build(self):
        # The marker is the install state as data: a cargo
        # that snapshots the state dir mid-build must find
        # it already there (written BEFORE the build starts),
        # naming this act.
        probe_dir = os.path.join(self.tmp.name, "build-probe")
        os.makedirs(probe_dir)
        cargo = os.path.join(self.toolbin, "cargo")
        with open(cargo, "w") as fh:
            fh.write(
                "#!/bin/bash\n"
                "cp \"$FORMA_STATE_DIR/install-inflight.json\" \""
                + probe_dir + "/marker.json\"\n"
                "exec \"" + os.path.join(FIXTURES, "fake-cargo")
                + "\" \"$@\"\n")
        os.chmod(cargo, 0o755)
        self.install_ok()
        marker = json.loads(open(os.path.join(
            probe_dir, "marker.json")).read())
        self.assertEqual(marker["act"], "engine")
        self.assertEqual(marker["pin"], PIN)
        self.assertIsInstance(marker["pid"], int)
        self.assertTrue(marker["startedAt"])

    def test_install_success_clears_marker_and_failure(self):
        self.install_ok()
        self.assertFalse(os.path.exists(os.path.join(
            self.state_dir, "install-inflight.json")))
        self.assertFalse(os.path.exists(os.path.join(
            self.state_dir, "install-failed.json")))

    def test_install_failed_build_persists_failure_record(self):
        # A cargo that refuses the build: the failure becomes
        # a persisted record with the verb's error line, and
        # the in-flight marker is gone.
        cargo = os.path.join(self.toolbin, "cargo")
        with open(cargo, "w") as fh:
            fh.write("#!/bin/bash\nexit 1\n")
        os.chmod(cargo, 0o755)
        out = self.install()
        self.assertEqual(out.returncode, 1)
        result = json.loads(out.stdout)
        self.assertIn("cargo build failed", result["error"])
        record = json.loads(open(os.path.join(
            self.state_dir, "install-failed.json")).read())
        self.assertEqual(record["pin"], PIN)
        self.assertIn("cargo build failed", record["error"])
        self.assertTrue(record["failedAt"])
        self.assertFalse(os.path.exists(os.path.join(
            self.state_dir, "install-inflight.json")))
        self.assertFalse(os.path.exists(os.path.join(
            self.state_dir, "install.json")))

    def test_install_failure_keeps_prior_receipt(self):
        # A failed REFRESH converts its marker but never
        # touches the standing install it failed to replace.
        self.install_ok()
        env = dict(self.env)
        env["FORMA_REPO_URL"] = "https://example.invalid/other.git"
        out = self.sh(os.path.join(BIN, "forma-install"), env=env)
        self.assertEqual(out.returncode, 1)
        record = json.loads(open(os.path.join(
            self.state_dir, "install-failed.json")).read())
        self.assertIn("points at", record["error"])
        self.assertFalse(os.path.exists(os.path.join(
            self.state_dir, "install-inflight.json")))
        receipt = json.loads(open(os.path.join(
            self.state_dir, "install.json")).read())
        self.assertEqual(receipt["pin"], PIN)


class ProbeTests(EnvCase):
    def probe(self, env=None):
        out = self.sh(os.path.join(BIN, "forma-probe"), env=env)
        self.assertEqual(out.returncode, 0, out.stderr)
        return json.loads(out.stdout)

    def test_probe_fresh_state(self):
        p = self.probe()
        self.assertFalse(p["install"]["installed"])
        self.assertEqual(p["install"]["pinTarget"], PIN)
        self.assertFalse(p["server"]["running"])
        self.assertEqual(p["formaGpuNeed"], "none")
        self.assertEqual(p["settings"]["serverPort"], 8791)
        # This VM has no nvidia-smi and the tessera home is empty.
        self.assertFalse(p["gpu"]["nvidiaSmi"])
        self.assertFalse(p["gpu"]["tesseraLane"]["binary"])

    def test_probe_after_install(self):
        self.install_ok()
        p = self.probe()
        self.assertTrue(p["install"]["installed"])
        self.assertTrue(p["install"]["pinCurrent"])
        self.assertEqual(p["install"]["pin"], PIN)
        self.assertEqual(p["install"]["version"], "forma 0.4.0")
        self.assertIsNotNone(p["install"]["builtAt"])

    def test_probe_tessera_lane_not_standing(self):
        # An empty Tessera state dir: no serve port recorded
        # and nothing answering on the fallback port — the
        # lane block names the state in forma-chat's words.
        with tempfile.TemporaryDirectory() as root:
            env = dict(self.env)
            env["TESSERA_STATE_DIR"] = os.path.join(root, "tess")
            p = self.probe(env=env)
        lane = p["tessera"]
        self.assertEqual(lane["state"], "down")
        self.assertEqual(lane["port"], 8080)
        self.assertIsNone(lane["model"])
        self.assertTrue(lane["reason"].startswith(
            "lane not standing"), lane)
        self.assertIn("Conversation panel", lane["remedy"])

    def test_probe_stale_pin_flagged(self):
        self.install_ok()
        receipt_path = os.path.join(self.state_dir, "install.json")
        receipt = json.loads(open(receipt_path).read())
        receipt["pin"] = "0" * 40
        with open(receipt_path, "w") as fh:
            json.dump(receipt, fh)
        p = self.probe()
        self.assertTrue(p["install"]["installed"])
        self.assertFalse(p["install"]["pinCurrent"])

    # --- the install state as data (marker/failure files) ---

    def _write_state_file(self, name, obj):
        os.makedirs(self.state_dir, exist_ok=True)
        with open(os.path.join(self.state_dir, name), "w") as fh:
            json.dump(obj, fh)

    def test_probe_install_state_absent(self):
        p = self.probe()
        self.assertEqual(p["install"]["state"], "absent")
        self.assertIsNone(p["install"]["since"])
        self.assertIsNone(p["install"]["error"])
        self.assertEqual(p["kernel"]["state"], "absent")
        self.assertIsNone(p["kernel"]["since"])
        self.assertIsNone(p["kernel"]["error"])

    def test_probe_install_state_installed(self):
        self.install_ok()
        p = self.probe()
        self.assertEqual(p["install"]["state"], "installed")
        receipt = json.loads(open(os.path.join(
            self.state_dir, "install.json")).read())
        self.assertEqual(p["install"]["since"], receipt["builtAt"])
        self.assertIsNone(p["install"]["error"])

    def test_probe_install_state_installing(self):
        self._write_state_file("install-inflight.json", {
            "startedAt": "2026-12-03T04:00:00-08:00",
            "pin": PIN, "pid": 4242, "act": "engine"})
        p = self.probe()
        self.assertEqual(p["install"]["state"], "installing")
        self.assertEqual(p["install"]["since"],
                         "2026-12-03T04:00:00-08:00")
        self.assertIsNone(p["install"]["error"])
        self.assertFalse(p["install"]["installed"])

    def test_probe_install_state_stale_marker_still_installing(self):
        # Facts only: a marker from long ago, its pid owned
        # by nothing, still reads "installing" with its
        # startedAt — staleness grading is the consumer's
        # act (Preflight's), never the probe's.
        self._write_state_file("install-inflight.json", {
            "startedAt": "2020-01-01T00:00:00-08:00",
            "pin": PIN, "pid": 999999, "act": "engine"})
        p = self.probe()
        self.assertEqual(p["install"]["state"], "installing")
        self.assertEqual(p["install"]["since"],
                         "2020-01-01T00:00:00-08:00")

    def test_probe_install_state_failed(self):
        self._write_state_file("install-failed.json", {
            "failedAt": "2026-12-03T04:05:00-08:00",
            "pin": PIN, "error": "cargo build failed — see above"})
        p = self.probe()
        self.assertEqual(p["install"]["state"], "failed")
        self.assertEqual(p["install"]["since"],
                         "2026-12-03T04:05:00-08:00")
        self.assertEqual(p["install"]["error"],
                         "cargo build failed — see above")

    def test_probe_install_marker_outranks_receipt(self):
        # A refresh builds over a standing install: the
        # marker wins, the receipt's facts ride along.
        self.install_ok()
        self._write_state_file("install-inflight.json", {
            "startedAt": "2026-12-03T04:10:00-08:00",
            "pin": PIN, "pid": 4242, "act": "engine"})
        p = self.probe()
        self.assertTrue(p["install"]["installed"])
        self.assertEqual(p["install"]["state"], "installing")
        self.assertEqual(p["install"]["since"],
                         "2026-12-03T04:10:00-08:00")


class ServerCtlTests(EnvCase):
    def setUp(self):
        super().setUp()
        self.port = free_port()
        out = self.state("set", "serverPort", str(self.port))
        self.assertEqual(out.returncode, 0, out.stderr)
        self.install_ok()

    def ctl(self, verb):
        return self.sh(os.path.join(BIN, "forma-server-ctl"), verb)

    def test_start_status_stop(self):
        out = self.ctl("start")
        self.assertEqual(out.returncode, 0, out.stdout + out.stderr)
        result = json.loads(out.stdout)
        self.assertTrue(result["ok"])
        self.assertFalse(result["already"])
        self.assertEqual(result["port"], self.port)

        status = json.loads(self.ctl("status").stdout)
        self.assertTrue(status["running"])
        self.assertEqual(status["health"]["status"], "ok")
        self.assertEqual(status["health"]["version"], "0.4.0")
        self.assertEqual(status["health"]["workers"], 4)

        again = json.loads(self.ctl("start").stdout)
        self.assertTrue(again["ok"])
        self.assertTrue(again["already"])

        stopped = self.ctl("stop")
        self.assertEqual(stopped.returncode, 0, stopped.stdout)
        status = json.loads(self.ctl("status").stdout)
        self.assertFalse(status["running"])

    def test_start_without_install(self):
        with tempfile.TemporaryDirectory() as root:
            env = dict(self.env)
            env["FORMA_STATE_DIR"] = os.path.join(root, "empty")
            out = self.sh(os.path.join(BIN, "forma-server-ctl"),
                          "start", env=env)
            self.assertEqual(out.returncode, 1)
            result = json.loads(out.stdout)
            self.assertFalse(result["ok"])
            self.assertIn("not installed", result["error"])

    def test_autostart_respects_setting(self):
        out = self.ctl("autostart")
        result = json.loads(out.stdout)
        self.assertTrue(result["ok"])
        self.assertFalse(result["started"])
        self.state("set", "autoStartServer", "true")
        result = json.loads(self.ctl("autostart").stdout)
        self.assertTrue(result["started"])
        status = json.loads(self.ctl("status").stdout)
        self.assertTrue(status["running"])
        self.ctl("stop")


class RunTests(EnvCase):
    def setUp(self):
        super().setUp()
        self.install_ok()
        # bin/forma-run runs in-process here: it reads
        # FORMA_STATE_DIR from os.environ at call time, and the
        # fake forma binary logs argv to FORMA_FAKE_ARGV_LOG
        # from the same environment.
        self._old_state = os.environ.get("FORMA_STATE_DIR")
        self._old_argv_log = os.environ.get("FORMA_FAKE_ARGV_LOG")
        os.environ["FORMA_STATE_DIR"] = self.state_dir
        os.environ["FORMA_FAKE_ARGV_LOG"] = self.argv_log
        # Runs land in the runs folder (the runsDir setting,
        # ~/Forma/runs by default): point the setting at a
        # fixture folder so no test run writes the real home.
        self.runs_out = os.path.join(
            os.path.dirname(self.state_dir), "runs-out")
        out = self.state("set", "runsDir", self.runs_out)
        self.assertEqual(out.returncode, 0, out.stderr)

    def tearDown(self):
        if self._old_state is None:
            os.environ.pop("FORMA_STATE_DIR", None)
        else:
            os.environ["FORMA_STATE_DIR"] = self._old_state
        if self._old_argv_log is None:
            os.environ.pop("FORMA_FAKE_ARGV_LOG", None)
        else:
            os.environ["FORMA_FAKE_ARGV_LOG"] = self._old_argv_log
        super().tearDown()

    def test_eval_envelope_and_outputs(self):
        env = runmod.run("eval", "box(1, 1, 1)", strict=True)
        self.assertTrue(env["ok"], env)
        self.assertEqual(env["exit"], 0)
        self.assertEqual(len(env["outputs"]), 1)
        out = env["outputs"][0]
        self.assertEqual(out["kind"], "glb")
        self.assertGreater(out["bytes"], 0)
        # The script is kept beside its outputs as the run record.
        self.assertTrue(os.path.isfile(env["script"]))
        self.assertIn("runs", env["script"])

    def test_render_and_draw_kinds(self):
        env = runmod.run("render", "box(1, 1, 1)")
        self.assertTrue(env["ok"], env)
        self.assertEqual(env["outputs"][0]["kind"], "png")
        env = runmod.run("draw", "box(1, 1, 1)")
        self.assertTrue(env["ok"], env)
        self.assertEqual(env["outputs"][0]["kind"], "svg")

    def test_envelope_names_the_image_explicitly(self):
        # v0.4.5 (the SEE block): the run envelope names the
        # image it produced at the top level — "render" for a
        # render's PNG, "draw" for a draw's SVG — so the panel
        # displays the picture from the envelope, never from a
        # path it reconstructs. The persisted receipt is the
        # envelope, so it carries the field too.
        env = runmod.run("render", "box(1, 1, 1)")
        self.assertTrue(env["ok"], env)
        self.assertEqual(env["render"], env["outputs"][0]["path"])
        self.assertTrue(env["render"].endswith(".png"))
        self.assertTrue(os.path.isfile(env["render"]))
        self.assertNotIn("draw", env)
        with open(env["receipt"]) as fh:
            receipt = json.load(fh)
        self.assertEqual(receipt["render"], env["render"])
        env = runmod.run("draw", "box(1, 1, 1)")
        self.assertTrue(env["ok"], env)
        self.assertEqual(env["draw"], env["outputs"][0]["path"])
        self.assertTrue(env["draw"].endswith(".svg"))
        self.assertNotIn("render", env)
        # An eval produces no image and names none.
        env = runmod.run("eval", "box(1, 1, 1)")
        self.assertTrue(env["ok"], env)
        self.assertNotIn("render", env)
        self.assertNotIn("draw", env)

    def test_failed_run_names_no_image(self):
        os.environ["FORMA_FAKE_FAIL"] = "1"
        try:
            env = runmod.run("render", "box(1, 1, 1)")
        finally:
            del os.environ["FORMA_FAKE_FAIL"]
        self.assertFalse(env["ok"])
        self.assertNotIn("render", env)

    def test_strict_setting_flows_to_argv(self):
        self.state("set", "strictDefault", "false")
        env = runmod.run("eval", "box(1, 1, 1)", strict=None)
        self.assertTrue(env["ok"], env)
        with open(self.argv_log) as fh:
            lines = fh.read()
        self.assertIn("--no-strict", lines)

    def test_forma_failure_is_typed_not_silent(self):
        os.environ["FORMA_FAKE_FAIL"] = "1"
        try:
            env = runmod.run("eval", "box(1, 1, 1)")
        finally:
            del os.environ["FORMA_FAKE_FAIL"]
        self.assertFalse(env["ok"])
        self.assertEqual(env["exit"], 3)
        self.assertIn("exited 3", env["error"])
        self.assertIn("fake forma failure", env["stderr"])

    def test_run_not_installed(self):
        with tempfile.TemporaryDirectory() as root:
            os.environ["FORMA_STATE_DIR"] = os.path.join(root, "empty")
            try:
                env = runmod.run("eval", "box(1, 1, 1)")
            finally:
                os.environ["FORMA_STATE_DIR"] = self.state_dir
            self.assertFalse(env["ok"])
            self.assertIn("not installed", env["error"])

    def test_run_bad_subcommand(self):
        env = runmod.run("explode", "box(1, 1, 1)")
        self.assertFalse(env["ok"])
        self.assertIn("unknown subcommand", env["error"])


class ManifestTests(unittest.TestCase):
    def test_manifest_shape(self):
        manifest = json.loads(open(os.path.join(
            PLUGIN, "manifest.json")).read())
        self.assertEqual(manifest["id"], "somacomarchy.forma")
        self.assertEqual(manifest["schemaVersion"], 1)
        self.assertIn("service", manifest["kinds"])
        self.assertIn("panel", manifest["kinds"])
        for entry in manifest["entryPoints"].values():
            self.assertTrue(os.path.isfile(os.path.join(PLUGIN, entry)),
                            entry)

    def test_bin_scripts_executable(self):
        for name in ("forma-state", "forma-install", "forma-probe",
                     "forma-server-ctl", "forma-run"):
            path = os.path.join(BIN, name)
            self.assertTrue(os.access(path, os.X_OK), name)

    def test_panel_carries_ghost_header(self):
        with open(os.path.join(PLUGIN, "Panel.qml")) as fh:
            head = fh.read(200)
        self.assertIn("SOM-DOC-11015", head)

    def test_panel_reads_install_state_from_the_probe(self):
        # The Server tab's install state is the probe's data
        # (the marker/failure/receipt files), so a panel
        # reopened mid-install shows the act, not amnesia:
        # Probe.qml exposes the state views and Panel.qml
        # seats an installing box and a failed box (with the
        # record's error line) beside the not-installed box.
        with open(os.path.join(PLUGIN, "Probe.qml")) as fh:
            probe_qml = fh.read()
        self.assertIn("installState", probe_qml)
        self.assertIn("installInFlight", probe_qml)
        self.assertIn("installFailed", probe_qml)
        self.assertIn("installSince", probe_qml)
        self.assertIn("installError", probe_qml)
        with open(os.path.join(PLUGIN, "Panel.qml")) as fh:
            panel = fh.read()
        self.assertIn("probe.installInFlight", panel)
        self.assertIn("probe.installFailed", panel)
        self.assertIn('"installing since " + probe.installSince', panel)
        self.assertIn('title: "Forma is installing"', panel)
        self.assertIn('title: "Forma install failed"', panel)
        self.assertIn("probe.installError", panel)
        # And the Install button actually starts the verb:
        # root.install() binds installProcess's command (it
        # previously set running on a command-less Process —
        # the banner was the act's only product).
        self.assertIn("installProcess.command = [root.installPath]",
                      panel)


if __name__ == "__main__":
    unittest.main()
