#!/usr/bin/env python3
# The token-meter check for somacomarchy.forma (v0.5.6).
#
# Loads the REAL Panel.qml from a fixture copy of the tree
# (stub forma-probe + stub forma-chat in its bin/, the
# fixture-tree discipline) under the fleet qml-rig and
# reads the meter's face off the created tree — the
# chatMeter element's text and color, and the root's
# chatEstimate the verb landed:
#
#   standing   — a serving lane whose card states a 4096
#                window: the meter shows the three numbers
#                (prompt ~812 of 4096 window · ~3000 left
#                for the answer); then the draft is set
#                in the ask box and the landed estimate is
#                proven to describe THAT draft
#                (chatEstimateDraft) — the reprice rides
#                the field's own text-changed signal.
#   overflow   — the estimate states overflow: the meter
#                states the refusal in words BEFORE any
#                ask, in the ask's numbers, painted in the
#                chat's failure red.
#   nocapacity — the lane serves but its card states no
#                window: the meter names the unknown
#                instead of inventing a window.
#   down       — the lane is down: the meter names the
#                lane state and shows NO numbers, even
#                though an estimate landed.
#
# The stub forma-chat answers estimate from a fixture
# JSON — the verb's own arithmetic is fixture-proven in
# tests/test_forma_chat.py (agreement with the ask,
# exactly); what this check proves is the PANEL side:
# the wiring (probe landing schedules the estimate; the
# draft's text-changed reprices) and the face.
#
# Run under the RIG's venv python:
#
#   <rig>/venv/bin/python tests/qml_meter_check.py <scenario>
#
# Prints one JSON object; exit 0 = the scenario held.

import json
import os
import shutil
import sys
import tempfile
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QUICK_BACKEND", "software")
os.environ.setdefault("QSG_RHI_BACKEND", "software")

HERE = os.path.dirname(os.path.abspath(__file__))
PLUGIN = os.path.dirname(HERE)

ESTIMATES = {
    "standing": {
        "surface": "forma", "promptEstimate": 812,
        "threadEstimate": 300, "capacity": 4096,
        "effective": 3000, "setting": 3000,
        "headroom": 3284, "overflow": False,
        "floor": 256, "margin": 64,
        "model": "qwen3-0.6b", "port": 8080,
        "answering": True},
    "overflow": {
        "surface": "forma", "promptEstimate": 3900,
        "threadEstimate": 3400, "capacity": 4096,
        "effective": 132, "setting": 3000,
        "headroom": 196, "overflow": True,
        "floor": 256, "margin": 64,
        "model": "qwen3-0.6b", "port": 8080,
        "answering": True},
    "nocapacity": {
        "surface": "forma", "promptEstimate": 812,
        "threadEstimate": 300, "capacity": None,
        "effective": 3000, "setting": 3000,
        "headroom": None, "overflow": False,
        "floor": 256, "margin": 64,
        "model": "qwen3-0.6b", "port": 8080,
        "answering": True},
    "down": {
        "surface": "forma", "promptEstimate": 812,
        "threadEstimate": 300, "capacity": 4096,
        "effective": 3000, "setting": 3000,
        "headroom": 3284, "overflow": False,
        "floor": 256, "margin": 64,
        "model": "qwen3-0.6b", "port": 8080,
        "answering": True},
}


def probe_doc(scenario):
    tessera = {"state": "serving", "port": 8080,
               "model": "qwen3-0.6b", "reason": None,
               "remedy": None, "log": None}
    if scenario == "down":
        tessera = {"state": "down", "port": 8080,
                   "model": None,
                   "reason": "lane not standing",
                   "remedy": None, "log": None}
    return {
        "tessera": tessera,
        "install": {"installed": True, "pin": "ead121e",
                    "pinTarget": "ead121e",
                    "pinCurrent": True,
                    "version": "forma 0.4.0", "builtAt": None,
                    "binDir": "", "state": "installed",
                    "since": None, "error": None},
        "kernel": {"installed": False, "state": "absent",
                   "since": None, "error": None},
        "server": {"state": "stopped"},
        "gpu": {},
        "settings": {"serverPort": 8791, "serverWorkers": 4,
                     "strictDefault": True, "renderSize": 512,
                     "autoStartServer": False,
                     "expanded": False,
                     "chatMaxTokens": 3000,
                     "chatHistoryDepth": 8,
                     "previewAutoOpen": True,
                     "activeTab": "chat",
                     "updateState": "unchecked",
                     "updateReason": "", "lastVerdict": ""},
        "plugin": {"id": "somacomarchy.forma",
                   "version": "0.5.6"},
        "footprint": {"stateDir": "", "totalBytes": None,
                      "entries": {}},
        "records": {"chatThread": 0, "runReceipts": 0},
        "verdicts": [],
        "latestRun": None, "recentRuns": [], "runsBound": 8,
        "tokenPressure": {"promptEstimate": 812,
                          "capacity": 4096,
                          "headroom": 3284},
    }


def find_rig():
    env = os.environ.get("FORMA_QML_RIG")
    candidates = []
    if env:
        candidates.append(env)
    candidates.append(os.path.join(
        os.path.dirname(PLUGIN), "qml-rig"))
    for path in candidates:
        if os.path.isfile(os.path.join(path, "render.py")):
            return path
    return None


