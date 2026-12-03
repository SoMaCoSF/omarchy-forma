#!/usr/bin/env python3
# Tests for the v0.4.8 State/Docs fixes (founder's box,
# 2026-12-03 ~04:40 PT):
#
#   Docs tab blank — the README (9,121 chars) was read
#   through one `cat` into a wait-for-end collector and
#   rendered blank on the real shell, while the fleet
#   Docs audit proved the same chain fills under the
#   qml-rig (whose collector is a reimplementation).
#   The read now streams through bin/forma-doc as
#   bounded line records; a missing or empty doc shows
#   its named state, never a silent blank.
#
#   State tab self-contradiction — a failed update
#   check ("Could not check — the check verb returned
#   no readable result") stood over a persisted
#   "verdict: already current (0.4.4)" from an earlier
#   apply. Two roots: (a) the check verb could DIE
#   without printing its JSON (an unhandled raise in
#   the clone fallback left stdout empty — proven
#   fail-then-pass in this file), so the panel had
#   nothing readable to show; (b) the verdict line
#   fell back to the persisted apply verdict with no
#   precedence, so a failed check never displaced a
#   stale currency claim. verdictLine() is now the one
#   channel: a session check outranks the persisted
#   verdict, and a could-not-run check says exactly
#   that, with the verb's stderr tail as evidence.
#
# The QML scenarios run under the fleet qml-rig via
# tests/qml_state_docs_check.py (skip discipline as in
# test_forma_qml_gate.py: stated skip when no rig is
# reachable). The verb tests are plain subprocess and
# always run.

import importlib.util
import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
PLUGIN = os.path.dirname(HERE)
DOC_VERB = os.path.join(PLUGIN, "bin", "forma-doc")
CHECK_VERB = os.path.join(PLUGIN, "bin", "forma-update-check")
CHECK_DRIVER = os.path.join(HERE, "qml_state_docs_check.py")
PANEL = os.path.join(PLUGIN, "Panel.qml")

SCENARIOS = ("docs", "docs-missing", "docs-empty", "docs-reselect",
             "state-current", "state-garbage", "state-stderr")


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
    "../qml-rig sibling) — the State/Docs behavioral "
    "check skips; QML device rendering stays the box's grade")


def _run_doc_verb(tree_bin, *args):
    proc = subprocess.run(
        [sys.executable, os.path.join(tree_bin, "forma-doc"),
         *args], capture_output=True, text=True, timeout=30)
    records = [json.loads(line)
               for line in proc.stdout.splitlines() if line.strip()]
    return proc, records


def _mini_tree(tmp, docs):
    """A minimal plugin tree: bin/forma-doc + the given
    {relpath: body} docs (a doc absent from the dict is
    absent from the tree)."""
    tree = os.path.join(tmp, "tree")
    os.makedirs(os.path.join(tree, "bin"))
    shutil.copy(DOC_VERB, os.path.join(tree, "bin", "forma-doc"))
    for rel, body in docs.items():
        path = os.path.join(tree, *rel.split("/"))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as fh:
            fh.write(body)
    return tree


class TestFormaDocVerb(unittest.TestCase):

    def test_readme_streams_bounded_and_reassembles_exactly(self):
        proc, records = _run_doc_verb(os.path.join(PLUGIN, "bin"),
                                      "README.md", "7")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        kinds = [r["event"] for r in records]
        self.assertEqual(kinds[0], "begin")
        self.assertEqual(kinds[-1], "done")
        self.assertTrue(all(k == "chunk" for k in kinds[1:-1]))
        self.assertTrue(all(r["seq"] == 7 for r in records))
        text = "".join(r["text"] for r in records
                       if r["event"] == "chunk")
        with open(os.path.join(PLUGIN, "README.md"),
                  encoding="utf-8") as fh:
            self.assertEqual(text, fh.read())
        for r in records:
            if r["event"] == "chunk":
                self.assertLessEqual(len(r["text"]), 1024)
        done = records[-1]
        self.assertEqual(done["bytes"],
                         os.path.getsize(os.path.join(
                             PLUGIN, "README.md")))
        self.assertEqual(done["chunks"], len(kinds) - 2)

    def test_unknown_name_is_one_named_error_record(self):
        _proc, records = _run_doc_verb(os.path.join(PLUGIN, "bin"),
                                       "../etc/passwd")
        self.assertEqual(len(records), 1)
        self.assertEqual(records[0]["event"], "error")
        self.assertIn("not one of this panel's shipped docs",
                      records[0]["reason"])

    def test_missing_doc_is_one_named_error_record(self):
        with tempfile.TemporaryDirectory() as tmp:
            tree = _mini_tree(tmp, {"README.md": "x\n"})
            _proc, records = _run_doc_verb(
                os.path.join(tree, "bin"), "BUILD.md")
        self.assertEqual(len(records), 1)
        self.assertEqual(records[0]["event"], "error")
        self.assertIn("BUILD.md could not be read",
                      records[0]["reason"])
        self.assertIn("No such file or directory",
                      records[0]["reason"])

    def test_empty_doc_begins_and_does_with_zero_chunks(self):
        with tempfile.TemporaryDirectory() as tmp:
            tree = _mini_tree(tmp, {"README.md": ""})
            _proc, records = _run_doc_verb(
                os.path.join(tree, "bin"), "README.md")
        self.assertEqual([r["event"] for r in records],
                         ["begin", "done"])
        self.assertEqual(records[-1]["bytes"], 0)
        self.assertEqual(records[-1]["chunks"], 0)


