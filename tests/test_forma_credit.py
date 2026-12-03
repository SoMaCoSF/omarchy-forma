#!/usr/bin/env python3
# The WrongNebula credit tests (founder order, 2026-12-03
# ~05:43 PT: "update the pages with big credit to
# @WrongNebula for forma" — the standing harvest law:
# harvested engines loudly credit the parent repo).
#
# The credit is one string, carried byte-for-byte on three
# surfaces:
#
#   (a) the Server tab's Status section, beside the Engine
#       line, as a bold body-size block — not a footnote;
#   (b) the Docs tab, at the head of the shipped README it
#       renders — the credit must be IN the bytes
#       bin/forma-doc streams, never appended at render;
#   (c) the repo README.md's top — the same file, so (b)
#       and (c) are one edit proven two ways.
#
# The rig leg (tests/qml_credit_check.py) loads the real
# Panel.qml and reads the credit element's text back from
# the created tree; it skips, stated, when no rig is
# reachable (the discipline of test_forma_state_docs.py).

import json
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
PLUGIN = os.path.dirname(HERE)
README = os.path.join(PLUGIN, "README.md")
PANEL = os.path.join(PLUGIN, "Panel.qml")
DOC_VERB = os.path.join(PLUGIN, "bin", "forma-doc")
DRIVER = os.path.join(HERE, "qml_credit_check.py")

CREDIT = ("The Forma geometry engine is by WrongNebula "
          "(@WrongNebula), github.com/wrong-nebula/forma, MIT. "
          "This panel is a Somacomarchy wrap around his engine: "
          "install, receipts, chat, and lanes are the wrap; "
          "the geometry is his.")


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
    "../qml-rig sibling) — the Server-tab render proof "
    "skips; QML device rendering stays the box's grade")


def _read(path):
    with open(path, encoding="utf-8") as fh:
        return fh.read()


class TestCreditReadme(unittest.TestCase):

    def test_credit_at_the_readme_top(self):
        body = _read(README)
        self.assertIn(CREDIT, body)
        # The head, not a footnote: the credit lands before
        # the Install section and inside the first screenful.
        self.assertLess(body.index(CREDIT), body.index("## Install"))
        self.assertLess(body.index(CREDIT), 1200)

    def test_credit_streams_byte_for_byte(self):
        # The Docs tab renders what bin/forma-doc streams;
        # reassemble the chunks and find the credit in the
        # streamed bytes themselves, at the head.
        proc = subprocess.run(
            [sys.executable, DOC_VERB, "README.md", "3"],
            capture_output=True, text=True, timeout=30)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        records = [json.loads(line)
                   for line in proc.stdout.splitlines() if line.strip()]
        self.assertEqual(records[0]["event"], "begin")
        self.assertEqual(records[-1]["event"], "done")
        text = "".join(r["text"] for r in records
                       if r["event"] == "chunk")
        self.assertEqual(text, _read(README))
        self.assertIn(CREDIT, text)
        self.assertLess(text.index(CREDIT), 1200)


class TestCreditPanel(unittest.TestCase):

    def test_credit_in_the_status_section_beside_the_engine_line(self):
        qml = _read(PANEL)
        self.assertIn(CREDIT, qml)
        status = qml.index('title: "Status"')
        engine = qml.index('"Engine: "')
        gpu = qml.index('title: "GPU / CUDA')
        credit = qml.index(CREDIT)
        # Inside the Status GroupBox, after the Engine line,
        # before the next section: beside the engine, not
        # buried at the panel's foot.
        self.assertLess(status, engine)
        self.assertLess(engine, credit)
        self.assertLess(credit, gpu)
        # Prominent, not a footnote: the block is named for
        # the rig proof and set bold at body size.
        self.assertLess(qml.index('objectName: "engineCredit"'),
                        credit)
        self.assertIn("font.bold: true", qml[credit:credit + 400])


@RIGGED
class TestCreditRig(unittest.TestCase):

    def test_server_tab_credit_renders_with_the_shipped_text(self):
        python = os.path.join(RIG, "venv", "bin", "python")
        with tempfile.TemporaryDirectory() as tmp:
            env = dict(os.environ)
            env["HOME"] = tmp
            syslibs = os.path.join(
                RIG, "syslibs", "usr", "lib", "x86_64-linux-gnu")
            if os.path.isdir(syslibs):
                env["LD_LIBRARY_PATH"] = syslibs + os.pathsep + \
                    env.get("LD_LIBRARY_PATH", "")
            proc = subprocess.run(
                [python, DRIVER], capture_output=True, text=True,
                timeout=120, env=env, cwd=PLUGIN)
        lines = [ln for ln in proc.stdout.splitlines()
                 if ln.strip().startswith("{")]
        self.assertTrue(lines, proc.stdout + proc.stderr)
        result = json.loads(lines[-1])
        self.assertTrue(result.get("created"), result)
        self.assertTrue(result.get("ok"), result)
        self.assertEqual(result.get("text"), CREDIT)


if __name__ == "__main__":
    unittest.main()
