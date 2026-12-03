#!/usr/bin/env python3
# Tests for the QML load gate (tests/qml_load_gate.py): the
# three loadable QML surfaces (Panel.qml, Service.qml,
# Content.qml) are LOADED under a real Qt6 runtime — the
# fleet qml-rig's venv, stubs and registered types — and
# the suite FAILS on any warning of the invalid-assignment
# class or any surface that errors or fails to create.
#
# Why (founder's box, 2026-12-03 04:08 PT): the shell
# journal carried "Panel.qml[75:34]: Invalid property
# assignment: string expected" for
# `property string noticeIsError: false`, and the panel
# never instantiated. Structural QML grading cannot see a
# type-mismatched initializer; only a load can. The gate's
# own fail-then-pass on that defect is recorded in
# BUILD.md (v0.4.3).
#
# The gate needs the qml-rig (PySide6 lives in its venv).
# Located the fleet way: FORMA_QML_RIG, else the dev
# sibling ../qml-rig. When no rig is reachable the test
# SKIPS with the reason stated — the fleet's stated-skip
# discipline; on any box with the rig beside the tree the
# gate runs and binds.

import json
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
PLUGIN = os.path.dirname(HERE)
GATE = os.path.join(HERE, "qml_load_gate.py")
SURFACES = ("Panel.qml", "Service.qml", "Content.qml")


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
    "../qml-rig sibling) — the QML load gate skips; QML "
    "device rendering stays the box's grade")


@RIGGED
class TestQmlLoadGate(unittest.TestCase):

    def test_surfaces_load_without_invalid_assignments(self):
        python = os.path.join(RIG, "venv", "bin", "python")
        env = dict(os.environ)
        env["FORMA_QML_RIG"] = RIG
        syslibs = os.path.join(
            RIG, "syslibs", "usr", "lib", "x86_64-linux-gnu")
        if os.path.isdir(syslibs):
            env["LD_LIBRARY_PATH"] = syslibs + os.pathsep + \
                env.get("LD_LIBRARY_PATH", "")
        with tempfile.TemporaryDirectory() as home:
            # The surfaces' probe/autostart processes run
            # against fixture state, never the operator's.
            env["HOME"] = home
            proc = subprocess.run(
                [python, GATE], env=env,
                capture_output=True, text=True, timeout=300)
        verdicts = {}
        for line in proc.stdout.splitlines():
            line = line.strip()
            if line.startswith("{"):
                row = json.loads(line)
                if "file" in row:
                    verdicts[row["file"]] = row
        self.assertEqual(
            sorted(verdicts), sorted(SURFACES),
            "gate did not report every surface; stdout:\n"
            + proc.stdout + "\nstderr tail:\n"
            + proc.stderr[-2000:])
        for name in SURFACES:
            row = verdicts[name]
            self.assertTrue(
                row["created"],
                "%s failed to create: %s" % (name, row["errors"]))
            self.assertEqual(
                row["errors"], [],
                "%s carried component errors: %s"
                % (name, row["errors"]))
            self.assertEqual(
                row["invalidAssignments"], [],
                "%s carried an invalid-assignment warning: %s"
                % (name, row["invalidAssignments"]))
        self.assertEqual(proc.returncode, 0)


if __name__ == "__main__":
    unittest.main()
