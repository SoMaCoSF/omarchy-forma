#!/usr/bin/env python3
# The State/Docs behavioral check for somacomarchy.forma
# (v0.4.8).
#
# The QML load gate proves Panel.qml instantiates; this
# check proves the two seats the founder's box convicted
# (2026-12-03 ~04:40 PT) behave:
#
#   Docs — the tab rendered blank on the real shell while
#   the loader chain (cat -> wait-for-end collector ->
#   docText) filled correctly under this rig (the fleet
#   Docs audit, qml-rig/docs_audit.py). The read now
#   streams through bin/forma-doc as bounded line
#   records. Scenarios prove: a large doc's FULL body
#   lands (head and tail markers, exact length), each of
#   the three docs loads, a missing doc shows its named
#   state (never a silent blank), an empty doc says so,
#   and a reselect mid-read ends on the last selection's
#   exact body.
#
#   State — the tab contradicted itself: a failed check
#   ("Could not check — the check verb returned no
#   readable result") stood over a persisted "verdict:
#   already current (0.4.4)" from an earlier apply.
#   Scenarios prove verdictLine()'s precedence: a
#   readable check speaks in its own words, a garbage
#   verb yields could-not-check with NO currency claimed
#   despite the persisted verdict riding the probe, and
#   a verb that dies on stderr surfaces its own last
#   line as the reason's evidence. (Rig seam, named:
#   rig_types' Process reads only standard output — it
#   never delivers stderr to a collector — so the
#   state-stderr scenario drives the check with a
#   stderr-dying verb, then sets updateCheckDetail the
#   way the real shell's stderr collector delivers it,
#   and asserts the composition. The delivery itself is
#   real-Quickshell behavior, the same class of rig
#   limit the Docs audit named for StdioCollector.)
#
# Run under the RIG's venv python:
#
#   <rig>/venv/bin/python tests/qml_state_docs_check.py <scenario>
#
# Scenarios: docs, docs-missing, docs-empty, docs-reselect,
# state-current, state-garbage, state-stderr.
# Prints one JSON object; exit 0 = the scenario held.

import json
import os
import shutil
import stat
import sys
import tempfile
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QUICK_BACKEND", "software")
os.environ.setdefault("QSG_RHI_BACKEND", "software")

HERE = os.path.dirname(os.path.abspath(__file__))
PLUGIN = os.path.dirname(HERE)
SCENARIO = sys.argv[1] if len(sys.argv) > 1 else "docs"

README_HEAD = "# Fixture README\nFIXTURE-README-HEAD\n"
README_TAIL = "FIXTURE-README-TAIL\n"
BUILD_BODY = "# Fixture Build\nFIXTURE-BUILD-MARKER body line\n"
VERDICT_BODY = "# Fixture Verdict\nFIXTURE-VERDICT-MARKER body line\n"

PROBE_JSON = {
    "install": {"installed": False},
    "server": {"running": False, "port": 8791},
    "gpu": {},
    "tessera": {"state": "down", "reason": "fixture"},
    "settings": {
        "serverPort": 8791, "serverWorkers": 4, "strictDefault": True,
        "renderSize": 512, "autoStartServer": False, "expanded": False,
        "chatMaxTokens": 8192, "chatHistoryDepth": 8,
        "activeTab": "server",
        "updateState": "current", "updateReason": "",
        "lastVerdict": "verdict: already current (0.4.4)",
    },
    "plugin": {"id": "somacomarchy.forma", "version": "0.4.4"},
    "footprint": {"stateDir": "/tmp/fixture-state", "totalBytes": 1,
                  "entries": []},
    "records": {"chatThread": 0, "runReceipts": 0},
    "verdicts": [],
}

UC_CURRENT = {
    "contract": 1, "pluginId": "somacomarchy.forma",
    "state": "current",
    "components": [{"name": "plugin",
                    "current": {"version": "0.4.4", "pin": None},
                    "upstream": {"version": "0.4.4", "pin": None,
                                 "source": "manifest", "graded": "primary"},
                    "checked": True, "state": "current", "reason": None}],
}


def big_readme():
    pad = "".join("padding line %04d of the fixture readme body\n" % i
                  for i in range(220))
    return README_HEAD + pad + README_TAIL


