#!/usr/bin/env python3
# Widgetized facts (vNext, 2026-12-03): forma's widget
# declarations and the data behind them.
#
#   - the probe's runs blocks (latestRun / recentRuns /
#     runsBound): newest-first across every runs root,
#     the verdict section's own sentences, the script's
#     first line as the summary, the stated bound.
#   - the declarations in chat-surface.json's
#     container.widgets, read through the CONTAINER's own
#     machinery (containerlib's widget_report /
#     widget_source_check / widget_file_check — imported
#     from the sibling tree, never re-derived here).
#   - resolution against a fixture probe state, through
#     containerlib's resolve_widgets with a fixture
#     plugins dir: lane serving/down in the lane's words,
#     install failed named as failed, the latest run's
#     verdict on the widget's face.
#   - the two file widgets under the qml-rig (the harness
#     kit's drive, SOM-DOC-11070): the render module's
#     Image reaches Ready on a fixture PNG and names the
#     file when the image cannot load; the runs list
#     renders its rows newest-first. No rig reachable =
#     stated skip, never a silent pass.
#
# Run: python3 -m unittest discover -s tests -v

import base64
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HERE = os.path.dirname(os.path.abspath(__file__))
PLUGIN = os.path.dirname(HERE)
BIN = os.path.join(PLUGIN, "bin")

PNG_1PX = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlE"
    "QVR42mNkYPhfDwAChwGA60e6kgAAAABJRU5ErkJggg==")


