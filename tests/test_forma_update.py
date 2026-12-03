#!/usr/bin/env python3
# Tests for somacomarchy.forma's conformance wave 3
# (SOM-DOC-11039): the PLUGIN update contract
# (bin/forma-update-check / bin/forma-update, SOM-DOC-11016)
# against a local bare remote, the new forma-state keys
# (activeTab / updateState / updateReason / lastVerdict),
# and the tab-seat statics in Panel.qml.
#
# The plugin's own repo is stood up as a real local git repo
# cloned --bare; the shell verbs the apply step calls
# (omarchy-shell, omarchy) are fakes on PATH logging argv.
# The forma ENGINE is not involved here at all — that is the
# point of the separation this wave labels: these verbs update
# the panel, forma-install updates the engine, and neither
# touches the other's state.
#
# Run: python3 -m unittest discover -s tests -v

import json
import os
import shutil
import subprocess
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
PLUGIN = os.path.dirname(HERE)
BIN = os.path.join(PLUGIN, "bin")
FIXTURES = os.path.join(HERE, "fixtures")
PLUGIN_ID = "somacomarchy.forma"


def git(*argv, cwd=None):
    out = subprocess.run(["git"] + list(argv), cwd=cwd,
                         capture_output=True, text=True, timeout=60)
    assert out.returncode == 0, out.stderr
    return out