def write(path, body, executable=False):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as fh:
        fh.write(body)
    if executable:
        os.chmod(path, os.stat(path).st_mode
                 | stat.S_IEXEC | stat.S_IXGRP | stat.S_IXOTH)


def build_fixture(scenario):
    tmp = tempfile.mkdtemp(prefix="forma-statedocs-")
    tree = os.path.join(tmp, "tree")
    os.makedirs(os.path.join(tree, "bin"))
    os.makedirs(os.path.join(tree, "docs"))
    for name in ("Panel.qml", "Probe.qml", "manifest.json"):
        shutil.copy(os.path.join(PLUGIN, name), os.path.join(tree, name))
    shutil.copy(os.path.join(PLUGIN, "bin", "forma-doc"),
                os.path.join(tree, "bin", "forma-doc"))
    os.chmod(os.path.join(tree, "bin", "forma-doc"), 0o755)

    if scenario == "docs-empty":
        write(os.path.join(tree, "README.md"), "")
    else:
        write(os.path.join(tree, "README.md"), big_readme())
    if scenario != "docs-missing":
        write(os.path.join(tree, "BUILD.md"), BUILD_BODY)
    write(os.path.join(tree, "docs", "HARVEST-VERDICT.md"), VERDICT_BODY)

    write(os.path.join(tree, "bin", "forma-probe"),
          "#!/usr/bin/env python3\nimport json,sys\n"
          "sys.stdout.write(%r)\n" % json.dumps(PROBE_JSON), True)
    write(os.path.join(tree, "bin", "forma-state"),
          "#!/bin/sh\nexit 0\n", True)
    if scenario == "state-current":
        uc = ("#!/usr/bin/env python3\nimport json,sys\n"
              "sys.stdout.write(%r)\n" % json.dumps(UC_CURRENT))
    elif scenario == "state-garbage":
        uc = "#!/bin/sh\necho 'this is not json'\n"
    elif scenario == "state-stderr":
        uc = "#!/bin/sh\necho 'boom-marker-uc' >&2\nexit 1\n"
    else:
        uc = ("#!/usr/bin/env python3\nimport json,sys\n"
              "sys.stdout.write(%r)\n" % json.dumps(UC_CURRENT))
    write(os.path.join(tree, "bin", "forma-update-check"), uc, True)
    for verb in ("forma-chat", "forma-run", "forma-install",
                 "forma-server-ctl", "forma-update",
                 "forma-kernel-install", "forma-blender"):
        write(os.path.join(tree, "bin", verb), "#!/bin/sh\nexit 0\n", True)
    home = os.path.join(tmp, "home")
    os.makedirs(home)
    os.environ["HOME"] = home
    os.environ["FORMA_STATE_DIR"] = os.path.join(tmp, "state")
    return tree


def find_rig():
    env = os.environ.get("FORMA_QML_RIG")
    candidates = []
    if env:
        candidates.append(env)
    candidates.append(os.path.join(os.path.dirname(PLUGIN), "qml-rig"))
    for path in candidates:
        if os.path.isfile(os.path.join(path, "render.py")):
            return path
    return None


