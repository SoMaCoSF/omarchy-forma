#!/usr/bin/env python3
# Tests for the run preview window (panel-details item 1,
# founder 2026-12-03 ~05:25 PT: "we need to update the
# panel for a lot of details — auto open in preview
# window — etc.").
#
# The contract:
#   - when a run the operator triggered from this panel
#     finishes, the run's render opens in a preview window
#     owned by the panel (its own FloatingWindow, not a tab
#     swap): the render large, the verdict line, the script
#     that made it, the artifact names, Open runs folder +
#     Close;
#   - the image is the run envelope's named render file
#     ONLY (render, else draw, else an assembly's png), the
#     verdict is composed from the envelope's own measures
#     (bin/forma-run now names them at the top level), and
#     a run with no image shows the named empty state —
#     never a blank frame;
#   - auto-open fires once per operator-triggered run
#     (finishRunPreview is called ONLY from runProcess's
#     terminal branches), never for probe/check refreshes;
#   - the setting is forma-state's previewAutoOpen
#     (default ON), seated as a Server-tab checkbox beside
#     the other settings; off leaves the render in the
#     Script tab (0.4.5 behavior), and the Preview press
#     beside the SEE block opens the window on demand.
#
# Layers, as beside this file: structural pins on the
# source (always run), verb tests for forma-state and
# forma-run's measures field (always run), and the rig
# scenarios in tests/qml_preview_check.py (skip with the
# reason stated when no rig is reachable).

import json
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
PLUGIN = os.path.dirname(HERE)
BIN = os.path.join(PLUGIN, "bin")
CHECK = os.path.join(HERE, "qml_preview_check.py")

sys.path.insert(0, HERE)
from test_forma import EnvCase, runmod  # noqa: E402


def _read(name):
    with open(os.path.join(PLUGIN, name)) as fh:
        return fh.read()


class PreviewSettingTests(EnvCase):
    """The setting is data: forma-state carries it with
    default ON, and set/get round-trips it."""

    def test_default_is_on(self):
        s = self.get_settings()
        self.assertIs(s["previewAutoOpen"], True)

    def test_set_round_trip(self):
        out = self.state("set", "previewAutoOpen", "false")
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertIs(self.get_settings()["previewAutoOpen"], False)
        out = self.state("set", "previewAutoOpen", "true")
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertIs(self.get_settings()["previewAutoOpen"], True)

    def test_set_rejects_non_bool(self):
        out = self.state("set", "previewAutoOpen", "yes")
        self.assertEqual(out.returncode, 2)
        self.assertIn("must be true or false", out.stderr)


class RunMeasuresTests(EnvCase):
    """bin/forma-run names the run's measures at the top
    level of its envelope (and therefore of the persisted
    receipt) when forma's stdout carried them — the
    preview's verdict line reads this field, never the raw
    stdout tail."""

    def setUp(self):
        super().setUp()
        self.install_ok()
        self._old_state = os.environ.get("FORMA_STATE_DIR")
        self._old_argv_log = os.environ.get("FORMA_FAKE_ARGV_LOG")
        self._old_obs = os.environ.get("FORMA_FAKE_OBSERVATION")
        self._old_home = os.environ.get("HOME")
        os.environ["FORMA_STATE_DIR"] = self.state_dir
        os.environ["FORMA_FAKE_ARGV_LOG"] = self.argv_log
        # v0.5.7: runs land in the runs folder (~/Forma/runs
        # by default), so a run driven under the real HOME
        # writes the operator's real folder — isolate HOME
        # into the fixture root like the state dir.
        os.environ["HOME"] = self.tmp.name

    def tearDown(self):
        for key, old in (("FORMA_STATE_DIR", self._old_state),
                         ("FORMA_FAKE_ARGV_LOG", self._old_argv_log),
                         ("FORMA_FAKE_OBSERVATION", self._old_obs),
                         ("HOME", self._old_home)):
            if old is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = old
        super().tearDown()

    def test_eval_envelope_carries_measures(self):
        os.environ["FORMA_FAKE_OBSERVATION"] = "1"
        env = runmod.run("eval", "flange = box(4, 2, 0.4)")
        self.assertTrue(env["ok"], env)
        self.assertIn("measures", env)
        m = env["measures"]
        self.assertEqual(m["volume"], 2.88786)
        self.assertIs(m["watertight"], True)
        self.assertEqual(m["verts"], 72)
        self.assertEqual(m["faces"], 144)
        # The persisted receipt is the envelope: it carries
        # the measures too.
        with open(env["receipt"]) as fh:
            receipt = json.load(fh)
        self.assertEqual(receipt["measures"]["volume"], 2.88786)

    def test_no_measures_when_stdout_carries_none(self):
        # The fake's plain eval stdout has no parts block:
        # the field stays absent rather than invented.
        env = runmod.run("eval", "box(1, 1, 1)")
        self.assertTrue(env["ok"], env)
        self.assertNotIn("measures", env)

    def test_render_without_observation_has_no_measures(self):
        env = runmod.run("render", "box(1, 1, 1)")
        self.assertTrue(env["ok"], env)
        self.assertNotIn("measures", env)
        self.assertIn("render", env)


