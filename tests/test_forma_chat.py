#!/usr/bin/env python3
# Tests for somacomarchy.forma's native chat call
# (SOM-DOC-11018): the context adapter (emissions are a closed
# list — the panel's script + latest run receipts + the pin,
# and nothing else the state dir holds), the ask path against
# a fake tesserax (stdlib http.server), proposal extraction
# per kind, and the tap discipline: applying a script never
# runs it, a run executes only through the tap verb, and a
# geometry proposal never executes from a reply — its one
# execution path is the person's Assemble tap (v0.5.0),
# covered by the AssembleTests below against the stub lane
# and the stub gateway. The lane fixtures
# cover the connection check in its three states (down /
# unreachable-model / serving) with the talk check and the
# serve-log check, probe and chat held to full-block
# parity. The budget fixtures cover the ask's generation
# budget against the lane's reported capacity: a lane
# whose model card states a cap (and 400s above it with a
# JSON error body) is clamped BEFORE the send; a lane
# reporting no capacity keeps the setting whole; and a
# refusing lane's own error words ride the refusal line.
# The window fixtures (v0.4.10) cover the capacity read
# as what it is — the model's whole context window,
# validated prompt + completion (the founder's box:
# window 4096, prompt 761, completion 4096, refused):
# the completion budget is what the prompt leaves, a
# prompt that leaves less than the floor refuses with
# ZERO ask POSTs, and a grown re-sent thread is named
# as the overflow's cause with its share in tokens.
# QML device rendering is UNVERIFIED (no QML
# runtime here), as with the rest of this plugin.
#
# Run: python3 -m unittest discover -s tests -v

import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HERE = os.path.dirname(os.path.abspath(__file__))
PLUGIN = os.path.dirname(HERE)
BIN = os.path.join(PLUGIN, "bin")
FIXTURES = os.path.join(HERE, "fixtures")
PIN = "ead121e73d28bb0b7fd02a2b6e63fa5e7c076fb8"
REPO = "https://example.invalid/forma.git"

REPLY_WITH_PROPOSALS = """Here is a flange variant and the next steps.

```forma-proposal
{"kind": "pipe-script", "script": "flange = box(4, 2, 0.4)", "mode": "replace"}
```

```forma-proposal
{"kind": "run", "subcommand": "eval"}
```

```forma-proposal
{"kind": "geometry", "label": "flange in the hall rack row", "detail": "Assemble the derived flange GLB into the rack-row scene at the recorded placement."}
```

```forma-proposal
{"kind": "teleport", "where": "mars"}
```
"""

REPLY_WITH_ASSEMBLY = """Two designs for the rack row.

```forma-proposal
{"kind": "geometry", "label": "flange plate, derived", "detail": "Assemble the derived flange plate into the rack-row scene.", "script": "part = box(2, 1, 0.5)"}
```

```forma-proposal
{"kind": "geometry", "label": "hall rack row, whole", "detail": "Assemble the whole rack row at its recorded placement."}
```
"""


