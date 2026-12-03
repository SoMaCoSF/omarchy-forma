#!/usr/bin/env python3
# Tests for the Script tab's SEE block (v0.4.5, founder
# 2026-12-03 ~04:33 PT: "how do i interact — and see").
#
# Upstream's interaction is script → render → LOOK; until
# this build a render landed as a file in runs/ and no Image
# element existed anywhere in Panel.qml, so the operator
# never saw the model in the panel. The block's contract:
#
#   - the image path comes from the run envelope's own
#     render/draw field (forma-run names it), never from a
#     path the panel constructs;
#   - the Image source carries a per-run nonce and cache is
#     off, so a run can never be shown an earlier model's
#     picture (the fleet's stale-build lesson, for pixels);
#   - a finished run with no image shows the honest empty
#     state, "no render for this run — press Render".
#
# Two layers, like the load gate beside this file:
# structural tests pin the source binding (always run), and
# the rig test runs tests/qml_render_check.py under the
# fleet qml-rig's Qt6 — driving the panel's own
# finishRunImage() with a fixture envelope and asserting the
# fixture PNG reaches Image.Ready. The rig test SKIPS with
# the reason stated when no rig is reachable.

import json
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
PLUGIN = os.path.dirname(HERE)
CHECK = os.path.join(HERE, "qml_render_check.py")


def _panel():
    with open(os.path.join(PLUGIN, "Panel.qml")) as fh:
        return fh.read()


class SeeBindingTests(unittest.TestCase):
    """The source binding, pinned structurally: the Image
    consumes the envelope-named path through finishRunImage,
    with the cache-bust in the source expression itself."""

    def test_image_element_bound_to_run_state(self):
        qml = _panel()
        self.assertIn('objectName: "runImage"', qml)
        self.assertIn("Image.PreserveAspectFit", qml)
        self.assertIn("cache: false", qml)
        # The source is built from the run's path + nonce —
        # a changing file URL per run, never a bare path the
        # image cache could answer from an earlier run.
        self.assertIn('"file://" + root.runImagePath', qml)
        self.assertIn('"?run=" + root.runImageNonce', qml)

    def test_finish_run_image_reads_the_envelope(self):
        qml = _panel()
        self.assertIn("function finishRunImage(r)", qml)
        # The envelope's own fields, in order: render (PNG)
        # first, draw (SVG) second — and nothing else is
        # consulted for the picture.
        self.assertIn("r.render", qml)
        self.assertIn("r.draw", qml)
        self.assertLess(qml.index("r.render"), qml.index("r.draw"))
        # The stamp caption is the file's basename.
        self.assertIn('img.split("/").pop()', qml)

    def test_every_run_outcome_feeds_the_see_block(self):
        qml = _panel()
        # runProcess's three terminal branches (unreadable,
        # failed, ok) each call finishRunImage — a run can
        # never finish leaving the previous picture standing.
        self.assertGreaterEqual(qml.count("root.finishRunImage("), 3)
        # Starting a run clears the SEE state.
        self.assertIn("root.runFinished = false", qml)

    def test_empty_state_is_honest_and_named(self):
        qml = _panel()
        self.assertIn("no render for this run — press Render", qml)
        self.assertIn('objectName: "runImageBlock"', qml)
        self.assertIn('objectName: "runImageEmpty"', qml)
        # The block shows only once a run has finished.
        self.assertIn("visible: root.runFinished", qml)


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
    "../qml-rig sibling) — the SEE render check skips; the "
    "binding is still pinned by the structural tests above")


@RIGGED
class TestSeeRenderInRig(unittest.TestCase):

    def test_fixture_png_renders_in_the_panel(self):
        python = os.path.join(RIG, "venv", "bin", "python")
        env = dict(os.environ)
        env["FORMA_QML_RIG"] = RIG
        syslibs = os.path.join(
            RIG, "syslibs", "usr", "lib", "x86_64-linux-gnu")
        if os.path.isdir(syslibs):
            env["LD_LIBRARY_PATH"] = syslibs + os.pathsep + \
                env.get("LD_LIBRARY_PATH", "")
        with tempfile.TemporaryDirectory() as home:
            # The surface's probe/autostart processes run
            # against fixture state, never the operator's.
            env["HOME"] = home
            proc = subprocess.run(
                [python, CHECK], env=env,
                capture_output=True, text=True, timeout=300)
        rows = []
        for line in proc.stdout.splitlines():
            line = line.strip()
            if line.startswith("{"):
                rows.append(json.loads(line))
        self.assertEqual(len(rows), 1,
                         "render check did not report; stdout:\n"
                         + proc.stdout + "\nstderr tail:\n"
                         + proc.stderr[-2000:])
        row = rows[0]
        self.assertTrue(
            row["ok"],
            "SEE render check failed: %s\nstderr tail:\n%s"
            % (json.dumps(row, indent=2), proc.stderr[-2000:]))
        self.assertEqual(proc.returncode, 0)


if __name__ == "__main__":
    unittest.main()