def _load_check_verb():
    spec = importlib.util.spec_from_loader(
        "forma_update_check",
        loader=None)
    module = importlib.util.module_from_spec(spec)
    with open(CHECK_VERB, encoding="utf-8") as fh:
        code = fh.read()
    exec(compile(code, CHECK_VERB, "exec"), module.__dict__)
    return module


class TestUpdateCheckHardening(unittest.TestCase):

    def test_clone_or_pull_degrades_instead_of_raising(self):
        # dest under a regular file: the parent makedirs
        # must degrade into the (False, action, error)
        # result, never raise out of the check.
        module = _load_check_verb()
        with tempfile.TemporaryDirectory() as tmp:
            blocker = os.path.join(tmp, "blocker")
            with open(blocker, "w") as fh:
                fh.write("not a dir")
            dest = os.path.join(blocker, "state", "clones", "x")
            ok, _action, err = module.clone_or_pull(
                "https://example.invalid/repo.git", dest)
        self.assertFalse(ok)
        self.assertIn("could not be created", err)

    def test_check_always_prints_one_json_object(self):
        # The founder's-box branch, reproduced: the
        # primary fetch fails AND the clone fallback's
        # parent cannot be created (state dir under a
        # regular file). The pre-fix verb exited 1 with
        # ZERO stdout bytes (proven against the .bk
        # bytes during the build); the panel could only
        # answer with its bare generic line.
        with tempfile.TemporaryDirectory() as tmp:
            tree = os.path.join(tmp, "tree")
            os.makedirs(os.path.join(tree, "bin"))
            shutil.copy(CHECK_VERB,
                        os.path.join(tree, "bin",
                                     "forma-update-check"))
            stub = os.path.join(tree, "bin", "forma-state")
            with open(stub, "w") as fh:
                fh.write("#!/bin/sh\nexit 0\n")
            os.chmod(stub, os.stat(stub).st_mode | stat.S_IEXEC)
            with open(os.path.join(tree, "manifest.json"),
                      "w") as fh:
                json.dump({"id": "somacomarchy.forma",
                           "version": "0.4.6"}, fh)
            blocker = os.path.join(tmp, "blocker")
            with open(blocker, "w") as fh:
                fh.write("not a dir")
            env = dict(os.environ)
            env["FORMA_STATE_DIR"] = os.path.join(
                blocker, "state")
            env["FORMA_PLUGIN_MANIFEST_URL"] = \
                "file:///nonexistent/manifest.json"
            env["FORMA_PLUGIN_REPO_URL"] = \
                "https://example.invalid/repo.git"
            proc = subprocess.run(
                [sys.executable,
                 os.path.join(tree, "bin", "forma-update-check")],
                capture_output=True, text=True, timeout=60,
                env=env)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        lines = [l for l in proc.stdout.splitlines() if l.strip()]
        self.assertEqual(len(lines), 1)
        result = json.loads(lines[0])
        self.assertEqual(result["state"], "unknown")
        self.assertIn("could not be created",
                      result["components"][0]["reason"])


class TestPanelStateDocsStructure(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        with open(PANEL, encoding="utf-8") as fh:
            cls.qml = fh.read()

    def test_verdict_line_is_the_one_channel(self):
        self.assertIn("function verdictLine()", self.qml)
        self.assertIn("text: root.verdictLine()", self.qml)
        self.assertIn("visible: root.verdictLine() !== \"\"",
                      self.qml)
        # The old unprecedenced fallback is gone from the
        # surface (verdictLine's own final return is the
        # only cfgLastVerdict read left in the tab).
        self.assertNotIn("? root.updateVerdict : probe.cfgLastVerdict",
                         self.qml)

    def test_docs_read_streams_through_forma_doc(self):
        self.assertIn('pluginDir + "bin/forma-doc"', self.qml)
        self.assertIn("function onDocEvent(line)", self.qml)
        self.assertNotIn('["cat", path]', self.qml)
        self.assertNotIn('"cat"', self.qml)


@RIGGED
class TestQmlStateDocsScenarios(unittest.TestCase):

    def _run_scenario(self, scenario):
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
                [python, CHECK_DRIVER, scenario], env=env,
                capture_output=True, text=True, timeout=300)
        lines = [l.strip() for l in proc.stdout.splitlines()
                 if l.strip().startswith("{")]
        self.assertTrue(lines,
                        "scenario %s printed no verdict; stdout:\n"
                        "%s\nstderr tail:\n%s"
                        % (scenario, proc.stdout, proc.stderr[-2000:]))
        verdict = json.loads(lines[-1])
        self.assertTrue(
            verdict["ok"],
            "scenario %s failed: %s" % (scenario, verdict))
        self.assertEqual(proc.returncode, 0)


def _scenario_test(scenario):
    def test(self):
        self._run_scenario(scenario)
    return test


for _name in SCENARIOS:
    setattr(TestQmlStateDocsScenarios,
            "test_scenario_" + _name.replace("-", "_"),
            _scenario_test(_name))


if __name__ == "__main__":
    unittest.main()
