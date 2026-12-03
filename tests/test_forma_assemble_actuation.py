#!/usr/bin/env python3
# Actuation proof for the Assemble press (v0.5.0), on the
# fleet harness kit (SOM-DOC-11070, H2): the geometry
# card's press must provably reach its verb.
#   FLOOR — the assemble binding exists in Panel.qml:
#     assembleProposal binds chatActionProcess.command to
#     [chatPath, "assemble", recordId, index] before setting
#     it running.
#   PROOF — kit.drive: the real Panel.qml, loaded under
#     the qml-rig from a fixture copy of this tree whose
#     bin/forma-chat is a stub, has assembleProposal()
#     invoked on its root — and the stub's argv record is
#     asserted on disk: the verb received
#     `assemble <record> 0`, or the test fails.
#   NEGATIVE CONTROL — the same drive against a fixture
#     copy with the assemble binding stripped must produce
#     NO side effect: a press that only sets a command-less
#     Process running actuates nothing (the convicted
#     pre-v0.4.7 shape).
#
# What this proves is the press-to-verb leg under the rig.
# The verb's own two-lane behavior is proven at the verb
# level in test_forma_chat.py's AssembleTests (stub lane +
# stub gateway); the card's rendering on the real shell
# stays the box's grade.
#
# Rig discipline as the fleet's: located via
# FORMA_QML_RIG, else the ../qml-rig sibling; no rig
# reachable = stated skip, never a silent pass.
#
# Run: python3 -m unittest discover -s tests -v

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
    candidates.append(os.path.join(os.path.dirname(PLUGIN),
                                   "qml-rig"))
    for path in candidates:
        if os.path.isfile(os.path.join(path, "harness_kit.py")):
            if path not in sys.path:
                sys.path.insert(0, path)
            import harness_kit
            return harness_kit, path
    return None, None


kit, RIG = _kit()

BINDING = 'chatActionProcess.command = [chatPath, "assemble",'

STUB = ("#!/bin/sh\n"
        "printf '%s\\n' \"$*\" >> \"$ACT_MARKER\"\n"
        "if [ \"$1\" = \"thread\" ]; then\n"
        "  printf '{\"records\": []}\\n'\n"
        "else\n"
        "  printf '{\"ok\": true, \"action\": \"assemble\", "
        "\"png\": \"\"}\\n'\n"
        "fi\n")


class TestAssembleActuationFloor(unittest.TestCase):
    """The floor: the binding exists in the shipped QML."""

    def test_assemble_binding_is_present(self):
        self.assertIsNotNone(kit, "harness_kit not importable")
        with open(os.path.join(PLUGIN, "Panel.qml"),
                  encoding="utf-8") as fh:
            panel = fh.read()
        kit.assert_command_bound(self, panel, "chatActionProcess")
        self.assertIn(BINDING, panel)
        self.assertIn("function assembleProposal(", panel)


@unittest.skipIf(kit is None, "harness_kit not importable")
class TestAssembleActuationProof(unittest.TestCase):
    """The proof: the press reaches the verb."""

    def setUp(self):
        rig = kit.find_rig(PLUGIN, "FORMA_QML_RIG")
        if rig is None:
            self.skipTest("no qml-rig reachable (FORMA_QML_RIG "
                          "unset and no ../qml-rig sibling)")
        self.rig = rig
        self.tmp = tempfile.mkdtemp(prefix="forma-asm-")
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.home = os.path.join(self.tmp, "home")
        os.makedirs(self.home)
        self.marker = os.path.join(self.tmp, "marker.txt")

    def _fixture_tree(self, strip_binding=False):
        tree = os.path.join(self.tmp,
                            "tree-strip" if strip_binding
                            else "tree")
        os.makedirs(os.path.join(tree, "bin"))
        for name in os.listdir(PLUGIN):
            if name.endswith(".qml"):
                src = os.path.join(PLUGIN, name)
                dst = os.path.join(tree, name)
                with open(src, encoding="utf-8") as fh:
                    text = fh.read()
                if strip_binding and name == "Panel.qml":
                    self.assertIn(BINDING, text)
                    lines = text.split("\n")
                    out = []
                    skip_next = False
                    for line in lines:
                        if skip_next:
                            skip_next = False
                            continue
                        if BINDING in line:
                            skip_next = True
                            continue
                        out.append(line)
                    text = "\n".join(out)
                with open(dst, "w", encoding="utf-8") as fh:
                    fh.write(text)
        stub = os.path.join(tree, "bin", "forma-chat")
        with open(stub, "w", encoding="utf-8") as fh:
            fh.write(STUB)
        os.chmod(stub, 0o755)
        return tree

    def _drive_assemble(self, tree):
        return kit.drive(self.rig, {
            "qml": os.path.join(tree, "Panel.qml"),
            "home": self.home,
            "env": {"ACT_MARKER": self.marker},
            "calls": ["assembleProposal('rec-fixture', "
                      "{index: 0})"],
            "pump_ms": 4000,
        })

    def test_press_reaches_the_verb(self):
        tree = self._fixture_tree()
        result = self._drive_assemble(tree)
        self.assertTrue(result["created"])
        self.assertEqual(result["calls"],
                         [{"expr": "assembleProposal('rec-fixture', "
                                   "{index: 0})", "ok": True}])
        kit.assert_side_effect(self, self.marker,
                               "assemble rec-fixture 0")

    def test_binding_stripped_actuates_nothing(self):
        tree = self._fixture_tree(strip_binding=True)
        result = self._drive_assemble(tree)
        self.assertTrue(result["created"])
        self.assertFalse(os.path.exists(self.marker),
                         "H2: a command-less process produced "
                         "a side effect — the control is not "
                         "measuring actuation")


if __name__ == "__main__":
    unittest.main()
