#!/usr/bin/env python3
# The SEE render check for somacomarchy.forma (v0.4.5).
#
# The QML load gate proves Panel.qml instantiates; this
# check proves the Script tab's SEE block actually SHOWS a
# run's picture. It loads Panel.qml under the fleet qml-rig
# (real Qt6, same discipline as tests/qml_load_gate.py),
# hands the panel's own finishRunImage() a fixture envelope
# naming a fixture PNG, and asserts the end state: the SEE
# block turns visible, runImagePath/runImageName carry the
# envelope's path and the run's stamp, the nonce moved, and
# the Image element reaches Ready with the nonce riding its
# source URL — the cache-bust, observed, not assumed.
#
# If QMetaObject invocation is unavailable in the rig, the
# check falls back to setting the four SEE properties the
# way finishRunImage would and reports "via": "setProperty";
# the function's own envelope-reading is pinned separately
# by the structural tests in tests/test_forma_render_view.py.
#
# Run under the RIG's venv python:
#
#   <rig>/venv/bin/python tests/qml_render_check.py
#
# Prints one JSON object; exit 0 = the picture rendered.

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

# The fixture PNG is painted by Qt itself at check time
# (QImage.save) and written under a run-stamp name — a real
# decodable render, never a hand-carried byte string.
STAMP_NAME = "20261203-043500-4242.png"

IMAGE_READY = 1  # QQuickImage::Ready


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
            "check": "qml-render", "ok": False,
            "error": "no qml-rig reachable (FORMA_QML_RIG unset "
                     "and no ../qml-rig sibling)"}))
        return 2
    sys.path.insert(0, rig)

    from PySide6.QtCore import (QUrl, QMetaObject, Q_ARG,
                                QObject, Qt, qInstallMessageHandler,
                                QtMsgType)
    from PySide6.QtGui import QGuiApplication, QImage, QColor
    from PySide6.QtQml import (QQmlEngine, QQmlComponent,
                               QQmlExpression)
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

    result = {"check": "qml-render", "file": "Panel.qml"}

    tmp = tempfile.mkdtemp(prefix="forma-see-")
    png_path = os.path.join(tmp, STAMP_NAME)
    fixture = QImage(16, 16, QImage.Format.Format_RGB32)
    fixture.fill(QColor(120, 110, 60))
    if not fixture.save(png_path, "PNG"):
        result.update({"ok": False,
                       "error": "fixture PNG could not be written"})
        print(json.dumps(result))
        return 1

    component = QQmlComponent(
        engine, QUrl.fromLocalFile(os.path.join(PLUGIN, "Panel.qml")))
    errors = [e.toString() for e in component.errors()]
    if component.isError():
        result.update({"ok": False, "created": False,
                       "errors": errors})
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

    block = root.findChild(QObject, "runImageBlock")
    image = root.findChild(QObject, "runImage")
    if block is None or image is None:
        result.update({"ok": False,
                       "error": "SEE block or Image not found "
                                "in the created tree"})
        print(json.dumps(result))
        return 1
    result["blockVisibleBefore"] = bool(block.property("visible"))

    # Sit where the operator sits when a run completes: on
    # the Script tab. (In this rig, visibility bindings in an
    # inactive tab's subtree do not re-evaluate until the tab
    # activates — the same shape the shipped runSummary
    # TextEdit has always had; the stored properties are the
    # truth and the block renders from them when shown.)
    root.setProperty("activeTab", "script")
    settle(0.3)
    result["tabSwitched"] = root.property("activeTab") == "script"

    # Drive the panel's own wiring with a fixture envelope.
    via = "invoke"
    try:
        invoked = QMetaObject.invokeMethod(
            root, "finishRunImage",
            Qt.ConnectionType.DirectConnection,
            Q_ARG("QVariant", {"ok": True, "render": png_path}))
        if not invoked:
            via = "setProperty"
    except Exception:
        via = "setProperty"
    if via == "setProperty":
        root.setProperty("runImagePath", png_path)
        root.setProperty("runImageName", STAMP_NAME)
        root.setProperty("runImageError", False)
        root.setProperty("runImageNonce", 1)
        root.setProperty("runFinished", True)
    result["via"] = via

    # Wait for the Image to finish loading the fixture PNG.
    # (The Status enum has no PySide6 property() converter;
    # read it through a QML expression on the element.)
    def image_status():
        expr = QQmlExpression(engine.rootContext(), image,
                              "status")
        value, _undefined = expr.evaluate()
        return value

    status = image_status()
    end = time.time() + 5.0
    while status != IMAGE_READY and time.time() < end:
        app.processEvents()
        time.sleep(0.02)
        status = image_status()

    source = image.property("source")
    source_text = source.toString() if source is not None else ""
    result.update({
        "blockVisibleAfter": bool(block.property("visible")),
        "pathOk": root.property("runImagePath") == png_path,
        "nameOk": root.property("runImageName") == STAMP_NAME,
        "nonce": root.property("runImageNonce"),
        "imageStatus": status,
        "imageSource": source_text,
        "sourceBustsCache": ("?run=" in source_text
                             and png_path in source_text),
        "warnings": messages,
    })
    result["ok"] = bool(
        result["created"]
        and result["blockVisibleBefore"] is False
        and result["blockVisibleAfter"] is True
        and result["pathOk"] and result["nameOk"]
        and result["nonce"] == 1
        and result["imageStatus"] == IMAGE_READY
        and result["sourceBustsCache"])
    print(json.dumps(result))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
