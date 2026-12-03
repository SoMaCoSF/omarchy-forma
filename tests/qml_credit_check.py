#!/usr/bin/env python3
# The WrongNebula credit check for somacomarchy.forma.
#
# The credit block on the Server tab's Status section is
# panel copy, and copy that only exists in source is a
# claim, not a proof: this check LOADS Panel.qml under the
# fleet qml-rig (real Qt6, same discipline as
# tests/qml_load_gate.py), finds the credit element by its
# objectName in the created tree, and reads its text back
# from the live object. The text must equal the shipped
# credit string byte-for-byte.
#
# Run under the RIG's venv python:
#
#   <rig>/venv/bin/python tests/qml_credit_check.py
#
# Prints one JSON object; exit 0 = the credit renders.

import json
import os
import sys
import tempfile
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QUICK_BACKEND", "software")
os.environ.setdefault("QSG_RHI_BACKEND", "software")

HERE = os.path.dirname(os.path.abspath(__file__))
PLUGIN = os.path.dirname(HERE)

CREDIT = ("The Forma geometry engine is by WrongNebula "
          "(@WrongNebula), github.com/wrong-nebula/forma, MIT. "
          "This panel is a Somacomarchy wrap around his engine: "
          "install, receipts, chat, and lanes are the wrap; "
          "the geometry is his.")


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
    rig = find_rig()
    if rig is None:
        print(json.dumps({
            "check": "qml-credit", "ok": False,
            "error": "no qml-rig reachable (FORMA_QML_RIG unset "
                     "and no ../qml-rig sibling)"}))
        return 2
    sys.path.insert(0, rig)

    # The panel's probe processes inherit this process's
    # environment; point HOME at a scratch dir so nothing
    # here touches the operator's real state.
    os.environ["HOME"] = tempfile.mkdtemp(prefix="forma-credit-")

    from PySide6.QtCore import (QUrl, QObject, qInstallMessageHandler,
                                QtMsgType)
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

    engine = QQmlEngine()
    engine.addImportPath(os.path.join(rig, "stubs"))

    result = {"check": "qml-credit", "file": "Panel.qml"}

    component = QQmlComponent(
        engine, QUrl.fromLocalFile(os.path.join(PLUGIN, "Panel.qml")))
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

    settle(0.6)

    credit = root.findChild(QObject, "engineCredit")
    if credit is None:
        result.update({"ok": False,
                       "error": "engineCredit element not found "
                                "in the created tree"})
        print(json.dumps(result))
        return 1
    text = credit.property("text")
    result["text"] = text
    result["ok"] = text == CREDIT
    if not result["ok"]:
        result["error"] = "credit text differs from the shipped string"
    print(json.dumps(result))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