class PreviewBindingTests(unittest.TestCase):
    """The panel wiring, pinned structurally."""

    def test_preview_window_is_the_panels_own(self):
        qml = _read("Panel.qml")
        self.assertIn('objectName: "previewWindow"', qml)
        self.assertIn('objectName: "previewImage"', qml)
        self.assertIn('objectName: "previewVerdict"', qml)
        self.assertIn('objectName: "previewScript"', qml)
        self.assertIn('objectName: "previewArtifacts"', qml)
        self.assertIn('objectName: "previewEmpty"', qml)
        self.assertIn('"Open runs folder"', qml)
        # The folder act runs the OS browser on the run's
        # own directory, from the envelope's paths.
        self.assertIn('"xdg-open", root.previewRunsDir', qml)

    def test_image_reads_the_envelopes_named_file_only(self):
        qml = _read("Panel.qml")
        self.assertIn("function finishRunPreview(r)", qml)
        # render first, draw second, an assembly's png third
        # — and nothing else is consulted for the picture.
        # (Scoped to the function body: other seats read
        # envelope fields for their own purposes.)
        body = qml[qml.index("function finishRunPreview(r)"):]
        body = body[:body.index("\n  }\n")]
        self.assertLess(body.index("r.render"),
                        body.index("r.draw"))
        self.assertLess(body.index("r.draw"),
                        body.index("r.png"))
        # Cache discipline identical to the SEE block's.
        self.assertIn('"file://" + root.previewImagePath', qml)
        self.assertIn('"?run=" + root.previewNonce', qml)

    def test_auto_open_only_from_the_run_process(self):
        qml = _read("Panel.qml")
        # finishRunPreview is called from runProcess's three
        # terminal branches and nowhere else — probe/check
        # refreshes can never pop the window.
        self.assertEqual(qml.count("root.finishRunPreview("), 3)
        self.assertIn("if (root.previewAutoOpen)", qml)
        self.assertIn("function openPreviewWindow()", qml)
        self.assertIn("root.previewOpen = true", qml)
        self.assertIn("previewWindow.visible = true", qml)

    def test_verdict_reads_the_envelopes_measures(self):
        qml = _read("Panel.qml")
        self.assertIn("function previewVerdictFor(r)", qml)
        self.assertIn("r.measures", qml)
        self.assertIn("r.kernel.forma", qml)
        # A Blender assembly's counts ride when present.
        self.assertIn("Blender assembly: ", qml)

    def test_no_image_state_is_named(self):
        qml = _read("Panel.qml")
        self.assertIn("this run produced no image", qml)

    def test_setting_seated_beside_the_others(self):
        qml = _read("Panel.qml")
        self.assertIn('id: previewBox', qml)
        self.assertIn('root.saveSetting("previewAutoOpen", checked)',
                      qml)
        self.assertIn("Preview: auto-open on run", qml)
        probe = _read("Probe.qml")
        self.assertIn("cfgPreviewAutoOpen", probe)
        self.assertIn("settings.previewAutoOpen !== false", probe)

    def test_demand_press_beside_the_see_block(self):
        qml = _read("Panel.qml")
        self.assertIn('objectName: "previewOpenButton"', qml)
        self.assertIn("onClicked: root.openPreview()", qml)
        self.assertIn("function openPreview()", qml)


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
    "../qml-rig sibling) — the preview scenarios skip; the "
    "wiring is still pinned by the structural tests above")


@RIGGED
class TestPreviewInRig(unittest.TestCase):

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
                         "preview check did not report; stdout:\n"
                         + proc.stdout + "\nstderr tail:\n"
                         + proc.stderr[-2000:])
        row = rows[0]
        self.assertTrue(
            row["ok"],
            "preview scenario %s failed: %s\nstderr tail:\n%s"
            % (name, json.dumps(row, indent=2),
               proc.stderr[-2000:]))
        self.assertEqual(proc.returncode, 0)

    def test_image_scenario(self):
        self._scenario("image")

    def test_noimage_scenario(self):
        self._scenario("noimage")

    def test_off_scenario(self):
        self._scenario("off")

    def test_reopen_scenario(self):
        self._scenario("reopen")


if __name__ == "__main__":
    unittest.main()