def main(argv):
    scenario = argv[1] if len(argv) > 1 else "standing"
    rig = find_rig()
    if rig is None:
        print(json.dumps({
            "check": "qml-meter", "scenario": scenario,
            "ok": False,
            "error": "no qml-rig reachable (FORMA_QML_RIG unset "
                     "and no ../qml-rig sibling)"}))
        return 2
    sys.path.insert(0, rig)

    from PySide6.QtCore import (QUrl, QObject,
                                qInstallMessageHandler, QtMsgType)
    from PySide6.QtGui import QGuiApplication
    from PySide6.QtQml import QQmlEngine, QQmlComponent
    try:
        import PySide6.QtQuickControls2  # noqa: F401
    except Exception:
        pass
    import rig_types

    messages = []

    def handler(mode, _ctx, text):
        if mode in (QtMsgType.QtWarningMsg, QtMsgType.QtCriticalMsg,
                    QtMsgType.QtFatalMsg):
            messages.append(text)

    qInstallMessageHandler(handler)
    app = QGuiApplication([argv[0]])
    rig_types.register_types()

    result = {"check": "qml-meter", "scenario": scenario,
              "file": "Panel.qml"}

    # The fixture tree: the panel's own QML, stub verbs.
    tmp = tempfile.mkdtemp(prefix="forma-meter-")
    tree = os.path.join(tmp, "tree")
    os.makedirs(os.path.join(tree, "bin"))
    for name in ("Panel.qml", "Probe.qml", "Service.qml",
                 "Content.qml"):
        shutil.copy(os.path.join(PLUGIN, name),
                    os.path.join(tree, name))
    with open(os.path.join(tree, "probe.json"), "w") as fh:
        json.dump(probe_doc(scenario), fh)
    with open(os.path.join(tree, "estimate.json"), "w") as fh:
        json.dump(ESTIMATES[scenario], fh)
    stubs = {
        "forma-probe":
            "#!/bin/sh\n"
            "cat \"$(dirname \"$0\")/../probe.json\"\n",
        "forma-chat":
            "#!/bin/sh\n"
            "case \"$1\" in\n"
            "  estimate) cat \"$(dirname \"$0\")/../estimate.json\" ;;\n"
            "  thread) echo '{\"surface\":\"forma\",\"records\":[]}' ;;\n"
            "  *) echo '{}' ;;\n"
            "esac\n",
    }
    for name, body in stubs.items():
        path = os.path.join(tree, "bin", name)
        with open(path, "w") as fh:
            fh.write(body)
        os.chmod(path, 0o755)
    home = os.path.join(tmp, "home")
    os.makedirs(home)
    os.environ["HOME"] = home

    engine = QQmlEngine()
    engine.addImportPath(os.path.join(rig, "stubs"))
    component = QQmlComponent(
        engine, QUrl.fromLocalFile(os.path.join(tree, "Panel.qml")))
    if component.isError():
        result.update({"ok": False, "created": False,
                       "errors": [e.toString()
                                  for e in component.errors()]})
        print(json.dumps(result))
        return 1
    root = component.create()
    if root is None:
        result.update({"ok": False, "created": False,
                       "errors": [e.toString()
                                  for e in component.errors()]})
        print(json.dumps(result))
        return 1
    result["created"] = True

    def settle(seconds):
        end = time.time() + seconds
        while time.time() < end:
            app.processEvents()
            time.sleep(0.02)

    def wait_for(expr, seconds):
        end = time.time() + seconds
        while time.time() < end:
            app.processEvents()
            if expr():
                return True
            time.sleep(0.02)
        return expr()

    meter = root.findChild(QObject, "chatMeter")
    field = root.findChild(QObject, "chatField")
    if meter is None or field is None:
        result.update({"ok": False,
                       "error": "chatMeter / chatField not found "
                                "in the created tree"})
        print(json.dumps(result))
        return 1

    def estimate_now():
        value = root.property("chatEstimate")
        if value is not None and hasattr(value, "toVariant"):
            value = value.toVariant()
        return value

    # The standing price: the probe landing schedules the
    # estimate; wait for the verb's answer to land.
    landed = wait_for(lambda: estimate_now() is not None, 15)
    settle(0.4)
    estimate = estimate_now() or {}
    text = meter.property("text") or ""
    result.update({
        "estimateLanded": bool(landed),
        "meterText": text,
        "meterColor": meter.property("color").name()
        if meter.property("color") is not None else None,
        "estimateDraft": root.property("chatEstimateDraft"),
        "warnings": messages,
    })

    if scenario == "standing":
        ok = bool(
            landed
            and estimate.get("capacity") == 4096
            and "prompt ~812" in text
            and "of 4096 window" in text
            and "~3000 left for the answer" in text)
        # The draft drives the reprice: set the ask box's
        # text through the field itself (its text-changed
        # signal is the meter's trigger) and prove the
        # landed estimate describes the new draft.
        field.setProperty("text", "make a flange")
        repriced = wait_for(
            lambda: root.property("chatEstimateDraft")
            == "make a flange", 15)
        settle(0.3)
        result.update({
            "draftRepriced": bool(repriced),
            "meterTextAfterDraft":
                meter.property("text") or "",
        })
        ok = ok and repriced and "prompt ~812" in (
            result["meterTextAfterDraft"])
        result["ok"] = ok
    elif scenario == "overflow":
        result["ok"] = bool(
            landed
            and "leaves less than 256" in text
            and "4096-token window" in text
            and "would refuse before sending" in text
            and result["meterColor"] == "#c0392b")
    elif scenario == "nocapacity":
        result["ok"] = bool(
            landed
            and estimate.get("capacity") is None
            and "prompt ~812" in text
            and "the lane reports no window" in text)
    elif scenario == "down":
        result["ok"] = bool(
            "the Tessera lane is down" in text
            and "812" not in text
            and "4096" not in text)
    else:
        result.update({"ok": False,
                       "error": "unknown scenario %s" % scenario})
    print(json.dumps(result))
    return 0 if result.get("ok") else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