class FakeTessera(BaseHTTPRequestHandler):
    bodies = []
    gets = []
    reply_text = "plain answer"
    health_status = 200

    def log_message(self, *args):
        pass

    def do_GET(self):
        FakeTessera.gets.append(self.path)
        if self.path == "/health":
            if FakeTessera.health_status == 200:
                self._send_json({"status": "ok"})
            else:
                self.send_response(FakeTessera.health_status)
                self.end_headers()
        elif self.path == "/v1/models":
            self._send_json({"data": [{"id": "fake-model-1"}]})
        else:
            self.send_response(404)
            self.end_headers()

    def do_POST(self):
        length = int(self.headers.get("Content-Length") or 0)
        body = json.loads(self.rfile.read(length) or b"{}")
        FakeTessera.bodies.append(body)
        text = FakeTessera.reply_text
        if body.get("stream"):
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.end_headers()
            mid = max(1, len(text) // 2)
            for piece in (text[:mid], text[mid:]):
                chunk = {"choices": [{"delta": {"content": piece},
                                      "finish_reason": None}]}
                self.wfile.write(("data: " + json.dumps(chunk)
                                  + "\n\n").encode("utf-8"))
                self.wfile.flush()
            done = {"choices": [{"delta": {},
                                 "finish_reason": "stop"}]}
            self.wfile.write(("data: " + json.dumps(done)
                              + "\n\n").encode("utf-8"))
            self.wfile.write(b"data: [DONE]\n\n")
            self.wfile.flush()
        else:
            self._send_json({
                "choices": [{"message": {"content": text},
                             "finish_reason": "stop"}],
                "usage": {"total_tokens": 5}})

    def _send_json(self, payload):
        data = json.dumps(payload).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


class ChatEnvCase(unittest.TestCase):
    """Isolated forma state + fake toolchain + fake tessera
    state dir (the chat's serving contract reads its port)."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = self.tmp.name
        self.state_dir = os.path.join(root, "forma-state")
        self.tess_dir = os.path.join(root, "tessera-state")
        os.makedirs(self.tess_dir)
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
            "TESSERA_STATE_DIR": self.tess_dir,
            "FORMA_REPO_URL": REPO,
            "FAKE_FORMA_FIXTURE": os.path.join(FIXTURES, "fixture-tree"),
            "FAKE_FORMA_BIN": self.fakebin,
            "FAKE_FORMA_HEAD": PIN,
            "FORMA_FAKE_ARGV_LOG": self.argv_log,
            "TESSERA_HOME": os.path.join(root, "no-tessera"),
            "PATH": self.toolbin + os.pathsep + os.environ["PATH"],
        })
        # Runs land in the runs folder (the runsDir setting,
        # ~/Forma/runs by default): seat the setting on a
        # fixture folder for every chat case, so no test run
        # writes — or reads — the real home's runs folder.
        self.runs_out = os.path.join(root, "runs-out")
        out = subprocess.run(
            [os.path.join(BIN, "forma-state"), "set", "runsDir",
             self.runs_out], env=self.env, capture_output=True,
            text=True, timeout=60)
        self.assertEqual(out.returncode, 0, out.stderr)

    def tearDown(self):
        self.tmp.cleanup()

    def sh(self, *argv, env=None):
        return subprocess.run(argv, env=env or self.env,
                              capture_output=True, text=True, timeout=60)

    def chat(self, *args):
        out = self.sh(os.path.join(BIN, "forma-chat"), *args)
        self.assertEqual(out.returncode, 0, out.stderr)
        return out.stdout

    def chat_json(self, *args):
        return json.loads(self.chat(*args))

    def chat_events(self, *args):
        return [json.loads(line)
                for line in self.chat(*args).splitlines()
                if line.strip()]

    def install_ok(self):
        out = self.sh(os.path.join(BIN, "forma-install"))
        self.assertEqual(out.returncode, 0, out.stderr + out.stdout)
        self.assertTrue(json.loads(out.stdout)["ok"])

    def argv_log_text(self):
        if not os.path.isfile(self.argv_log):
            return ""
        with open(self.argv_log) as fh:
            return fh.read()

    def thread_items(self):
        return self.chat_json("thread")["records"]


class ChatSettingsTests(ChatEnvCase):
    def test_chat_settings_defaults_roundtrip_clamp(self):
        state = os.path.join(BIN, "forma-state")
        out = self.sh(state, "get")
        s = json.loads(out.stdout)
        self.assertEqual(s["chatMaxTokens"], 8192)
        self.assertEqual(s["chatHistoryDepth"], 8)
        self.sh(state, "set", "chatMaxTokens", "4096")
        self.sh(state, "set", "chatHistoryDepth", "3")
        s = json.loads(self.sh(state, "get").stdout)
        self.assertEqual(s["chatMaxTokens"], 4096)
        self.assertEqual(s["chatHistoryDepth"], 3)
        self.sh(state, "set", "chatMaxTokens", "10")
        self.sh(state, "set", "chatHistoryDepth", "99")
        s = json.loads(self.sh(state, "get").stdout)
        self.assertEqual(s["chatMaxTokens"], 256)
        self.assertEqual(s["chatHistoryDepth"], 50)


class ContextTests(ChatEnvCase):
    def setUp(self):
        super().setUp()
        self.install_ok()
        # Sentinels in state the adapter must NOT emit: an extra
        # field in the install receipt and an extra key in the
        # panel's settings file. The settings plant MERGES: the
        # base case's runsDir seating already lives in this
        # file, and the plant's point is the extra key, not a
        # wholesale replace.
        receipt_path = os.path.join(self.state_dir, "install.json")
        receipt = json.loads(open(receipt_path).read())
        receipt["sentinelNote"] = "SENTINEL-INSTALL-XYZ"
        with open(receipt_path, "w") as fh:
            json.dump(receipt, fh)
        os.makedirs(self.state_dir, exist_ok=True)
        ui_path = os.path.join(self.state_dir, "ui-state.json")
        ui = json.loads(open(ui_path).read()) \
            if os.path.isfile(ui_path) else {}
        ui["sentinel"] = "SENTINEL-STATE-XYZ"
        with open(ui_path, "w") as fh:
            json.dump(ui, fh)

    def run_eval(self, script="box(1, 1, 1)"):
        out = self.sh(os.path.join(BIN, "forma-run"), "eval",
                      "--script", script)
        self.assertEqual(out.returncode, 0, out.stderr)
        return json.loads(out.stdout)

    def test_run_writes_receipt_into_runs(self):
        env = self.run_eval()
        self.assertTrue(env["ok"], env)
        receipt = env.get("receipt")
        self.assertTrue(receipt and os.path.isfile(receipt), env)
        saved = json.loads(open(receipt).read())
        self.assertEqual(saved["subcommand"], "eval")
        self.assertTrue(saved["ok"])

    def test_context_emits_script_receipts_pin_and_nothing_else(self):
        self.run_eval()
        result = self.chat_json(
            "context", "--script", "SENTINELSCRIPT = box(9, 9, 9)")
        block = result["block"]
        # The closed emissions: current script, latest receipt
        # verdicts (the fake eval's measured JSON), pin/version.
        self.assertIn("SENTINELSCRIPT = box(9, 9, 9)", block)
        self.assertIn("watertight: yes", block)
        self.assertIn("faces: 6", block)
        self.assertIn("verts: 8", block)
        self.assertIn("ead121e", block)
        self.assertIn("forma 0.4.0", block)
        self.assertEqual(result["parts"]["scriptSource"],
                         "panel editor")
        self.assertEqual(len(result["parts"]["receipts"]), 1)
        # Nothing else the state dir holds crosses into context.
        self.assertNotIn("SENTINEL-INSTALL-XYZ", block)
        self.assertNotIn("SENTINEL-STATE-XYZ", block)

    def test_context_falls_back_to_latest_run_script(self):
        self.run_eval("box(7, 7, 7)")
        result = self.chat_json("context")
        self.assertIn("box(7, 7, 7)", result["block"])
        self.assertEqual(result["parts"]["scriptSource"],
                         "latest run")

    def test_context_fresh_state_is_honest(self):
        with tempfile.TemporaryDirectory() as root:
            env = dict(self.env)
            env["FORMA_STATE_DIR"] = os.path.join(root, "empty")
            # The fresh state dir carries no runsDir setting,
            # so the adapter resolves the default root under
            # HOME: point HOME at the empty root too, so the
            # fresh state's "no runs yet" is read against a
            # folder that is actually fresh.
            env["HOME"] = root
            out = self.sh(os.path.join(BIN, "forma-chat"),
                          "context", env=env)
            result = json.loads(out.stdout)
            self.assertIn("not installed", result["block"])
            self.assertIn("none yet", result["block"])


class AskTests(ChatEnvCase):
    def setUp(self):
        super().setUp()
        self.install_ok()
        FakeTessera.bodies = []
        FakeTessera.gets = []
        FakeTessera.health_status = 200
        FakeTessera.reply_text = REPLY_WITH_PROPOSALS
        self.server = ThreadingHTTPServer(("127.0.0.1", 0),
                                          FakeTessera)
        self.port = self.server.server_address[1]
        threading.Thread(target=self.server.serve_forever,
                         daemon=True).start()
        with open(os.path.join(self.tess_dir, "port"), "w") as fh:
            fh.write(str(self.port))

    def tearDown(self):
        self.server.shutdown()
        super().tearDown()

    def ask(self, message, script="flange = box(4, 2, 0.4)"):
        return self.chat_events("ask", "--script", script, message)

    def probe(self):
        out = self.sh(os.path.join(BIN, "forma-probe"))
        self.assertEqual(out.returncode, 0, out.stderr)
        return json.loads(out.stdout)

    def test_health_check_first_and_lane_block_rides_turn(self):
        events = self.ask("make the flange stronger")
        # The health check was the lane's first inbound call.
        self.assertEqual(FakeTessera.gets[0], "/health")
        lane = {"state": "serving", "port": self.port,
                "model": "fake-model-1", "reason": None,
                "remedy": None, "log": None}
        self.assertEqual(events[0]["event"], "meta")
        self.assertEqual(events[0]["tessera"], lane)
        self.assertEqual(events[-1]["event"], "done")
        self.assertEqual(events[-1]["tessera"], lane)
        # The persisted record carries the same block.
        with open(os.path.join(self.state_dir,
                               "chat-thread.jsonl")) as fh:
            record = json.loads(fh.readline())
        self.assertEqual(record["body"]["tessera"], lane)

    def test_probe_and_chat_agree_when_serving(self):
        events = self.ask("anyone there")
        chat_lane = events[0]["tessera"]
        probe_lane = self.probe()["tessera"]
        self.assertEqual(probe_lane["state"], chat_lane["state"])
        self.assertEqual(probe_lane["model"], chat_lane["model"])
        self.assertEqual(probe_lane["reason"], chat_lane["reason"])
        self.assertEqual(probe_lane["port"], chat_lane["port"])

    def test_ask_carries_surface_context_and_history(self):
        events = self.ask("make the flange stronger",
                          script="CTXSENTINEL = box(3, 3, 3)")
        self.assertEqual(events[0]["event"], "meta")
        self.assertEqual(events[0]["surface"], "forma")
        self.assertEqual(events[-1]["event"], "done")
        # bodies[0] is the talk check's one minimal exchange
        # (v0.4.4); the turn itself is bodies[1].
        body = FakeTessera.bodies[1]
        self.assertEqual(body["model"], "fake-model-1")
        self.assertEqual(body["max_tokens"], 8192)
        # messages: system, context block, the new message.
        self.assertIn("Forma surface state", body["messages"][1]["content"])
        self.assertIn("CTXSENTINEL = box(3, 3, 3)",
                      body["messages"][1]["content"])
        self.assertEqual(body["messages"][-1]["content"],
                         "make the flange stronger")
        # Second ask: the first exchange rides as history.
        # (bodies[2] is the second ask's talk check.)
        self.ask("keep going")
        body2 = FakeTessera.bodies[3]
        contents = [m["content"] for m in body2["messages"]]
        self.assertIn("make the flange stronger", contents)
        self.assertIn(REPLY_WITH_PROPOSALS, contents)

    def test_proposals_extracted_per_kind_and_thread_persisted(self):
        events = self.ask("propose the next steps")
        done = events[-1]
        kinds = [p["kind"] for p in done["proposals"]]
        # The invalid "teleport" block stays prose, not a card.
        self.assertEqual(kinds, ["pipe-script", "run", "geometry"])
        risks = {p["kind"]: p["risk"] for p in done["proposals"]}
        self.assertEqual(risks, {"pipe-script": "edit",
                                 "run": "act", "geometry": "design"})
        geo = done["proposals"][2]
        self.assertIn("Blender", geo["wouldInvoke"])
        items = self.thread_items()
        conv = [i for i in items if i["kind"] == "conversation"]
        self.assertEqual(len(conv), 1)
        self.assertEqual(conv[0]["surface"], "forma")
        self.assertEqual(len(conv[0]["proposals"]), 3)
        # The persisted record is an imbuuid-mem-envelope record.
        with open(os.path.join(self.state_dir,
                               "chat-thread.jsonl")) as fh:
            record = json.loads(fh.readline())
        self.assertEqual(record["kind"], "conversation")
        self.assertEqual(record["idStatus"], "PROVISIONAL")
        self.assertEqual(record["body"]["surface"], "forma")


class ProposalActionTests(ChatEnvCase):
    def setUp(self):
        super().setUp()
        self.install_ok()
        FakeTessera.bodies = []
        FakeTessera.reply_text = REPLY_WITH_PROPOSALS
        self.server = ThreadingHTTPServer(("127.0.0.1", 0),
                                          FakeTessera)
        self.port = self.server.server_address[1]
        threading.Thread(target=self.server.serve_forever,
                         daemon=True).start()
        with open(os.path.join(self.tess_dir, "port"), "w") as fh:
            fh.write(str(self.port))
        events = self.chat_events("ask", "propose the next steps")
        self.assertEqual(events[-1]["event"], "done")
        conv = [i for i in self.thread_items()
                if i["kind"] == "conversation"][0]
        self.record_id = conv["id"]
        # Indices follow the reply's proposal order.
        self.assertEqual([p["kind"] for p in conv["proposals"]],
                         ["pipe-script", "run", "geometry"])

    def tearDown(self):
        self.server.shutdown()
        super().tearDown()

    def test_apply_script_is_tap_gated_and_never_runs(self):
        before = self.argv_log_text()
        result = self.chat_json("apply-script", self.record_id, "0")
        self.assertTrue(result["ok"], result)
        self.assertEqual(result["script"], "flange = box(4, 2, 0.4)")
        self.assertEqual(result["mode"], "replace")
        # Applying moved text only: forma was never invoked.
        self.assertEqual(self.argv_log_text(), before)
        conv = [i for i in self.thread_items()
                if i["kind"] == "conversation"][0]
        self.assertTrue(conv["proposals"][0]["applied"])
        again = self.chat_json("apply-script", self.record_id, "0")
        self.assertFalse(again["ok"])

    def test_apply_script_refuses_other_kinds(self):
        result = self.chat_json("apply-script", self.record_id, "1")
        self.assertFalse(result["ok"])
        self.assertIn("not pipe-script", result["reason"])

    def test_run_tap_executes_through_forma_run(self):
        result = self.chat_json("run", self.record_id, "1",
                                "--script", "box(2, 2, 2)")
        self.assertTrue(result["ok"], result)
        self.assertIn("eval", self.argv_log_text())
        self.assertIn("watertight: yes", result["note"])
        conv = [i for i in self.thread_items()
                if i["kind"] == "conversation"][0]
        self.assertTrue(conv["proposals"][1]["ran"])
        self.assertEqual(conv["proposals"][1]["runExit"], 0)
        notes = [i for i in self.thread_items()
                 if i["kind"] == "note"]
        self.assertTrue(any("watertight: yes" in n["text"]
                            for n in notes))
        again = self.chat_json("run", self.record_id, "1",
                               "--script", "box(2, 2, 2)")
        self.assertFalse(again["ok"])

    def test_geometry_proposal_never_executes(self):
        before = self.argv_log_text()
        result = self.chat_json("run", self.record_id, "2")
        self.assertFalse(result["ok"])
        self.assertTrue(result["design"])
        # The run verb refuses geometry by kind; the refusal
        # names the proposal's own execution path — the
        # Assemble tap — instead of running anything.
        self.assertIn("Assemble in Blender", result["reason"])
        # Nothing ran, and no note claims a run.
        self.assertEqual(self.argv_log_text(), before)
        conv = [i for i in self.thread_items()
                if i["kind"] == "conversation"][0]
        self.assertFalse(conv["proposals"][2]["ran"])
        self.assertFalse(conv["proposals"][2]["assembled"])


class AssembleTests(ChatEnvCase):
    """The Assemble tap (v0.5.0): a geometry proposal
    carrying a script executes through BOTH lanes on the
    tap — forma-run eval (the engine receipt), then the
    gateway on the derived GLB — and the outcome lands in
    the thread as a typed note. The stub lane is
    FakeTessera; the stub gateway is the suite's fake
    blender behind bin/forma-blender's FORMA_BLENDER_BIN
    seam. A card without a script offers no execution; a
    failure at either stage lands as its named refusal."""

    ASK = "assemble the flange plate"

    def setUp(self):
        super().setUp()
        self.install_ok()
        FakeTessera.bodies = []
        FakeTessera.reply_text = REPLY_WITH_ASSEMBLY
        self.server = ThreadingHTTPServer(("127.0.0.1", 0),
                                          FakeTessera)
        self.port = self.server.server_address[1]
        threading.Thread(target=self.server.serve_forever,
                         daemon=True).start()
        with open(os.path.join(self.tess_dir, "port"), "w") as fh:
            fh.write(str(self.port))
        # The stub gateway: the fake blender on the seam.
        self.blenderdir = os.path.join(self.tmp.name,
                                       "blenderbin")
        os.makedirs(self.blenderdir)
        fake = os.path.join(self.blenderdir, "blender")
        shutil.copy(os.path.join(FIXTURES, "fake-blender"), fake)
        os.chmod(fake, 0o755)
        self.blender_argv = os.path.join(self.tmp.name,
                                         "blender-argv.log")
        self.env["FORMA_BLENDER_BIN"] = fake
        self.env["BLENDER_FAKE_ARGV_LOG"] = self.blender_argv
        events = self.chat_events("ask", self.ASK)
        self.assertEqual(events[-1]["event"], "done")
        conv = [i for i in self.thread_items()
                if i["kind"] == "conversation"][0]
        self.record_id = conv["id"]
        self.assertEqual([p["kind"] for p in conv["proposals"]],
                         ["geometry", "geometry"])

    def tearDown(self):
        self.server.shutdown()
        super().tearDown()

    def blender_argv_text(self):
        if not os.path.exists(self.blender_argv):
            return ""
        with open(self.blender_argv, encoding="utf-8") as fh:
            return fh.read()

    def notes(self):
        return [i for i in self.thread_items()
                if i["kind"] == "note"]

    def conversation(self):
        return [i for i in self.thread_items()
                if i["kind"] == "conversation"][0]

    def test_assemble_tap_runs_both_lanes_into_the_thread(self):
        result = self.chat_json("assemble", self.record_id, "0")
        self.assertTrue(result["ok"], result)
        self.assertEqual(result["action"], "assemble")
        # The gateway was driven with the shipped scene asset.
        self.assertIn("forma_blender_assemble.py",
                      self.blender_argv_text())
        # The thread record: both counts, the deltas named.
        self.assertTrue(
            self.conversation()["proposals"][0]["assembled"])
        notes = self.notes()
        asm = [n for n in notes
               if "assembled in Blender" in n["text"]]
        self.assertEqual(len(asm), 1)
        text = asm[0]["text"]
        self.assertIn("forma (engine receipt): watertight yes "
                      "· 8 verts / 6 faces", text)
        self.assertIn("blender (gateway): ASSEMBLED · 1 mesh "
                      "· 8 verts / 6 faces", text)
        self.assertIn("faces agree: 6 = 6", text)
        self.assertIn("verts agree: 8 = 8", text)
        # The image field is the gateway envelope's own png,
        # and the file is on disk.
        self.assertTrue(asm[0]["png"].endswith(".png"))
        self.assertTrue(os.path.isfile(asm[0]["png"]))
        self.assertEqual(result["png"], asm[0]["png"])
        # The run's receipt carries the proposal's thread
        # reference: which record, which proposal, which ask.
        with open(result["receipt"], encoding="utf-8") as fh:
            ref = json.load(fh)["proposal"]
        self.assertEqual(ref["record"], self.record_id)
        self.assertEqual(ref["index"], 0)
        self.assertEqual(ref["ask"], self.ASK)
        # A second tap refuses: the assembly already happened.
        again = self.chat_json("assemble", self.record_id, "0")
        self.assertFalse(again["ok"])
        self.assertIn("already assembled", again["reason"])

    def test_no_script_card_offers_no_execution(self):
        # Validation dropped the absent script: the card is a
        # design card, and the verb refuses it by that name.
        self.assertNotIn("script",
                         self.conversation()["proposals"][1])
        result = self.chat_json("assemble", self.record_id, "1")
        self.assertFalse(result["ok"])
        self.assertTrue(result["design"])
        self.assertIn("no runnable script", result["reason"])
        # Nothing ran at either lane, and no note landed.
        self.assertEqual(self.blender_argv_text(), "")
        self.assertEqual(self.notes(), [])
        self.assertFalse(
            self.conversation()["proposals"][1]["assembled"])

    def test_gateway_failure_lands_as_named_refusal(self):
        self.env["FAKE_BLENDER_FAIL"] = "1"
        result = self.chat_json("assemble", self.record_id, "0")
        self.assertFalse(result["ok"])
        self.assertEqual(result["stage"], "gateway")
        notes = self.notes()
        self.assertEqual(len(notes), 1)
        self.assertIn("assembly refused at the gateway stage",
                      notes[0]["text"])
        # No note dresses the partial result as success, and
        # the refusal does not mark the proposal assembled.
        self.assertFalse(any("assembled in Blender" in n["text"]
                             for n in notes))
        self.assertFalse(
            self.conversation()["proposals"][0]["assembled"])
        # The tap can be pressed again once the gateway
        # answers — and then it assembles.
        del self.env["FAKE_BLENDER_FAIL"]
        retry = self.chat_json("assemble", self.record_id, "0")
        self.assertTrue(retry["ok"], retry)
        self.assertTrue(
            self.conversation()["proposals"][0]["assembled"])

    def test_engine_failure_lands_as_named_refusal(self):
        self.env["FORMA_FAKE_FAIL"] = "1"
        result = self.chat_json("assemble", self.record_id, "0")
        self.assertFalse(result["ok"])
        self.assertEqual(result["stage"], "engine")
        notes = self.notes()
        self.assertEqual(len(notes), 1)
        self.assertIn("assembly refused at the engine stage",
                      notes[0]["text"])
        # The gateway was never reached.
        self.assertEqual(self.blender_argv_text(), "")
        self.assertFalse(
            self.conversation()["proposals"][0]["assembled"])

    def test_blender_absent_is_named(self):
        self.env["FORMA_BLENDER_BIN"] = os.path.join(
            self.tmp.name, "no-blender-here")
        result = self.chat_json("assemble", self.record_id, "0")
        self.assertFalse(result["ok"])
        self.assertEqual(result["stage"], "gateway")
        notes = self.notes()
        self.assertEqual(len(notes), 1)
        self.assertIn("Blender absent", notes[0]["text"])
        self.assertFalse(
            self.conversation()["proposals"][0]["assembled"])

    def test_panel_carries_the_assemble_tap(self):
        with open(os.path.join(PLUGIN, "Panel.qml")) as fh:
            qml = fh.read()
        self.assertIn("Assemble in Blender", qml)
        self.assertIn('"assemble"', qml)
        self.assertIn("chatImageNonce", qml)
        # The press exists only on a card carrying a script:
        # the row's visibility is gated on the script field.
        self.assertIn('typeof modelData.prop.script === "string"',
                      qml)


class ServerDownTests(ChatEnvCase):
    def probe(self):
        out = self.sh(os.path.join(BIN, "forma-probe"))
        self.assertEqual(out.returncode, 0, out.stderr)
        return json.loads(out.stdout)

    def test_no_server_lane_not_standing(self):
        # No port file (fallback 8080) and nothing answering:
        # the lane is not standing, and the refusal says so.
        events = self.chat_events("ask", "anyone there")
        self.assertEqual(len(events), 1)
        self.assertEqual(events[0]["event"], "error")
        lane = events[0]["tessera"]
        self.assertEqual(lane["state"], "down")
        self.assertTrue(lane["reason"].startswith(
            "lane not standing"), lane)
        self.assertIn("Tessera lane is down", events[0]["message"])
        self.assertIn("Conversation panel", events[0]["message"])
        # A refused ask writes no thread record.
        self.assertEqual(self.thread_items(), [])

    def test_dead_port_no_serve_process(self):
        with open(os.path.join(self.tess_dir, "port"), "w") as fh:
            fh.write("1")
        events = self.chat_events("ask", "anyone there")
        self.assertEqual(len(events), 1)
        self.assertEqual(events[0]["event"], "error")
        lane = events[0]["tessera"]
        self.assertEqual(lane["state"], "down")
        self.assertTrue(lane["reason"].startswith(
            "no serve process"), lane)
        self.assertIn("Conversation panel", events[0]["message"])

    def test_probe_and_chat_agree_when_down(self):
        with open(os.path.join(self.tess_dir, "port"), "w") as fh:
            fh.write("1")
        events = self.chat_events("ask", "anyone there")
        chat_lane = events[0]["tessera"]
        probe_lane = self.probe()["tessera"]
        # Verdict-word parity: same state, same reason, verbatim.
        self.assertEqual(probe_lane["state"], chat_lane["state"])
        self.assertEqual(probe_lane["reason"], chat_lane["reason"])
        self.assertEqual(probe_lane["remedy"], chat_lane["remedy"])
        self.assertEqual(probe_lane["port"], chat_lane["port"])


class HealthFailingTests(ChatEnvCase):
    """The lane answers TCP but /health fails: the ask must
    refuse on the health check alone — zero model calls."""

    def setUp(self):
        super().setUp()
        self.install_ok()
        FakeTessera.bodies = []
        FakeTessera.gets = []
        FakeTessera.health_status = 500
        FakeTessera.reply_text = REPLY_WITH_PROPOSALS
        self.server = ThreadingHTTPServer(("127.0.0.1", 0),
                                          FakeTessera)
        self.port = self.server.server_address[1]
        threading.Thread(target=self.server.serve_forever,
                         daemon=True).start()
        with open(os.path.join(self.tess_dir, "port"), "w") as fh:
            fh.write(str(self.port))

    def tearDown(self):
        FakeTessera.health_status = 200
        self.server.shutdown()
        super().tearDown()

    def test_health_failure_refuses_before_any_model_call(self):
        events = self.chat_events("ask", "anyone there")
        self.assertEqual(len(events), 1)
        self.assertEqual(events[0]["event"], "error")
        lane = events[0]["tessera"]
        self.assertEqual(lane["state"], "down")
        self.assertIn("health not answering", lane["reason"])
        self.assertIn("HTTP 500", lane["reason"])
        self.assertIn("Conversation panel", events[0]["message"])
        # Zero model calls: no POST, and /v1/models never read —
        # the health check was the only inbound call.
        self.assertEqual(FakeTessera.bodies, [])
        self.assertEqual(FakeTessera.gets, ["/health"])
        self.assertEqual(self.thread_items(), [])


class FakeTesseraTalkHang(FakeTessera):
    """Health and models answer; the chat path hangs — the
    lane is up, the model cannot be talked to."""

    def do_POST(self):
        length = int(self.headers.get("Content-Length") or 0)
        body = json.loads(self.rfile.read(length) or b"{}")
        FakeTessera.bodies.append(body)
        time.sleep(20)
        try:
            self._send_json({
                "choices": [{"message": {"content": "too late"},
                             "finish_reason": "stop"}]})
        except OSError:
            pass


class LaneServerCase(ChatEnvCase):
    """A running fake lane (handler per subclass) + the probe
    and serve-log helpers the talk-check fixtures share."""

    handler = FakeTessera

    def setUp(self):
        super().setUp()
        self.install_ok()
        FakeTessera.bodies = []
        FakeTessera.gets = []
        FakeTessera.health_status = 200
        FakeTessera.reply_text = "ready"
        self.server = ThreadingHTTPServer(("127.0.0.1", 0),
                                          self.handler)
        self.port = self.server.server_address[1]
        threading.Thread(target=self.server.serve_forever,
                         daemon=True).start()
        with open(os.path.join(self.tess_dir, "port"), "w") as fh:
            fh.write(str(self.port))

    def tearDown(self):
        self.server.shutdown()
        super().tearDown()

    def probe(self):
        out = self.sh(os.path.join(BIN, "forma-probe"))
        self.assertEqual(out.returncode, 0, out.stderr)
        return json.loads(out.stdout)

    def write_serve_log(self, lines):
        with open(os.path.join(self.tess_dir, "serve.log"),
                  "w") as fh:
            fh.write("\n".join(lines) + "\n")


class TalkServingTests(LaneServerCase):
    """Fixture (a): health, models and the talk exchange all
    answer — the lane grades serving, and probe and chat
    carry the identical block."""

    def test_talk_check_passes_and_block_rides(self):
        events = self.chat_events("ask", "anyone there")
        self.assertEqual(events[0]["event"], "meta")
        lane = events[0]["tessera"]
        self.assertEqual(lane["state"], "serving")
        self.assertEqual(lane["model"], "fake-model-1")
        self.assertIsNone(lane["reason"])
        # No serve.log written: the log field is null — no
        # log is no evidence.
        self.assertIsNone(lane["log"])
        # Exactly ONE talk exchange preceded the turn: the
        # check's minimal body, then the turn's own body.
        self.assertEqual(len(FakeTessera.bodies), 2)
        talk = FakeTessera.bodies[0]
        self.assertEqual(talk["model"], "fake-model-1")
        self.assertEqual(talk["max_tokens"], 32)
        self.assertEqual(talk["messages"],
                         [{"role": "user",
                           "content": "Reply with one word: "
                                      "ready"}])
        self.assertEqual(FakeTessera.bodies[1]["max_tokens"],
                         8192)
        # Full-block parity: probe and chat never disagree.
        self.assertEqual(self.probe()["tessera"], lane)

    def test_log_errors_ride_beside_a_serving_verdict(self):
        # Fixture (c): the talk check answers, but the serve
        # log carries errors — serving stands, the log field
        # is populated, and the verdict is not overridden.
        self.write_serve_log([
            "tesserax: serve started, model loading",
            "Error: CUDA kernel cache miss, recompiling",
            "tesserax: ready",
            "error: nvrtc: a warning dressed as an error",
        ])
        events = self.chat_events("ask", "anyone there")
        self.assertEqual(events[0]["event"], "meta")
        lane = events[0]["tessera"]
        self.assertEqual(lane["state"], "serving")
        self.assertEqual(lane["log"], {
            "errors": 2,
            "latest": "error: nvrtc: a warning dressed as "
                      "an error"})
        self.assertEqual(self.probe()["tessera"], lane)


def estimate_tokens(messages):
    """bin/forma-chat's prompt estimator, replicated: the
    serialized messages' length over the named constant
    PROMPT_CHARS_PER_TOKEN = 4 (the budget fixtures assert
    the recorded arithmetic against the bodies the lane
    actually received, so the replication is the check)."""
    serialized = json.dumps(messages, ensure_ascii=False)
    return -(-len(serialized) // 4)


# The window arithmetic's named constants, as forma-chat
# states them (WINDOW_MARGIN_TOKENS / COMPLETION_FLOOR).
WINDOW_MARGIN = 64
COMPLETION_FLOOR = 256


class CappedLaneMixin:
    """A lane with a stated per-request token cap: when
    report_cap is set, the models payload reports the cap
    as max_model_len (the tesserax card's own spelling);
    any POST whose max_tokens exceeds the cap is refused
    400 with a JSON error body naming the limit — the
    founder's box failure (2026-12-03: the talk check
    passed at 32 tokens, the real ask at the 8192 setting
    got a bare 400), reproduced."""

    token_cap = 1024
    report_cap = True

    def do_GET(self):
        if self.path == "/v1/models" and self.report_cap:
            FakeTessera.gets.append(self.path)
            self._send_json({"data": [{
                "id": "fake-model-1",
                "max_model_len": self.token_cap}]})
            return
        FakeTessera.do_GET(self)

    def do_POST(self):
        length = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(length)
        body = json.loads(raw or b"{}")
        if (body.get("max_tokens") or 0) > self.token_cap:
            FakeTessera.bodies.append(body)
            payload = {"error": {
                "message": "max_tokens=%d exceeds the limit "
                           "of %d tokens for this model"
                           % (body.get("max_tokens"),
                              self.token_cap),
                "type": "invalid_request_error"}}
            data = json.dumps(payload).encode("utf-8")
            self.send_response(400)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
            return
        self.rfile = io.BytesIO(raw)
        FakeTessera.do_POST(self)


class FakeTesseraCapped(CappedLaneMixin, FakeTessera):
    """The capped lane, reporting its capacity."""


class FakeTesseraSilentCap(CappedLaneMixin, FakeTessera):
    """The same refusing lane, but its models payload
    reports NO capacity — nothing to clamp from."""

    report_cap = False


class BudgetClampTests(LaneServerCase):
    """Fixture (the 0.4.6 fixture, updated to the window
    arithmetic): the lane reports a capacity on its model
    card — read since v0.4.10 as the model's whole context
    window — and 400s any per-request max_tokens above it.
    The ask must succeed by doing the window arithmetic
    BEFORE the send: the completion budget is what the
    prompt leaves in the window (capacity − prompt
    estimate − margin), never the capacity whole, and the
    budget rides the events and the persisted record."""

    handler = FakeTesseraCapped

    def test_ask_clamps_to_reported_capacity(self):
        events = self.chat_events("ask", "anyone there")
        self.assertEqual(events[0]["event"], "meta")
        budget = events[0]["budget"]
        self.assertEqual(budget["setting"], 8192)
        self.assertEqual(budget["capacity"], 1024)
        self.assertEqual(budget["threadEstimate"], 0)
        # One talk exchange (32, under the cap), then the
        # turn — sent at the window-arithmetic budget,
        # never at 8192 and never at the capacity whole.
        self.assertEqual(len(FakeTessera.bodies), 2)
        self.assertEqual(FakeTessera.bodies[0]["max_tokens"],
                         32)
        prompt_estimate = estimate_tokens(
            FakeTessera.bodies[1]["messages"])
        self.assertEqual(budget["promptEstimate"],
                         prompt_estimate)
        self.assertEqual(budget["effective"],
                         1024 - prompt_estimate - WINDOW_MARGIN)
        self.assertEqual(events[-1]["event"], "done")
        self.assertEqual(events[-1]["budget"], budget)
        self.assertEqual(FakeTessera.bodies[1]["max_tokens"],
                         budget["effective"])
        # The lane block is the talk check's, unchanged,
        # and full-block probe parity still holds.
        self.assertEqual(events[0]["tessera"]["state"],
                         "serving")
        self.assertEqual(self.probe()["tessera"],
                         events[0]["tessera"])
        # The persisted record carries the budget too.
        with open(os.path.join(self.state_dir,
                               "chat-thread.jsonl")) as fh:
            record = json.loads(fh.readline())
        self.assertEqual(record["body"]["budget"], budget)


class NoCapacityBudgetTests(LaneServerCase):
    """Fixture: the lane reports no capacity (the plain
    card). Prior behavior stands: the setting goes whole
    and the budget block says so."""

    def test_no_capacity_keeps_the_setting_whole(self):
        events = self.chat_events("ask", "anyone there")
        self.assertEqual(events[0]["event"], "meta")
        budget = events[0]["budget"]
        self.assertEqual(budget["setting"], 8192)
        self.assertEqual(budget["effective"], 8192)
        self.assertIsNone(budget["capacity"])
        # No window to do arithmetic against — but the
        # prompt estimate is still recorded, against the
        # messages as actually sent.
        self.assertEqual(budget["promptEstimate"],
                         estimate_tokens(
                             FakeTessera.bodies[1]["messages"]))
        self.assertEqual(budget["threadEstimate"], 0)
        self.assertEqual(events[-1]["event"], "done")
        self.assertEqual(FakeTessera.bodies[1]["max_tokens"],
                         8192)


class ServerWordsTests(LaneServerCase):
    """Fixture: the lane reports no capacity and refuses
    the oversized ask with a JSON error body. The refusal
    must carry the server's own words — not the bare
    'HTTP Error 400: Bad Request' the founder's box got."""

    handler = FakeTesseraSilentCap

    def test_400_body_is_surfaced_verbatim(self):
        events = self.chat_events("ask", "anyone there")
        self.assertEqual(events[-1]["event"], "error")
        message = events[-1]["message"]
        self.assertIn("max_tokens=8192 exceeds the limit "
                      "of 1024 tokens for this model", message)
        self.assertIn("HTTP 400", message)
        self.assertNotIn("Bad Request", message)
        # The talk exchange (32) passed; the ask was
        # refused on both its transports; no retry at a
        # smaller budget happened, and the refused ask
        # wrote no thread record.
        self.assertEqual(len(FakeTessera.bodies), 3)
        self.assertTrue(all(
            b["max_tokens"] in (32, 8192)
            for b in FakeTessera.bodies))
        self.assertEqual(self.thread_items(), [])


class WindowLaneMixin:
    """A lane with the founder's box's exact validation:
    the model card reports max_model_len = the window, and
    a POST is refused 400 when prompt + completion exceeds
    the window — the prompt counted from the messages as
    received (content chars over the same 4 chars/token),
    the refusal in the server's own sentence. This is the
    shape that defeated the v0.4.6 clamp: a completion
    clamped to the window whole still overflows by the
    prompt's size."""

    window = 4096

    def do_GET(self):
        if self.path == "/v1/models":
            FakeTessera.gets.append(self.path)
            self._send_json({"data": [{
                "id": "fake-model-1",
                "max_model_len": self.window}]})
            return
        FakeTessera.do_GET(self)

    def do_POST(self):
        length = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(length)
        body = json.loads(raw or b"{}")
        chars = sum(len(m.get("content") or "")
                    for m in body.get("messages") or [])
        prompt_tokens = -(-chars // 4)
        completion = body.get("max_tokens") or 0
        if prompt_tokens + completion > self.window:
            FakeTessera.bodies.append(body)
            payload = {"error": {
                "message": "This model's maximum context "
                           "length is %d tokens. However, you "
                           "requested %d tokens (%d in the "
                           "messages, %d in the completion). "
                           "Please reduce the length of the "
                           "messages or completion."
                           % (self.window,
                              prompt_tokens + completion,
                              prompt_tokens, completion),
                "type": "invalid_request_error"}}
            data = json.dumps(payload).encode("utf-8")
            self.send_response(400)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
            return
        self.rfile = io.BytesIO(raw)
        FakeTessera.do_POST(self)


class FakeTesseraWindow(WindowLaneMixin, FakeTessera):
    """The box's lane: window 4096."""


class FakeTesseraWindowSmall(WindowLaneMixin, FakeTessera):
    """A window too small for this surface's own prompt."""

    window = 768


class WindowBudgetTests(LaneServerCase):
    """Fixture: the box's configuration — window 4096, the
    setting at 32768. The ask succeeds because the
    completion budget is computed against what the prompt
    leaves: effective = window − prompt estimate −
    margin, recorded in the budget on meta / done / the
    thread record."""

    handler = FakeTesseraWindow

    def test_window_arithmetic_fits_prompt_and_completion(self):
        state = os.path.join(BIN, "forma-state")
        self.sh(state, "set", "chatMaxTokens", "32768")
        events = self.chat_events("ask", "create the empire "
                                        "state building")
        self.assertEqual(events[0]["event"], "meta")
        budget = events[0]["budget"]
        self.assertEqual(budget["setting"], 32768)
        self.assertEqual(budget["capacity"], 4096)
        self.assertEqual(budget["threadEstimate"], 0)
        # The talk exchange, then the turn at the computed
        # budget — the lane's prompt+completion validation
        # never fires.
        self.assertEqual(len(FakeTessera.bodies), 2)
        turn = FakeTessera.bodies[1]
        prompt_estimate = estimate_tokens(turn["messages"])
        self.assertEqual(budget["promptEstimate"],
                         prompt_estimate)
        self.assertEqual(budget["effective"],
                         4096 - prompt_estimate - WINDOW_MARGIN)
        self.assertEqual(turn["max_tokens"],
                         budget["effective"])
        self.assertEqual(events[-1]["event"], "done")
        self.assertEqual(events[-1]["budget"], budget)
        with open(os.path.join(self.state_dir,
                               "chat-thread.jsonl")) as fh:
            record = json.loads(fh.readline())
        self.assertEqual(record["body"]["budget"], budget)


class SmallWindowRefusalTests(LaneServerCase):
    """Fixture: a window the surface's own prompt alone
    nearly fills — less than the completion floor remains.
    The ask refuses BEFORE any send: the only POST the
    lane ever sees is the talk check's, and the reason
    carries the numbers."""

    handler = FakeTesseraWindowSmall

    def test_prompt_alone_refuses_pre_send(self):
        events = self.chat_events("ask", "anyone there")
        self.assertEqual(len(events), 1)
        self.assertEqual(events[0]["event"], "error")
        budget = events[0]["budget"]
        self.assertEqual(budget["capacity"], 768)
        self.assertGreater(budget["promptEstimate"],
                           768 - WINDOW_MARGIN - COMPLETION_FLOOR)
        message = events[0]["message"]
        self.assertIn("~%d tokens of this model's 768-token "
                      "window" % budget["promptEstimate"],
                      message)
        self.assertIn("nothing useful remains", message)
        # Zero ask POSTs: the talk exchange is the lane's
        # only POST, and no thread record was written.
        self.assertEqual(len(FakeTessera.bodies), 1)
        self.assertEqual(FakeTessera.bodies[0]["max_tokens"],
                         32)
        self.assertEqual(self.thread_items(), [])


class ThreadOverflowTests(LaneServerCase):
    """Fixture: the founder's configuration detail — Chat
    history at 9, so every ask re-sends a grown thread
    and the thread itself becomes the budget eater on the
    4096 window. With history off the same ask fits; with
    the thread re-sent, the pre-send refusal fires and
    names the thread's share in tokens."""

    handler = FakeTesseraWindow

    def seed_thread(self, exchanges, reply_chars):
        path = os.path.join(self.state_dir, "chat-thread.jsonl")
        with open(path, "a") as fh:
            for i in range(exchanges):
                fh.write(json.dumps({
                    "id": "seed-%d" % i, "kind": "conversation",
                    "body": {
                        "surface": "forma", "model": "fake-model-1",
                        "prompt": "earlier ask %d" % i,
                        "reply": "r" * reply_chars,
                        "proposals": []}}) + "\n")

    def test_thread_share_named_when_thread_overflows(self):
        state = os.path.join(BIN, "forma-state")
        # History off: the bare ask fits the window, and
        # its recorded estimate is the surface's own size.
        self.sh(state, "set", "chatHistoryDepth", "0")
        events = self.chat_events("ask", "anyone there")
        self.assertEqual(events[-1]["event"], "done")
        bare = events[0]["budget"]
        self.assertEqual(bare["threadEstimate"], 0)
        # Grow the thread: 9 exchanges of ~3,000-char
        # replies, then re-send them with every ask.
        self.seed_thread(9, 3000)
        self.sh(state, "set", "chatHistoryDepth", "9")
        posts_before = len(FakeTessera.bodies)
        events = self.chat_events("ask", "anyone there")
        self.assertEqual(len(events), 1)
        self.assertEqual(events[0]["event"], "error")
        budget = events[0]["budget"]
        # The estimate tracks the messages as actually
        # sent: the thread's share is most of the prompt,
        # and the prompt alone overflows the window.
        self.assertGreater(budget["promptEstimate"], 4096)
        self.assertGreater(budget["threadEstimate"],
                           budget["promptEstimate"]
                           - budget["threadEstimate"])
        self.assertGreater(budget["threadEstimate"],
                           bare["promptEstimate"])
        message = events[0]["message"]
        self.assertIn("the thread alone is ~%d of them"
                      % budget["threadEstimate"], message)
        self.assertIn("Chat history", message)
        # Zero ask POSTs beyond the talk check, and the
        # refused ask wrote no thread record (the 9 seeds
        # plus the one completed exchange stand).
        self.assertEqual(len(FakeTessera.bodies),
                         posts_before + 1)
        self.assertEqual(len(self.thread_items()), 10)


class TalkTimeoutTests(LaneServerCase):
    """Fixture (b): health answers, a model is named, the
    talk exchange times out — the middle state, named, with
    the serve log's latest error quoted in the refusal."""

    handler = FakeTesseraTalkHang

    def test_talk_timeout_is_unreachable_model(self):
        self.write_serve_log([
            "tesserax: serve started, model loading",
            "error: model load stalled on shard 3",
        ])
        events = self.chat_events("ask", "anyone there")
        self.assertEqual(len(events), 1)
        self.assertEqual(events[0]["event"], "error")
        lane = events[0]["tessera"]
        self.assertEqual(lane["state"], "unreachable-model")
        self.assertEqual(lane["model"], "fake-model-1")
        self.assertEqual(
            lane["reason"],
            "model unreachable: POST /v1/chat/completions "
            "on port %d timed out after 10s" % self.port)
        self.assertEqual(lane["log"], {
            "errors": 1,
            "latest": "error: model load stalled on shard 3"})
        self.assertIn("cannot be talked to",
                      events[0]["message"])
        self.assertIn("Latest serve log error: error: model "
                      "load stalled on shard 3",
                      events[0]["message"])
        self.assertIn("Conversation panel", events[0]["message"])
        # One talk attempt by the chat, none retried, and no
        # thread record written for the refused ask.
        self.assertEqual(len(FakeTessera.bodies), 1)
        self.assertEqual(self.thread_items(), [])
        # Full-block parity with the probe (its own single
        # talk attempt is bodies[1]).
        self.assertEqual(self.probe()["tessera"], lane)
        self.assertEqual(len(FakeTessera.bodies), 2)


class TalkDownParityTests(ChatEnvCase):
    """Fixture (d): health down — the 0.4.2 refusal stands
    unchanged, and probe and chat carry the identical block
    (log field included)."""

    def probe(self):
        out = self.sh(os.path.join(BIN, "forma-probe"))
        self.assertEqual(out.returncode, 0, out.stderr)
        return json.loads(out.stdout)

    def test_down_refusal_unchanged_and_parity_full_block(self):
        with open(os.path.join(self.tess_dir, "port"), "w") as fh:
            fh.write("1")
        events = self.chat_events("ask", "anyone there")
        self.assertEqual(len(events), 1)
        self.assertEqual(events[0]["event"], "error")
        lane = events[0]["tessera"]
        self.assertEqual(lane["state"], "down")
        self.assertTrue(lane["reason"].startswith(
            "no serve process"), lane)
        self.assertIn("Tessera lane is down",
                      events[0]["message"])
        self.assertEqual(self.probe()["tessera"], lane)


class ThreadToleranceTests(ChatEnvCase):
    def test_corrupt_line_never_blanks_thread(self):
        path = os.path.join(self.state_dir, "chat-thread.jsonl")
        os.makedirs(self.state_dir, exist_ok=True)
        good = {"id": "11111111-1111-8111-8111-111111111111",
                "idStatus": "PROVISIONAL",
                "ts": "2026-12-02T00:00:00-08:00",
                "kind": "conversation", "summary": "chat · forma",
                "body": {"surface": "forma", "prompt": "hi",
                         "reply": "hello", "proposals": []}}
        with open(path, "w") as fh:
            fh.write("{corrupt line\n")
            fh.write(json.dumps(good) + "\n")
            fh.write("not json at all\n")
        result = self.chat_json("thread")
        self.assertEqual(result["surface"], "forma")
        self.assertEqual(len(result["records"]), 1)
        self.assertEqual(result["records"][0]["prompt"], "hi")


class UsageTessera(FakeTessera):
    """The fake lane, reporting OpenAI-shaped usage on the
    streaming path (a usage chunk ahead of [DONE])."""

    usage_payload = {"prompt_tokens": 700,
                     "completion_tokens": 300,
                     "total_tokens": 1000}

    def do_POST(self):
        length = int(self.headers.get("Content-Length") or 0)
        body = json.loads(self.rfile.read(length) or b"{}")
        FakeTessera.bodies.append(body)
        if not body.get("stream"):
            self._send_json({
                "choices": [{"message": {"content": "ready"},
                             "finish_reason": "stop"}],
                "usage": dict(self.usage_payload)})
            return
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.end_headers()
        chunk = {"choices": [{"delta": {"content": "ready"},
                              "finish_reason": None}]}
        self.wfile.write(("data: " + json.dumps(chunk)
                          + "\n\n").encode("utf-8"))
        usage_chunk = {"choices": [{"delta": {},
                                    "finish_reason": "stop"}],
                       "usage": dict(self.usage_payload)}
        self.wfile.write(("data: " + json.dumps(usage_chunk)
                          + "\n\n").encode("utf-8"))
        self.wfile.write(b"data: [DONE]\n\n")
        self.wfile.flush()


class TwoModelUsageTessera(UsageTessera):
    """UsageTessera whose served model id can be swapped
    mid-day: /v1/models reports the class's current
    model_id, so two asks in one test can land under two
    different models (the lane's card at ask time is what
    the ledger keys by). Defaults to the plain lane's id,
    so the inherited fixtures read unchanged."""

    model_id = "fake-model-1"

    def do_GET(self):
        if self.path == "/v1/models":
            FakeTessera.gets.append(self.path)
            self._send_json({"data": [{"id": self.model_id}]})
            return
        FakeTessera.do_GET(self)


class InfomarchyUsageTests(LaneServerCase):
    """The token tie-in (SOM-DOC-11071): a completed ask folds
    its lane usage into the projection Infomarchy's collector
    reads — <XDG_STATE_HOME>/omarchy/agents/usage/
    somacomarchy-forma.json, normalizeUsage's shape.
    RECORD-FIRST (founder, 2026-12-03): the fold and the
    write happen on every completed ask whether or not the
    tracker is seated; seating controls only readership."""

    handler = UsageTessera

    def setUp(self):
        super().setUp()
        root = self.tmp.name
        self.xdg_state = os.path.join(root, "xdg-state")
        self.xdg_config = os.path.join(root, "xdg-config")
        self.env["XDG_STATE_HOME"] = self.xdg_state
        self.env["XDG_CONFIG_HOME"] = self.xdg_config
        self.usage_file = os.path.join(
            self.xdg_state, "omarchy", "agents", "usage",
            "somacomarchy-forma.json")

    def seat_tracker(self):
        os.makedirs(os.path.join(
            self.xdg_config, "omarchy", "plugins",
            "nixfred.infomarchy"))

    def ask(self, message):
        return self.chat_events("ask", "--script",
                                "flange = box(4, 2, 0.4)", message)

    def projection(self):
        with open(self.usage_file) as fh:
            return json.load(fh)

    def raw_last_record_body(self):
        path = os.path.join(self.state_dir, "chat-thread.jsonl")
        with open(path) as fh:
            lines = [line for line in fh if line.strip()]
        return json.loads(lines[-1])["body"]

    def test_completed_ask_writes_the_projection(self):
        self.seat_tracker()
        events = self.ask("make the flange stronger")
        done = events[-1]
        self.assertEqual(done["event"], "done")
        receipt = done["infomarchy"]
        self.assertTrue(receipt["written"], receipt)
        self.assertEqual(receipt["inputTokens"], 700)
        self.assertEqual(receipt["outputTokens"], 300)
        proj = self.projection()
        self.assertEqual(proj["id"], "somacomarchy-forma")
        self.assertEqual(proj["todayPrompts"], 1)
        self.assertEqual(proj["totalPrompts"], 1)
        self.assertEqual(proj["todayTotalTokens"], 1000)
        self.assertEqual(proj["todayTokensByModel"],
                         {"fake-model-1": 1000})
        self.assertEqual(proj["modelUsage"], {"fake-model-1": {
            "inputTokens": 700, "outputTokens": 300,
            "cacheReadInputTokens": 0,
            "cacheCreationInputTokens": 0}})
        today = time.strftime("%Y-%m-%d", time.localtime())
        self.assertEqual(proj["recentDays"],
                         [{"date": today, "messageCount": 1000}])
        # The receipt rides the persisted thread record too.
        self.assertEqual(self.raw_last_record_body()["infomarchy"],
                         receipt)

    def test_asks_accumulate(self):
        self.seat_tracker()
        self.ask("one")
        self.ask("two")
        proj = self.projection()
        self.assertEqual(proj["totalPrompts"], 2)
        self.assertEqual(proj["todayTotalTokens"], 2000)
        self.assertEqual(
            proj["modelUsage"]["fake-model-1"]["inputTokens"], 1400)
        self.assertEqual(
            proj["modelUsage"]["fake-model-1"]["outputTokens"], 600)

    def test_absent_tracker_still_writes_the_projection(self):
        # Record-first: no tracker seated (no plugin dir, no
        # infomarchy state dir) — the ask still folds the
        # ledger and writes the projection, creating the
        # agents-usage dir; the receipt says written and
        # rides the thread record.
        events = self.ask("make the flange stronger")
        done = events[-1]
        self.assertEqual(done["event"], "done")
        receipt = done["infomarchy"]
        self.assertTrue(receipt["written"], receipt)
        self.assertEqual(receipt["inputTokens"], 700)
        self.assertEqual(receipt["outputTokens"], 300)
        self.assertTrue(os.path.exists(self.usage_file))
        proj = self.projection()
        self.assertEqual(proj["todayTotalTokens"], 1000)
        self.assertEqual(proj["todayTokensByModel"],
                         {"fake-model-1": 1000})
        self.assertEqual(
            self.raw_last_record_body()["infomarchy"], receipt)

    def test_real_collector_reads_the_projection(self):
        repo = os.environ.get(
            "INFOMARCHY_REPO",
            os.path.expanduser("~/workspace/harvest/infomarchy/repo"))
        bun = shutil.which("bun")
        if not bun or not os.path.isfile(
                os.path.join(repo, "collector.ts")):
            self.skipTest("the real Infomarchy collector is not "
                          "on this machine (bun + repo required)")
        self.seat_tracker()
        self.ask("make the flange stronger")
        home = os.path.join(self.tmp.name, "collector-home")
        os.makedirs(home)
        env = dict(os.environ)
        env.update({
            "HOME": home, "XDG_STATE_HOME": self.xdg_state,
            "PATH": os.pathsep.join(
                [os.path.dirname(bun), "/usr/bin", "/bin"]),
            "INFOMARCHY_SKIP_GITHUB": "1",
            "INFOMARCHY_SKIP_GIT_REFRESH": "1",
            "INFOMARCHY_SKIP_EXTERNAL_IP": "1"})
        out = subprocess.run(
            [bun, "--preload",
             os.path.join(repo, "tests", "collector-offline.ts"),
             os.path.join(repo, "collector.ts"), "--id", "bg"],
            capture_output=True, text=True, timeout=180, env=env)
        self.assertEqual(out.returncode, 0, out.stderr)
        frames = [json.loads(line) for line in
                  out.stdout.splitlines() if line.strip()]
        snapshot = json.loads("".join(
            f.get("data", "") for f in frames
            if f.get("type") == "chunk"))
        row = snapshot["ai"]["usage"]["somacomarchy-forma"]
        self.assertEqual(row["name"], "Forma chat")
        self.assertTrue(row["hasTokenData"])
        self.assertEqual(row["models"][0]["id"], "fake-model-1")
        self.assertEqual(row["models"][0]["lifetimeTokens"], 1000)
        self.assertEqual(row["models"][0]["todayTokens"], 1000)


class InfomarchyTwoModelTests(InfomarchyUsageTests):
    """By-model completeness (record-first, 2026-12-03):
    two completed asks in one day under two different
    model ids — the lane's card swapped between asks —
    produce BOTH keys in todayTokensByModel and modelUsage
    with separated totals, and the real collector at the
    pin reads both model rows back. No tracker is seated
    here either: the record exists regardless."""

    handler = TwoModelUsageTessera

    def setUp(self):
        super().setUp()
        TwoModelUsageTessera.model_id = "fake-model-1"
        TwoModelUsageTessera.usage_payload = {
            "prompt_tokens": 700, "completion_tokens": 300,
            "total_tokens": 1000}

    def ask_two_models(self):
        self.ask("first ask, model one")
        TwoModelUsageTessera.model_id = "fake-model-2"
        TwoModelUsageTessera.usage_payload = {
            "prompt_tokens": 200, "completion_tokens": 100,
            "total_tokens": 300}
        self.ask("second ask, model two")

    def test_two_models_both_keys_separated_totals(self):
        self.ask_two_models()
        proj = self.projection()
        self.assertEqual(proj["totalPrompts"], 2)
        self.assertEqual(proj["todayTotalTokens"], 1300)
        self.assertEqual(proj["todayTokensByModel"], {
            "fake-model-1": 1000, "fake-model-2": 300})
        self.assertEqual(proj["modelUsage"], {
            "fake-model-1": {
                "inputTokens": 700, "outputTokens": 300,
                "cacheReadInputTokens": 0,
                "cacheCreationInputTokens": 0},
            "fake-model-2": {
                "inputTokens": 200, "outputTokens": 100,
                "cacheReadInputTokens": 0,
                "cacheCreationInputTokens": 0}})

    def test_real_collector_reads_both_model_rows(self):
        repo = os.environ.get(
            "INFOMARCHY_REPO",
            os.path.expanduser(
                "~/workspace/harvest/infomarchy/pin-13cc1f9"))
        bun = shutil.which("bun")
        if not bun or not os.path.isfile(
                os.path.join(repo, "collector.ts")):
            self.skipTest("the real Infomarchy collector is not "
                          "on this machine (bun + repo required)")
        self.ask_two_models()
        home = os.path.join(self.tmp.name, "collector-home")
        os.makedirs(home)
        env = dict(os.environ)
        env.update({
            "HOME": home, "XDG_STATE_HOME": self.xdg_state,
            "PATH": os.pathsep.join(
                [os.path.dirname(bun), "/usr/bin", "/bin"]),
            "INFOMARCHY_SKIP_GITHUB": "1",
            "INFOMARCHY_SKIP_GIT_REFRESH": "1",
            "INFOMARCHY_SKIP_EXTERNAL_IP": "1"})
        out = subprocess.run(
            [bun, "--preload",
             os.path.join(repo, "tests", "collector-offline.ts"),
             os.path.join(repo, "collector.ts"), "--id", "bg"],
            capture_output=True, text=True, timeout=180, env=env)
        self.assertEqual(out.returncode, 0, out.stderr)
        frames = [json.loads(line) for line in
                  out.stdout.splitlines() if line.strip()]
        snapshot = json.loads("".join(
            f.get("data", "") for f in frames
            if f.get("type") == "chunk"))
        row = snapshot["ai"]["usage"]["somacomarchy-forma"]
        self.assertTrue(row["hasTokenData"])
        by_id = {m["id"]: m for m in row["models"]}
        self.assertEqual(set(by_id),
                         {"fake-model-1", "fake-model-2"})
        self.assertEqual(by_id["fake-model-1"]["todayTokens"],
                         1000)
        self.assertEqual(by_id["fake-model-1"]["lifetimeTokens"],
                         1000)
        self.assertEqual(by_id["fake-model-2"]["todayTokens"],
                         300)
        self.assertEqual(by_id["fake-model-2"]["lifetimeTokens"],
                         300)


class UsageWindowTessera(UsageTessera):
    """UsageTessera whose model card states the window
    (max_model_len, the box's shape): the ask's budget gains
    a capacity, so the projection can carry window pressure
    beside the totals (phase 4, SOM-DOC-11071)."""

    window = 4096

    def do_GET(self):
        if self.path == "/v1/models":
            FakeTessera.gets.append(self.path)
            self._send_json({"data": [{
                "id": "fake-model-1",
                "max_model_len": self.window}]})
            return
        FakeTessera.do_GET(self)


class InfomarchyPressureTests(InfomarchyUsageTests):
    """Window pressure on the desk: the projection states
    the last ask's prompt share of the model's window as a
    limits[] meter, and usageStatusText carries the three
    numbers — prompt estimate, window, answer budget."""

    handler = UsageWindowTessera

    def test_projection_carries_window_pressure(self):
        self.seat_tracker()
        events = self.ask("make the flange stronger")
        done = events[-1]
        self.assertEqual(done["event"], "done")
        budget = done["budget"]
        self.assertEqual(budget["capacity"], 4096)
        pest = budget["promptEstimate"]
        eff = budget["effective"]
        self.assertEqual(eff, 4096 - pest - WINDOW_MARGIN)
        receipt = done["infomarchy"]
        self.assertTrue(receipt["written"], receipt)
        self.assertEqual(receipt["pressure"], {
            "promptEstimate": pest, "capacity": 4096,
            "effective": eff})
        proj = self.projection()
        self.assertEqual(proj["limits"], [{
            "label": "WINDOW · fake-model-1",
            "percent": round(pest / 4096, 4),
            "resetsAt": ""}])
        self.assertEqual(
            proj["usageStatusText"],
            "last ask prompt ~%s of 4,096 window · answer "
            "budget %s · local lane totals, not subscription "
            "limits" % (format(pest, ","), format(eff, ",")))

    def test_real_collector_reads_the_pressure(self):
        repo = os.environ.get(
            "INFOMARCHY_REPO",
            os.path.expanduser("~/workspace/harvest/infomarchy/repo"))
        bun = shutil.which("bun")
        if not bun or not os.path.isfile(
                os.path.join(repo, "collector.ts")):
            self.skipTest("the real Infomarchy collector is not "
                          "on this machine (bun + repo required)")
        self.seat_tracker()
        events = self.ask("make the flange stronger")
        budget = events[-1]["budget"]
        pest = budget["promptEstimate"]
        proj = self.projection()
        home = os.path.join(self.tmp.name, "collector-home")
        os.makedirs(home)
        env = dict(os.environ)
        env.update({
            "HOME": home, "XDG_STATE_HOME": self.xdg_state,
            "PATH": os.pathsep.join(
                [os.path.dirname(bun), "/usr/bin", "/bin"]),
            "INFOMARCHY_SKIP_GITHUB": "1",
            "INFOMARCHY_SKIP_GIT_REFRESH": "1",
            "INFOMARCHY_SKIP_EXTERNAL_IP": "1"})
        out = subprocess.run(
            [bun, "--preload",
             os.path.join(repo, "tests", "collector-offline.ts"),
             os.path.join(repo, "collector.ts"), "--id", "bg"],
            capture_output=True, text=True, timeout=180, env=env)
        self.assertEqual(out.returncode, 0, out.stderr)
        frames = [json.loads(line) for line in
                  out.stdout.splitlines() if line.strip()]
        snapshot = json.loads("".join(
            f.get("data", "") for f in frames
            if f.get("type") == "chunk"))
        row = snapshot["ai"]["usage"]["somacomarchy-forma"]
        self.assertEqual(len(row["limits"]), 1)
        limit = row["limits"][0]
        self.assertEqual(limit["label"], "WINDOW · fake-model-1")
        self.assertAlmostEqual(limit["percent"], pest / 4096,
                               places=3)
        self.assertEqual(row["usageStatusText"],
                         proj["usageStatusText"])
        self.assertIn("of 4,096 window", row["usageStatusText"])


class EstimateAgreementTests(LaneServerCase):
    """The agreement fixture (v0.5.6, the token meter):
    for identical inputs, the estimate's numbers EQUAL
    the ask's recorded budget exactly — one computation
    (compute_budget), two callers, so agreement is
    structural. The estimate sends NOTHING: the lane
    sees no POST from it, not even the talk check."""

    handler = FakeTesseraWindow

    def estimate(self, *args):
        return self.chat_json("estimate", *args)

    def test_estimate_equals_the_ask_budget_exactly(self):
        state = os.path.join(BIN, "forma-state")
        self.sh(state, "set", "chatMaxTokens", "32768")
        draft = "create the empire state building"
        posts_before = len(FakeTessera.bodies)
        est = self.estimate(draft)
        # The estimate sent nothing at all — no turn, no
        # talk exchange; the lane's only new traffic is
        # GETs (health + the model card).
        self.assertEqual(len(FakeTessera.bodies), posts_before)
        events = self.chat_events("ask", draft)
        budget = events[0]["budget"]
        for key in ("promptEstimate", "threadEstimate",
                    "capacity", "effective", "setting"):
            self.assertEqual(est[key], budget[key], key)
        self.assertEqual(est["capacity"], 4096)
        self.assertEqual(est["headroom"],
                         4096 - est["promptEstimate"])
        self.assertFalse(est["overflow"])
        self.assertEqual(est["model"], "fake-model-1")
        self.assertTrue(est["answering"])
        # The ask's turn still rode the same effective
        # budget the estimate stated.
        turn = FakeTessera.bodies[-1]
        self.assertEqual(turn["max_tokens"], est["effective"])

    def test_draft_growth_moves_the_estimate(self):
        small = self.estimate("box")
        grown = self.estimate(
            "box " + "and then a much longer description "
            "of the thing to build, with bevels and cuts "
            "and a long tail of detail " * 8)
        self.assertGreater(grown["promptEstimate"],
                           small["promptEstimate"])
        # An empty draft prices the surface as it stands —
        # less than any draft, and never an error.
        standing = self.estimate()
        self.assertGreater(standing["promptEstimate"], 0)
        self.assertLess(standing["promptEstimate"],
                        small["promptEstimate"])

    def test_thread_growth_moves_the_standing_estimate(self):
        before = self.estimate()
        self.assertEqual(before["threadEstimate"], 0)
        self.chat_events("ask",
                         "create the empire state building")
        after = self.estimate()
        self.assertGreater(after["threadEstimate"], 0)
        self.assertGreater(after["promptEstimate"],
                           before["promptEstimate"])


class EstimateOverflowTests(LaneServerCase):
    """The overflow state, pre-send (v0.5.6): on a window
    the surface's own prompt nearly fills, the estimate
    states overflow with the ask's exact arithmetic, and
    the ask that follows refuses with the SAME numbers —
    the meter showed the refusal before Ask was pressed."""

    handler = FakeTesseraWindowSmall

    def test_overflow_pre_send_with_the_ask_numbers(self):
        est = self.chat_json("estimate", "anyone there")
        self.assertEqual(est["capacity"], 768)
        self.assertTrue(est["overflow"])
        self.assertEqual(
            est["effective"],
            768 - est["promptEstimate"] - WINDOW_MARGIN)
        self.assertEqual(est["headroom"],
                         768 - est["promptEstimate"])
        posts = len(FakeTessera.bodies)
        events = self.chat_events("ask", "anyone there")
        self.assertEqual(events[0]["event"], "error")
        budget = events[0]["budget"]
        for key in ("promptEstimate", "threadEstimate",
                    "capacity", "effective", "setting"):
            self.assertEqual(est[key], budget[key], key)
        # The ask added only the talk check's POST before
        # its own pre-send refusal.
        self.assertEqual(len(FakeTessera.bodies), posts + 1)


class EstimateUnknownTests(ChatEnvCase):
    """The named unknowns (v0.5.6): a lane that cannot be
    read yields capacity null — the meter's unknown,
    stated, never an invented number. The estimate still
    exits 0 and prices the prompt."""

    def test_lane_down_capacity_is_null(self):
        self.install_ok()
        # A port nothing answers: bound, read, released.
        dead = ThreadingHTTPServer(("127.0.0.1", 0),
                                   FakeTessera)
        port = dead.server_address[1]
        dead.server_close()
        with open(os.path.join(self.tess_dir, "port"),
                  "w") as fh:
            fh.write(str(port))
        est = self.chat_json("estimate", "anyone there")
        self.assertIsNone(est["capacity"])
        self.assertIsNone(est["headroom"])
        self.assertIsNone(est["model"])
        self.assertFalse(est["answering"])
        self.assertFalse(est["overflow"])
        self.assertEqual(est["effective"], est["setting"])
        self.assertGreater(est["promptEstimate"], 0)


class EstimateNoCapacityTests(LaneServerCase):
    """A serving lane whose card states no window: the
    estimate reports capacity null and the setting whole
    — the same unknown the ask records."""

    handler = FakeTessera

    def test_no_capacity_card_is_null_not_invented(self):
        est = self.chat_json("estimate", "anyone there")
        self.assertTrue(est["answering"])
        self.assertEqual(est["model"], "fake-model-1")
        self.assertIsNone(est["capacity"])
        self.assertIsNone(est["headroom"])
        self.assertEqual(est["effective"], est["setting"])
        self.assertFalse(est["overflow"])
        self.assertGreater(est["promptEstimate"], 0)


class InfomarchyNoWindowTests(InfomarchyUsageTests):
    """The plain lane reports no capacity: the projection
    keeps the totals-only shape — no window meter, no
    pressure in the receipt or the status text."""

    handler = UsageTessera

    def test_no_window_no_pressure(self):
        self.seat_tracker()
        events = self.ask("make the flange stronger")
        done = events[-1]
        self.assertIsNone(done["budget"]["capacity"])
        receipt = done["infomarchy"]
        self.assertTrue(receipt["written"], receipt)
        self.assertNotIn("pressure", receipt)
        proj = self.projection()
        self.assertEqual(proj["limits"], [])
        self.assertEqual(
            proj["usageStatusText"],
            "local session totals from the Tessera lane; "
            "not subscription limits")


if __name__ == "__main__":
    unittest.main()