def _containerlib():
    """containerlib from the sibling container tree — the
    fleet's machinery, imported not copied."""
    path = os.path.join(os.path.dirname(PLUGIN),
                        "container-panel", "bin",
                        "containerlib.py")
    if not os.path.isfile(path):
        return None
    spec = importlib.util.spec_from_file_location(
        "containerlib", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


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


lib = _containerlib()
kit, RIG = _kit()


def write_receipt(runs_dir, stamp, obj, script=None):
    if script is not None:
        sp = os.path.join(
            runs_dir, "%s-%s.forma" % (stamp, obj["subcommand"]))
        with open(sp, "w", encoding="utf-8") as fh:
            fh.write(script)
        obj["script"] = sp
    path = os.path.join(runs_dir, "%s.receipt.json" % stamp)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(obj, fh)
    return path


class ProbeRunsCase(unittest.TestCase):
    """A fixture box for the probe: isolated state dir,
    HOME and Tessera state dir."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = self.tmp.name
        self.state_dir = os.path.join(root, "forma-state")
        self.runs = os.path.join(self.state_dir, "runs")
        os.makedirs(self.runs)
        self.home = os.path.join(root, "home")
        os.makedirs(self.home)
        self.env = dict(os.environ)
        self.env.update({
            "FORMA_STATE_DIR": self.state_dir,
            "HOME": self.home,
            "TESSERA_STATE_DIR": os.path.join(root, "tess"),
        })

    def tearDown(self):
        self.tmp.cleanup()

    def probe(self):
        out = subprocess.run(
            [os.path.join(BIN, "forma-probe")],
            capture_output=True, text=True, env=self.env)
        self.assertEqual(out.returncode, 0, out.stderr)
        return json.loads(out.stdout)


class TestProbeRunsBlocks(ProbeRunsCase):

    def test_no_runs_latest_is_null(self):
        p = self.probe()
        self.assertIsNone(p["latestRun"])
        self.assertEqual(p["recentRuns"], [])
        self.assertEqual(p["runsBound"], 8)

    def test_latest_and_recent_newest_first(self):
        write_receipt(self.runs, "20261203-040000-111",
                      {"ok": True, "subcommand": "eval", "ms": 12},
                      "box(1, 1, 1)\n")
        png = os.path.join(self.runs, "20261203-050000-222.png")
        with open(png, "wb") as fh:
            fh.write(PNG_1PX)
        write_receipt(self.runs, "20261203-050000-222",
                      {"ok": True, "subcommand": "render",
                       "ms": 340, "render": png},
                      "box(4, 2, 0.4) | cut(cyl(0.5, 1))\nmore\n")
        p = self.probe()
        latest = p["latestRun"]
        self.assertEqual(latest["stamp"], "20261203-050000-222")
        self.assertEqual(latest["verdict"], "run render: ok (340 ms)")
        self.assertEqual(latest["render"], png)
        self.assertIsNone(latest["draw"])
        self.assertEqual(latest["script"],
                         "box(4, 2, 0.4) | cut(cyl(0.5, 1))")
        self.assertEqual(latest["at"], "2026-12-03 05:00")
        self.assertEqual(
            [r["stamp"] for r in p["recentRuns"]],
            ["20261203-050000-222", "20261203-040000-111"])

    def test_failed_run_verdict_and_output_root_merge(self):
        # A newer receipt in the output root (~/Forma/runs)
        # outranks the state dir's — the merge across roots.
        out_runs = os.path.join(self.home, "Forma", "runs")
        os.makedirs(out_runs)
        write_receipt(self.runs, "20261203-040000-111",
                      {"ok": True, "subcommand": "eval", "ms": 12},
                      "box(1, 1, 1)\n")
        write_receipt(out_runs, "20261203-060000-333",
                      {"ok": False, "subcommand": "eval", "ms": 3,
                       "error": "parse error at line 1"},
                      "bogus(\n")
        p = self.probe()
        self.assertEqual(p["latestRun"]["stamp"],
                         "20261203-060000-333")
        self.assertEqual(p["latestRun"]["verdict"],
                         "run eval: FAILED — parse error at line 1")
        self.assertIsNone(p["latestRun"]["render"])
        self.assertEqual(len(p["recentRuns"]), 2)

    def test_recent_runs_bounded(self):
        for i in range(10):
            write_receipt(
                self.runs, "20261203-04%02d00-%03d" % (i, 100 + i),
                {"ok": True, "subcommand": "eval", "ms": i},
                "box(1, 1, 1)\n")
        p = self.probe()
        self.assertEqual(len(p["recentRuns"]), p["runsBound"])
        self.assertEqual(p["recentRuns"][0]["stamp"],
                         "20261203-040900-109")


class _WindowHandler(BaseHTTPRequestHandler):
    """The estimate's light lane read, fixture-sized:
    health + a model card stating max_model_len 4096.
    GETs only — the estimate never POSTs."""

    def log_message(self, *args):
        pass

    def do_GET(self):
        if self.path == "/health":
            payload = {"status": "ok"}
        elif self.path == "/v1/models":
            payload = {"data": [{"id": "fake-model-1",
                                 "max_model_len": 4096}]}
        else:
            self.send_response(404)
            self.end_headers()
            return
        data = json.dumps(payload).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


class TestProbeTokenPressure(ProbeRunsCase):
    """The probe's tokenPressure block (v0.5.6): the
    standing price from bin/forma-chat estimate, reduced
    to {promptEstimate, capacity, headroom}. No lane
    leaves capacity/headroom null — the block invents no
    number; a stated window prices the headroom by the
    same arithmetic the ask uses."""

    def write_port(self, port):
        tess = self.env["TESSERA_STATE_DIR"]
        os.makedirs(tess, exist_ok=True)
        with open(os.path.join(tess, "port"), "w") as fh:
            fh.write(str(port))

    def test_no_lane_null_capacity(self):
        dead = ThreadingHTTPServer(("127.0.0.1", 0),
                                   _WindowHandler)
        port = dead.server_address[1]
        dead.server_close()
        self.write_port(port)
        block = self.probe()["tokenPressure"]
        self.assertGreater(block["promptEstimate"], 0)
        self.assertIsNone(block["capacity"])
        self.assertIsNone(block["headroom"])

    def test_lane_window_headroom_arithmetic(self):
        server = ThreadingHTTPServer(("127.0.0.1", 0),
                                     _WindowHandler)
        threading.Thread(target=server.serve_forever,
                         daemon=True).start()
        self.addCleanup(server.shutdown)
        self.write_port(server.server_address[1])
        block = self.probe()["tokenPressure"]
        self.assertEqual(block["capacity"], 4096)
        self.assertGreater(block["promptEstimate"], 0)
        self.assertEqual(block["headroom"],
                         4096 - block["promptEstimate"])


@unittest.skipIf(lib is None, "containerlib not reachable")
class TestDeclarations(unittest.TestCase):

    def declarations(self):
        with open(os.path.join(PLUGIN, "chat-surface.json"),
                  encoding="utf-8") as fh:
            reg = json.load(fh)
        return reg["container"]["widgets"]

    def test_declaration_shape_clean(self):
        decls, problems = lib.widget_report(self.declarations())
        self.assertEqual(problems, [])
        self.assertEqual(
            [d["id"] for d in decls],
            ["lane", "install", "latest-run",
             "token-pressure",
             "latest-render", "recent-runs"])

    def test_sources_check_against_this_tree(self):
        roots = {"somacomarchy.forma": PLUGIN}
        for entry in self.declarations():
            if "source" not in entry:
                continue
            ok, reason = lib.widget_source_check(
                entry["source"], verb_roots=roots)
            self.assertTrue(ok, "%s: %s" % (entry["id"], reason))

    def test_file_entries_exist_in_tree(self):
        for entry in self.declarations():
            if lib.widget_form(entry) != "file":
                continue
            ok, reason = lib.widget_file_check(entry, PLUGIN)
            self.assertTrue(ok, "%s: %s" % (entry["id"], reason))

    def test_widget_files_carry_the_contract_face(self):
        for name in ("latest-render.qml", "recent-runs.qml"):
            with open(os.path.join(PLUGIN, "widgets", name),
                      encoding="utf-8") as fh:
                text = fh.read()
            self.assertIn("SOM-DOC-11018", text[:200], name)
            self.assertIn("property string title", text, name)
            self.assertIn("property string detail", text, name)


@unittest.skipIf(lib is None, "containerlib not reachable")
class TestResolution(ProbeRunsCase):
    """Forma's declarations resolved through the container's
    machinery against a fixture probe state: the board's
    (and the strip's) exact path — verb sources run the
    real probe from a fixture plugins dir."""

    def setUp(self):
        super().setUp()
        root = self.tmp.name
        self.plugins_dir = os.path.join(root, "plugins")
        os.makedirs(self.plugins_dir)
        os.symlink(PLUGIN, os.path.join(
            self.plugins_dir, "somacomarchy.forma"))
        self._saved = {}
        for key, value in (
                ("CONTAINER_PLUGINS_DIR", self.plugins_dir),
                ("FORMA_STATE_DIR", self.state_dir),
                ("HOME", self.home),
                ("TESSERA_STATE_DIR",
                 self.env["TESSERA_STATE_DIR"])):
            self._saved[key] = os.environ.get(key)
            os.environ[key] = value

    def tearDown(self):
        for key, value in self._saved.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value
        super().tearDown()

    def resolve(self):
        with open(os.path.join(PLUGIN, "chat-surface.json"),
                  encoding="utf-8") as fh:
            entries = json.load(fh)["container"]["widgets"]
        ctx = {"fleetRows": [], "fleetIndexOk": False,
               "instancesData": {}, "records": [],
               "recordsOk": False}
        readings, problems = lib.resolve_widgets(entries, ctx)
        self.assertEqual(problems, [])
        return {r["id"]: r for r in readings}

    def test_lane_down_and_install_absent_and_no_run(self):
        by_id = self.resolve()
        self.assertEqual(by_id["lane"]["text"], "down")
        self.assertEqual(by_id["lane"]["grade"], "ok")
        self.assertEqual(by_id["install"]["text"], "absent")
        self.assertEqual(by_id["latest-run"]["grade"], "absent")
        self.assertEqual(by_id["latest-run"]["text"],
                         "none recorded")
        # The token-pressure widget with no lane to read:
        # the headroom is null in the probe block, so the
        # count reading is the named unknown — never an
        # invented number.
        self.assertEqual(by_id["token-pressure"]["grade"],
                         "unknown")
        self.assertEqual(by_id["token-pressure"]["text"],
                         "unknown")

    def test_install_failed_named_and_latest_run_verdict(self):
        os.makedirs(self.state_dir, exist_ok=True)
        with open(os.path.join(self.state_dir,
                               "install-failed.json"),
                  "w", encoding="utf-8") as fh:
            json.dump({"failedAt": "2026-12-03T04:05:00-08:00",
                       "pin": "ead121e",
                       "error": "cargo build failed"}, fh)
        png = os.path.join(self.runs, "20261203-050000-222.png")
        with open(png, "wb") as fh:
            fh.write(PNG_1PX)
        write_receipt(self.runs, "20261203-050000-222",
                      {"ok": True, "subcommand": "render",
                       "ms": 340, "render": png},
                      "box(4, 2, 0.4)\n")
        by_id = self.resolve()
        self.assertEqual(by_id["install"]["text"], "failed")
        self.assertEqual(by_id["install"]["grade"], "ok")
        self.assertEqual(by_id["latest-run"]["text"],
                         "run render: ok (340 ms)")
        self.assertEqual(by_id["latest-run"]["grade"], "ok")

    def test_file_rows_resolve(self):
        with open(os.path.join(PLUGIN, "chat-surface.json"),
                  encoding="utf-8") as fh:
            entries = json.load(fh)["container"]["widgets"]
        decls, problems = lib.widget_report(entries)
        self.assertEqual(problems, [])
        rows, file_problems = lib.file_widget_rows(
            decls, PLUGIN, "somacomarchy.forma")
        self.assertEqual(file_problems, [])
        self.assertEqual([r["id"] for r in rows],
                         ["latest-render", "recent-runs"])
        for row in rows:
            self.assertFalse(row["missing"], row)
            self.assertTrue(
                row["path"].startswith(PLUGIN + os.sep), row)


DRIVER_QML = """
import QtQuick

Item {
  id: root
  width: 320
  height: 280

  property var center: ({opened: true,
                         foreground: "#d8d5cc"})
  property string widgetSource: ""
  property var widget: loader.item

  readonly property string wDetail: widget
    && widget.detail !== undefined
    ? String(widget.detail) : "<none>"
  readonly property string wTitle: widget
    && widget.title !== undefined
    ? String(widget.title) : "<none>"
  readonly property int wImageStatus: widget
    && widget.imageStatus !== undefined
    ? widget.imageStatus : -99
  readonly property bool wImageFailed: !!(widget
    && widget.imageFailed)
  readonly property string wImageName: widget
    && widget.imageName !== undefined
    ? String(widget.imageName) : "<none>"
  readonly property int wRowCount: widget
    && widget.rowCount !== undefined
    ? widget.rowCount : -99
  readonly property string wFirstRow: widget
    && widget.firstRowText !== undefined
    ? String(widget.firstRowText) : "<none>"

  Loader {
    id: loader
    source: root.widgetSource
    width: 300
    height: 260
  }
}
"""


@unittest.skipIf(kit is None, "harness_kit not importable")
class TestWidgetRig(unittest.TestCase):
    """The file widgets under the rig, from a fixture copy
    of the tree whose bin/forma-probe is a stub printing
    fixture JSON — the kit's fixture-tree discipline."""

    def setUp(self):
        rig = kit.find_rig(PLUGIN, "FORMA_QML_RIG")
        if rig is None:
            self.skipTest("no qml-rig reachable (FORMA_QML_RIG "
                          "unset and no ../qml-rig sibling)")
        self.rig = rig
        self.tmp = tempfile.mkdtemp(prefix="forma-widgets-")
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.tree = os.path.join(self.tmp, "tree")
        os.makedirs(os.path.join(self.tree, "widgets"))
        os.makedirs(os.path.join(self.tree, "bin"))
        for name in ("latest-render.qml", "recent-runs.qml"):
            shutil.copy(os.path.join(PLUGIN, "widgets", name),
                        os.path.join(self.tree, "widgets", name))
        self.home = os.path.join(self.tmp, "home")
        os.makedirs(self.home)
        self.driver = os.path.join(self.tree, "driver.qml")
        with open(self.driver, "w", encoding="utf-8") as fh:
            fh.write(DRIVER_QML)

    def stub_probe(self, doc):
        with open(os.path.join(self.tree, "probe.json"),
                  "w", encoding="utf-8") as fh:
            json.dump(doc, fh)
        stub = os.path.join(self.tree, "bin", "forma-probe")
        with open(stub, "w", encoding="utf-8") as fh:
            fh.write("#!/bin/sh\n"
                     "cat \"$(dirname \"$0\")/../probe.json\"\n")
        os.chmod(stub, 0o755)

    def drive(self, widget_file, wait_expr):
        return kit.drive(self.rig, {
            "qml": self.driver,
            "home": self.home,
            "calls": ["widgetSource = %s"
                      % json.dumps("widgets/" + widget_file)],
            "wait_expr": wait_expr,
            "wait_ms": 20000,
            "pump_ms": 500,
            "reads": ["wTitle", "wDetail", "wImageStatus",
                      "wImageFailed", "wImageName", "wRowCount",
                      "wFirstRow"],
        })

    def test_render_module_shows_the_picture(self):
        png = os.path.join(self.tmp, "run-render.png")
        with open(png, "wb") as fh:
            fh.write(PNG_1PX)
        self.stub_probe({
            "latestRun": {
                "stamp": "20261203-050000-222",
                "at": "2026-12-03 05:00",
                "subcommand": "render", "ok": True, "ms": 340,
                "verdict": "run render: ok (340 ms)",
                "render": png, "draw": None,
                "script": "box(4, 2, 0.4)", "receipt": png},
            "recentRuns": [], "runsBound": 8})
        result = self.drive("latest-render.qml",
                            "wImageStatus === 1")
        reads = result["reads"]
        self.assertEqual(reads["wTitle"], "latest render")
        self.assertEqual(reads["wDetail"],
                         "run render: ok (340 ms)")
        self.assertEqual(reads["wImageName"], "run-render.png")
        self.assertFalse(reads["wImageFailed"])

    def test_render_module_names_an_unloadable_file(self):
        self.stub_probe({
            "latestRun": {
                "stamp": "20261203-050000-222",
                "at": "2026-12-03 05:00",
                "subcommand": "render", "ok": True, "ms": 340,
                "verdict": "run render: ok (340 ms)",
                "render": os.path.join(self.tmp, "gone.png"),
                "draw": None, "script": None, "receipt": None},
            "recentRuns": [], "runsBound": 8})
        result = self.drive("latest-render.qml",
                            "wImageFailed === true")
        reads = result["reads"]
        self.assertEqual(reads["wImageName"], "gone.png")
        self.assertEqual(reads["wDetail"],
                         "run render: ok (340 ms)")

    def test_runs_list_rows_newest_first(self):
        self.stub_probe({
            "latestRun": None,
            "recentRuns": [
                {"stamp": "20261203-060000-333",
                 "at": "2026-12-03 06:00", "subcommand": "eval",
                 "ok": False, "ms": 3,
                 "verdict": "run eval: FAILED — parse error",
                 "render": None, "draw": None,
                 "script": "bogus(", "receipt": None},
                {"stamp": "20261203-050000-222",
                 "at": "2026-12-03 05:00",
                 "subcommand": "render", "ok": True, "ms": 340,
                 "verdict": "run render: ok (340 ms)",
                 "render": None, "draw": None,
                 "script": "box(4, 2, 0.4)", "receipt": None},
                {"stamp": "20261203-040000-111",
                 "at": "2026-12-03 04:00", "subcommand": "eval",
                 "ok": True, "ms": 12,
                 "verdict": "run eval: ok (12 ms)",
                 "render": None, "draw": None,
                 "script": "box(1, 1, 1)", "receipt": None}],
            "runsBound": 8})
        result = self.drive("recent-runs.qml",
                            "wRowCount === 3")
        reads = result["reads"]
        self.assertEqual(reads["wTitle"], "recent runs")
        self.assertIn("run eval: FAILED — parse error",
                      reads["wFirstRow"])
        self.assertIn("bogus(", reads["wFirstRow"])
        self.assertIn("2026-12-03 06:00", reads["wFirstRow"])


if __name__ == "__main__":
    unittest.main()
