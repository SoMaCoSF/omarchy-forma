#!/usr/bin/env python3
# Tests for somacomarchy.forma's native chat call
# (SOM-DOC-11018): the context adapter (emissions are a closed
# list — the panel's script + latest run receipts + the pin,
# and nothing else the state dir holds), the ask path against
# a fake tesserax (stdlib http.server), proposal extraction
# per kind, and the tap discipline: applying a script never
# runs it, a run executes only through the tap verb, and a
# geometry proposal can never execute. QML device rendering
# is UNVERIFIED (no QML runtime here), as with the rest of
# this plugin.
#
# Run: python3 -m unittest discover -s tests -v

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
        # panel's settings file.
        receipt_path = os.path.join(self.state_dir, "install.json")
        receipt = json.loads(open(receipt_path).read())
        receipt["sentinelNote"] = "SENTINEL-INSTALL-XYZ"
        with open(receipt_path, "w") as fh:
            json.dump(receipt, fh)
        os.makedirs(self.state_dir, exist_ok=True)
        with open(os.path.join(self.state_dir, "ui-state.json"),
                  "w") as fh:
            json.dump({"sentinel": "SENTINEL-STATE-XYZ"}, fh)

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
                "remedy": None}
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
        body = FakeTessera.bodies[0]
        self.assertEqual(body["model"], "fake-model-1")
        self.assertEqual(body["max_tokens"], 8192)
        # messages: system, context block, the new message.
        self.assertIn("Forma surface state", body["messages"][1]["content"])
        self.assertIn("CTXSENTINEL = box(3, 3, 3)",
                      body["messages"][1]["content"])
        self.assertEqual(body["messages"][-1]["content"],
                         "make the flange stronger")
        # Second ask: the first exchange rides as history.
        self.ask("keep going")
        body2 = FakeTessera.bodies[1]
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
        self.assertIn("not built into this plugin", result["reason"])
        # Nothing ran, and no note claims a run.
        self.assertEqual(self.argv_log_text(), before)
        conv = [i for i in self.thread_items()
                if i["kind"] == "conversation"][0]
        self.assertFalse(conv["proposals"][2]["ran"])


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


if __name__ == "__main__":
    unittest.main()