def main():
    rig = find_rig()
    result = {"check": "qml-state-docs", "scenario": SCENARIO}
    if rig is None:
        result.update({"ok": False,
                       "error": "no qml-rig reachable"})
        print(json.dumps(result))
        return 2
    sys.path.insert(0, rig)
    tree = build_fixture(SCENARIO)

    from PySide6.QtCore import QUrl, QMetaObject, Q_ARG, Qt
    from PySide6.QtGui import QGuiApplication
    from PySide6.QtQml import QQmlEngine, QQmlComponent, QQmlExpression
    try:
        import PySide6.QtQuickControls2  # noqa: F401
    except Exception:
        pass
    import rig_types

    app = QGuiApplication([sys.argv[0]])
    rig_types.register_types()
    engine = QQmlEngine()
    engine.addImportPath(os.path.join(rig, "stubs"))

    comp = QQmlComponent(engine, QUrl.fromLocalFile(
        os.path.join(tree, "Panel.qml")))
    if comp.isError():
        result.update({"ok": False, "created": False,
                       "errors": [e.toString() for e in comp.errors()]})
        print(json.dumps(result))
        return 1
    root = comp.create()
    if root is None:
        result.update({"ok": False, "created": False,
                       "errors": [e.toString() for e in comp.errors()]})
        print(json.dumps(result))
        return 1
    result["created"] = True

    def settle(seconds):
        end = time.time() + seconds
        while time.time() < end:
            app.processEvents()
            time.sleep(0.02)

    def settle_until(pred, timeout=8.0):
        end = time.time() + timeout
        while time.time() < end:
            app.processEvents()
            if pred():
                return True
            time.sleep(0.02)
        return pred()

    def invoke(name, *args):
        if args:
            return QMetaObject.invokeMethod(
                root, name, Qt.ConnectionType.DirectConnection,
                Q_ARG("QVariant", args[0]))
        return QMetaObject.invokeMethod(
            root, name, Qt.ConnectionType.DirectConnection)

    def evaluate(expr_text):
        expr = QQmlExpression(engine.rootContext(), root, expr_text)
        value, _undefined = expr.evaluate()
        return value

    settle(1.0)
    ok = False
    if SCENARIO in ("docs", "docs-missing", "docs-empty",
                    "docs-reselect"):
        if SCENARIO == "docs-reselect":
            invoke("loadDoc", "README.md")
            invoke("loadDoc", "BUILD.md")
            settle_until(lambda: root.property("docText") == BUILD_BODY)
            result.update({
                "docName": root.property("docName"),
                "docTextExact": root.property("docText") == BUILD_BODY})
            ok = (root.property("docName") == "BUILD.md"
                  and root.property("docText") == BUILD_BODY)
        elif SCENARIO == "docs-missing":
            invoke("loadDoc", "BUILD.md")
            settle_until(lambda: root.property("docText") != "")
            text = root.property("docText")
            result.update({"docText": text})
            ok = ("BUILD.md" in text and "could not be read" in text)
        elif SCENARIO == "docs-empty":
            invoke("loadDoc", "README.md")
            settle_until(lambda: root.property("docText") != "")
            text = root.property("docText")
            result.update({"docText": text})
            ok = ("README.md" in text and "empty" in text)
        else:
            body = big_readme()
            invoke("loadDoc", "README.md")
            settle_until(lambda: root.property("docText") == body)
            readme_exact = root.property("docText") == body
            invoke("loadDoc", "BUILD.md")
            settle_until(lambda: root.property("docText") == BUILD_BODY)
            build_exact = root.property("docText") == BUILD_BODY
            invoke("loadDoc", "docs/HARVEST-VERDICT.md")
            settle_until(lambda: root.property("docText") == VERDICT_BODY)
            verdict_exact = root.property("docText") == VERDICT_BODY
            result.update({"readmeExact": readme_exact,
                           "readmeLen": len(root.property("docText")),
                           "buildExact": build_exact,
                           "verdictExact": verdict_exact})
            ok = readme_exact and build_exact and verdict_exact
    else:
        invoke("checkUpdate")
        settle_until(lambda: root.property("updateCheck") is not None,
                     timeout=6.0)
        settle(0.6)
        uc = root.property("updateCheck")
        state = None
        try:
            state = uc.toVariant().get("state") if uc is not None else None
        except Exception:
            state = None
        verdict = evaluate("verdictLine()")
        readout = evaluate("updateReadout()")
        result.update({"state": state, "verdictLine": verdict,
                       "readout": readout})
        if SCENARIO == "state-current":
            ok = (state == "current"
                  and verdict is not None
                  and "could not run" not in str(verdict)
                  and "already current" not in str(verdict)
                  and readout is not None
                  and "Up to date (0.4.4)" in str(readout))
        elif SCENARIO == "state-garbage":
            ok = (state == "unknown"
                  and verdict is not None
                  and "could not run" in str(verdict)
                  and "no readable result" in str(verdict)
                  and "already current" not in str(verdict)
                  and readout is not None
                  and "Could not check" in str(readout))
        elif SCENARIO == "state-stderr":
            # The rig never delivers stderr (see header):
            # land the detail the way the real collector
            # would, then assert the composition.
            root.setProperty("updateCheckDetail", "boom-marker-uc")
            settle(0.3)
            verdict = evaluate("verdictLine()")
            result["verdictLine"] = verdict
            ok = (state == "unknown"
                  and verdict is not None
                  and "boom-marker-uc" in str(verdict)
                  and "already current" not in str(verdict))
    result["ok"] = bool(ok)
    print(json.dumps(result))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
