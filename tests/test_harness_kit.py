#!/usr/bin/env python3
# Harness-kit adoption (SOM-DOC-11070): the Install
# actuation test, generalized off its structural assertion
# onto the shared kit.
#
# H2 has two halves and this file carries both:
#   FLOOR — kit.assert_command_bound: installProcess has
#     its command bound in the QML (the assertion that
#     used to stand alone at the end of test_forma.py's
#     install-state test, now the kit's shared shape).
#   PROOF — kit.drive: the real Panel.qml, loaded under
#     the qml-rig from a fixture copy of this tree whose
#     bin/forma-install is a stub, has install() invoked
#     on its root — and the stub's side-effect file is
#     asserted on disk. The verb executed, or the test
#     fails. A press that produces only a banner produces
#     no file.
#
# The negative control is H6's pair carried inside the
# test: the same drive against a fixture copy with the
# command binding stripped (the pre-v0.4.7 shape — a
# command-less Process set running) must produce NO side
# effect. The absence is the convicted defect's shape;
# the presence is the fix.
#
# Rig discipline as the fleet's: located via
# FORMA_QML_RIG, else the ../qml-rig sibling; no rig
# reachable = stated skip, never a silent pass.

import os
import shutil
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
PLUGIN = os.path.dirname(HERE)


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

BINDING = "installProcess.command = [root.installPath]"

STUB = ("#!/bin/sh\n"
        "printf 'install ran\\n' >> \"$ACT_MARKER\"\n"
        "printf '{\"ok\": true, \"version\": \"fixture\"}\\n'\n")


class TestInstallActuationFloor(unittest.TestCase):
    """The floor, through the kit: the binding exists."""

    def test_install_process_command_is_bound(self):
        self.assertIsNotNone(kit, "harness_kit not importable")
        with open(os.path.join(PLUGIN, "Panel.qml"),
                  encoding="utf-8") as fh:
            panel = fh.read()
        kit.assert_command_bound(self, panel, "installProcess")
        self.assertIn(BINDING, panel)


@unittest.skipIf(kit is None, "harness_kit not importable")
class TestInstallActuationProof(unittest.TestCase):
    """The proof, through the kit: the press runs the verb."""

    def setUp(self):
        rig = kit.find_rig(PLUGIN, "FORMA_QML_RIG")
        if rig is None:
            self.skipTest("no qml-rig reachable (FORMA_QML_RIG "
                          "unset and no ../qml-rig sibling)")
        self.rig = rig
        self.tmp = tempfile.mkdtemp(prefix="forma-h2-")
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.home = os.path.join(self.tmp, "home")
        os.makedirs(self.home)
        self.marker = os.path.join(self.tmp, "marker.txt")

    def _fixture_tree(self, strip_binding=False):
        tree = os.path.join(self.tmp,
                            "tree-strip" if strip_binding else "tree")
        os.makedirs(os.path.join(tree, "bin"))
        for name in os.listdir(PLUGIN):
            if name.endswith(".qml"):
                src = os.path.join(PLUGIN, name)
                dst = os.path.join(tree, name)
                with open(src, encoding="utf-8") as fh:
                    text = fh.read()
                if strip_binding and name == "Panel.qml":
                    self.assertIn(BINDING, text)
                    text = text.replace(BINDING + "\n", "", 1)
                with open(dst, "w", encoding="utf-8") as fh:
                    fh.write(text)
        stub = os.path.join(tree, "bin", "forma-install")
        with open(stub, "w", encoding="utf-8") as fh:
            fh.write(STUB)
        os.chmod(stub, 0o755)
        return tree

    def _drive_install(self, tree):
        return kit.drive(self.rig, {
            "qml": os.path.join(tree, "Panel.qml"),
            "home": self.home,
            "env": {"ACT_MARKER": self.marker},
            "calls": ["install()"],
            "pump_ms": 4000,
        })

    def test_press_reaches_the_verb(self):
        tree = self._fixture_tree()
        result = self._drive_install(tree)
        self.assertTrue(result["created"])
        self.assertEqual(result["calls"],
                         [{"expr": "install()", "ok": True}])
        kit.assert_side_effect(self, self.marker, "install ran")

    def test_command_less_process_actuates_nothing(self):
        # The convicted shape (pre-v0.4.7): the binding
        # stripped, install() sets a command-less Process
        # running. The banner would print; the verb cannot
        # run; no side effect may appear.
        tree = self._fixture_tree(strip_binding=True)
        result = self._drive_install(tree)
        self.assertTrue(result["created"])
        self.assertFalse(os.path.exists(self.marker),
                         "H2: a command-less process produced "
                         "a side effect — the control is not "
                         "measuring actuation")


if __name__ == "__main__":
    unittest.main()