class UpdateCase(unittest.TestCase):
    """An installed copy of the plugin in a fake plugins dir,
    plus its own repo as a local bare remote."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = self.tmp.name
        self.state_dir = os.path.join(root, "forma-state")
        self.plugins_dir = os.path.join(root, "plugins")
        self.installed = os.path.join(self.plugins_dir, PLUGIN_ID)
        os.makedirs(os.path.join(self.installed, "bin"))
        for name in os.listdir(BIN):
            if name.endswith((".bk-11018", ".bk-11039")) \
                    or name == "__pycache__":
                continue
            src = os.path.join(BIN, name)
            if os.path.isfile(src):
                shutil.copy(src, os.path.join(self.installed,
                                              "bin", name))
        self.write_installed_manifest("0.2.0")
        self.toolbin = os.path.join(root, "toolbin")
        os.makedirs(self.toolbin)
        for name in ("fake-omarchy-shell", "fake-omarchy"):
            dst = os.path.join(self.toolbin,
                               name.replace("fake-", "", 1))
            shutil.copy(os.path.join(FIXTURES, name), dst)
            os.chmod(dst, 0o755)
        self.argv_log = os.path.join(root, "argv.log")
        self.env = dict(os.environ)
        self.env.update({
            "FORMA_STATE_DIR": self.state_dir,
            "FORMA_FAKE_ARGV_LOG": self.argv_log,
            "PATH": self.toolbin + os.pathsep + os.environ["PATH"],
        })

    def tearDown(self):
        self.tmp.cleanup()

    # -- fixtures ------------------------------------------------

    def write_installed_manifest(self, version):
        with open(os.path.join(self.installed, "manifest.json"),
                  "w") as fh:
            json.dump({"id": PLUGIN_ID, "name": "Forma",
                       "version": version}, fh)

    def make_remote(self, version, plugin_id=PLUGIN_ID):
        """A working repo carrying the plugin at `version`,
        cloned --bare. Returns the bare path (the repo URL)."""
        work = os.path.join(self.tmp.name,
                            "remote-%s" % version.replace(".", "_"))
        os.makedirs(os.path.join(work, "bin"))
        with open(os.path.join(work, "manifest.json"), "w") as fh:
            json.dump({"id": plugin_id, "name": "Forma",
                       "version": version}, fh)
        with open(os.path.join(work, "UPSTREAM-MARKER.txt"),
                  "w") as fh:
            fh.write("upstream %s\n" % version)
        # The real repo ships bin/forma-state; the apply's
        # post-install persist calls it from the NEW tree.
        shutil.copy(os.path.join(BIN, "forma-state"),
                    os.path.join(work, "bin", "forma-state"))
        git("init", "-q", cwd=work)
        git("-C", work, "config", "user.email", "test@example.invalid")
        git("-C", work, "config", "user.name", "forma tests")
        git("-C", work, "add", "-A")
        git("-C", work, "commit", "-qm", "remote %s" % version)
        bare = work + ".git"
        git("clone", "-q", "--bare", work, bare)
        return bare

    def upstream_manifest_file(self, version, plugin_id=PLUGIN_ID):
        path = os.path.join(self.tmp.name,
                            "upstream-manifest-%s.json" % version)
        with open(path, "w") as fh:
            json.dump({"id": plugin_id, "version": version}, fh)
        return "file://" + path

    # -- runners ---------------------------------------------------

    def sh(self, *argv, env=None):
        return subprocess.run(argv, env=env or self.env,
                              capture_output=True, text=True,
                              timeout=120)

    def check(self, env_extra=None):
        env = dict(self.env)
        env.update(env_extra or {})
        out = self.sh(os.path.join(self.installed, "bin",
                                   "forma-update-check"), env=env)
        self.assertEqual(out.returncode, 0, out.stderr)
        return json.loads(out.stdout)

    def apply(self, env_extra=None):
        env = dict(self.env)
        env.update(env_extra or {})
        return self.sh(os.path.join(self.installed, "bin",
                                    "forma-update"), env=env)

    def ui_state(self):
        out = self.sh(os.path.join(self.installed, "bin",
                                   "forma-state"), "get")
        # After a successful apply the tree was replaced by the
        # remote's — which ships forma-state (see make_remote).
        if out.returncode != 0:
            out = self.sh(os.path.join(BIN, "forma-state"), "get")
        self.assertEqual(out.returncode, 0, out.stderr)
        return json.loads(out.stdout)

    def installed_version(self):
        with open(os.path.join(self.installed, "manifest.json")) as fh:
            return json.load(fh)["version"]


class CheckTests(UpdateCase):

    def test_available_from_primary_manifest(self):
        result = self.check({
            "FORMA_PLUGIN_MANIFEST_URL":
                self.upstream_manifest_file("0.3.0"),
            "FORMA_PLUGIN_REPO_URL": "/nonexistent/repo.git"})
        self.assertEqual(result["state"], "available")
        comp = result["components"][0]
        self.assertEqual(comp["upstream"]["source"], "manifest")
        self.assertEqual(comp["upstream"]["graded"], "primary")
        self.assertEqual(comp["upstream"]["version"], "0.3.0")
        self.assertEqual(comp["current"]["version"], "0.2.0")
        # The typed result is persisted for the State tab (ST1).
        self.assertEqual(self.ui_state()["updateState"], "available")

    def test_current(self):
        result = self.check({
            "FORMA_PLUGIN_MANIFEST_URL":
                self.upstream_manifest_file("0.2.0")})
        self.assertEqual(result["state"], "current")

    def test_ahead_is_a_fact_not_an_offer(self):
        self.write_installed_manifest("0.4.0")
        result = self.check({
            "FORMA_PLUGIN_MANIFEST_URL":
                self.upstream_manifest_file("0.3.0")})
        self.assertEqual(result["state"], "ahead")

    def test_unknown_when_no_source_answers(self):
        result = self.check({
            "FORMA_PLUGIN_MANIFEST_URL":
                "file:///nonexistent/manifest.json",
            "FORMA_PLUGIN_REPO_URL": "/nonexistent/repo.git"})
        self.assertEqual(result["state"], "unknown")
        self.assertIn("manifest fetch failed",
                      result["components"][0]["reason"])

    def test_fallback_clone_when_primary_fails(self):
        bare = self.make_remote("0.3.0")
        result = self.check({
            "FORMA_PLUGIN_MANIFEST_URL":
                "file:///nonexistent/manifest.json",
            "FORMA_PLUGIN_REPO_URL": bare})
        self.assertEqual(result["state"], "available")
        comp = result["components"][0]
        self.assertEqual(comp["upstream"]["source"], "clone")
        self.assertEqual(comp["upstream"]["graded"], "fallback")

    def test_upstream_id_mismatch_is_unknown(self):
        result = self.check({
            "FORMA_PLUGIN_MANIFEST_URL":
                self.upstream_manifest_file(
                    "0.3.0", plugin_id="somacomarchy.other")})
        self.assertEqual(result["state"], "unknown")
        self.assertIn("somacomarchy.other",
                      result["components"][0]["reason"])


class ApplyTests(UpdateCase):

    def test_apply_updates_and_verdicts(self):
        bare = self.make_remote("0.3.0")
        out = self.apply({"FORMA_PLUGIN_REPO_URL": bare})
        self.assertEqual(out.returncode, 0, out.stderr)
        last = out.stdout.strip().splitlines()[-1]
        self.assertEqual(
            last,
            "verdict: updated plugin 0.2.0 -> 0.3.0 — restart "
            "the shell to load it")
        self.assertEqual(self.installed_version(), "0.3.0")
        self.assertTrue(os.path.isfile(
            os.path.join(self.installed, "UPSTREAM-MARKER.txt")))
        # Snapshot: in the state dir's backups/, holding the
        # pre-update manifest — and NOT inside the plugins dir.
        backups = os.path.join(self.state_dir, "backups", PLUGIN_ID)
        stamps = os.listdir(backups)
        self.assertEqual(len(stamps), 1)
        with open(os.path.join(backups, stamps[0],
                               "manifest.json")) as fh:
            self.assertEqual(json.load(fh)["version"], "0.2.0")
        self.assertFalse(os.path.exists(
            os.path.join(self.plugins_dir, "backups")))
        # Restart step ran the shell's own sequence.
        with open(self.argv_log) as fh:
            argv = fh.read()
        self.assertIn("omarchy-shell shell rescanPlugins", argv)
        self.assertIn("omarchy plugin enable somacomarchy.forma",
                      argv)
        # The verdict is persisted for ST5.
        state = self.ui_state()
        self.assertTrue(state["lastVerdict"].startswith(
            "verdict: updated plugin 0.2.0 -> 0.3.0"))
        self.assertEqual(state["updateState"], "current")

    def test_apply_refuses_ahead(self):
        self.write_installed_manifest("0.4.0")
        marker = os.path.join(self.installed, "LOCAL-MARKER.txt")
        with open(marker, "w") as fh:
            fh.write("local build\n")
        bare = self.make_remote("0.3.0")
        out = self.apply({"FORMA_PLUGIN_REPO_URL": bare})
        last = out.stdout.strip().splitlines()[-1]
        self.assertTrue(last.startswith(
            "verdict: failed at step check"), last)
        self.assertIn("ahead", last)
        self.assertEqual(self.installed_version(), "0.4.0")
        self.assertTrue(os.path.isfile(marker))
        self.assertFalse(os.path.exists(
            os.path.join(self.state_dir, "backups")))

    def test_apply_already_current(self):
        self.write_installed_manifest("0.3.0")
        bare = self.make_remote("0.3.0")
        out = self.apply({"FORMA_PLUGIN_REPO_URL": bare})
        last = out.stdout.strip().splitlines()[-1]
        self.assertEqual(last, "verdict: already current (0.3.0)")
        self.assertFalse(os.path.exists(
            os.path.join(self.state_dir, "backups")))

    def test_apply_refuses_id_mismatch(self):
        bare = self.make_remote("0.3.0",
                                plugin_id="somacomarchy.other")
        out = self.apply({"FORMA_PLUGIN_REPO_URL": bare})
        last = out.stdout.strip().splitlines()[-1]
        self.assertTrue(last.startswith(
            "verdict: failed at step check"), last)
        self.assertIn("somacomarchy.other", last)
        self.assertEqual(self.installed_version(), "0.2.0")


class StateKeyTests(UpdateCase):

    def state(self, *args):
        return self.sh(os.path.join(BIN, "forma-state"), *args)

    def test_defaults_carry_the_new_keys(self):
        out = self.state("get")
        self.assertEqual(out.returncode, 0, out.stderr)
        settings = json.loads(out.stdout)
        self.assertEqual(settings["activeTab"], "server")
        self.assertEqual(settings["updateState"], "unchecked")
        self.assertEqual(settings["updateReason"], "")
        self.assertEqual(settings["lastVerdict"], "")

    def test_active_tab_round_trip_and_validation(self):
        out = self.state("set", "activeTab", "chat")
        self.assertEqual(out.returncode, 0, out.stderr)
        out = self.state("get")
        self.assertEqual(json.loads(out.stdout)["activeTab"],
                         "chat")
        out = self.state("set", "activeTab", "bogus")
        self.assertEqual(out.returncode, 2)

    def test_update_keys_round_trip(self):
        self.assertEqual(
            self.state("set", "updateState", "available").returncode, 0)
        self.assertEqual(
            self.state("set", "updateReason", "some reason").returncode, 0)
        self.assertEqual(
            self.state("set", "lastVerdict",
                       "verdict: updated plugin 0.2.0 -> 0.3.0").returncode, 0)
        out = self.state("get")
        settings = json.loads(out.stdout)
        self.assertEqual(settings["updateState"], "available")
        self.assertEqual(settings["updateReason"], "some reason")
        self.assertTrue(settings["lastVerdict"].startswith("verdict:"))
        self.assertEqual(
            self.state("set", "updateState", "sideways").returncode, 2)


class StaticTests(unittest.TestCase):

    def test_manifest_is_050(self):
        with open(os.path.join(PLUGIN, "manifest.json")) as fh:
            self.assertEqual(json.load(fh)["version"], "0.5.0")

    def test_panel_carries_the_tab_seats(self):
        with open(os.path.join(PLUGIN, "Panel.qml")) as fh:
            qml = fh.read()
        for tab in ("server", "script", "chat", "state", "docs"):
            self.assertIn('tabId: "%s"' % tab, qml)
        self.assertIn("Plugin update — this panel, not the engine",
                      qml)
        self.assertIn("docs/HARVEST-VERDICT.md", qml)
        self.assertIn("Identity — this panel", qml)
        self.assertIn("State footprint", qml)
        self.assertIn("Last verdicts", qml)

    def test_docs_seat_files_ship(self):
        for rel in ("README.md", "BUILD.md",
                    os.path.join("docs", "HARVEST-VERDICT.md")):
            self.assertTrue(os.path.isfile(os.path.join(PLUGIN, rel)),
                            rel)


if __name__ == "__main__":
    unittest.main()
