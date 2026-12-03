#!/usr/bin/env python3
# The run-preview check for somacomarchy.forma
# (panel-details item 1: auto-open preview window).
#
# Loads Panel.qml under the fleet qml-rig (real Qt6, same
# discipline as tests/qml_render_check.py), drives the
# panel's own finishRunPreview() with fixture envelopes,
# and asserts the end state per scenario:
#
#   image   — a render envelope naming a fixture PNG:
#             the preview window is visible, the preview
#             Image reaches Ready with the nonce in its
#             source, the verdict text carries the
#             envelope's measures, the script text is the
#             snapshotted script, the artifacts name the
#             PNG, and the runs dir is the artifact's folder.
#   noimage — an eval envelope with measures but no
#             render/draw: the window still opens, the
#             named no-image state shows, the verdict line
#             still carries the measures.
#   off     — previewAutoOpen set false first: the same
#             completion does NOT open the window; the
#             demand path (openPreview) then does.
#   reopen  — auto-open fires, the operator closes the
#             window, openPreview reopens it for the same
#             run (the demand press beside the SEE block).
#
# Rig seam, named: the rig's FloatingWindow stub is a real
# QtQuick Window, and under the offscreen platform its
# visible property does not flip on set (proven directly:
# setProperty("visible", True) reads back False) — the
# window's actual appearance is the real shell's behavior,
# UNVERIFIED here as in every wave. What this check proves
# is the panel's side: the open act fires (root.previewOpen,
# the panel-side record the window's visible change keeps
# in step) and the window's content state is the run's.
#
# Run under the RIG's venv python:
#
#   <rig>/venv/bin/python tests/qml_preview_check.py <scenario>
#
# Prints one JSON object; exit 0 = the scenario held.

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

STAMP_NAME = "20261203-052500-7777.png"
GLB_NAME = "20261203-052500-7777.glb"
SCRIPT_TEXT = "flange = box(4, 2, 0.4)\n  | cut(cyl(0.5, 1))"
MEASURES = {"volume": 2.88786, "watertight": True,
            "verts": 72, "faces": 144}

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
    scenario = argv[1] if len(argv) > 1 else "image"
    rig = find_rig()
    if rig is None:
        print(json.dumps({
            "check": "qml-preview", "scenario": scenario,
            "ok": False,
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

    result = {"check": "qml-preview", "scenario": scenario,
              "file": "Panel.qml"}

    tmp = tempfile.mkdtemp(prefix="forma-preview-")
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

    window = root.findChild(QObject, "previewWindow")
    image = root.findChild(QObject, "previewImage")
    verdict = root.findChild(QObject, "previewVerdict")
    script_el = root.findChild(QObject, "previewScript")
    artifacts = root.findChild(QObject, "previewArtifacts")
    empty = root.findChild(QObject, "previewEmpty")
    if None in (window, image, verdict, script_el, artifacts, empty):
        result.update({"ok": False,
                       "error": "preview window elements not found "
                                "in the created tree"})
        print(json.dumps(result))
        return 1
    result["windowVisibleBefore"] = bool(window.property("visible"))

    def invoke(name, *args):
        call = [Q_ARG("QVariant", a) for a in args]
        return QMetaObject.invokeMethod(
            root, name, Qt.ConnectionType.DirectConnection, *call)

    # The operator's seat: the script as snapshotted at the
    # press, then the run completes.
    root.setProperty("runScriptSnapshot", SCRIPT_TEXT)
    if scenario == "off":
        root.setProperty("previewAutoOpen", False)

    if scenario == "noimage":
        envelope = {
            "ok": True, "subcommand": "eval", "ms": 42,
            "measures": MEASURES,
            "outputs": [{"kind": "glb",
                         "path": os.path.join(tmp, GLB_NAME),
                         "bytes": 16384}],
            "receipt": os.path.join(
                tmp, "20261203-052500-7777.receipt.json"),
        }
    else:
        envelope = {
            "ok": True, "subcommand": "render", "ms": 87,
            "render": png_path, "measures": MEASURES,
            "outputs": [{"kind": "png", "path": png_path,
                         "bytes": 20480}],
            "receipt": os.path.join(
                tmp, "20261203-052500-7777.receipt.json"),
        }
    if not invoke("finishRunPreview", envelope):
        result.update({"ok": False,
                       "error": "finishRunPreview not invocable"})
        print(json.dumps(result))
        return 1
    settle(0.4)

    def image_status():
        expr = QQmlExpression(engine.rootContext(), image, "status")
        value, _undefined = expr.evaluate()
        return value

    result.update({
        "windowVisibleAfter": bool(root.property("previewOpen")),
        "hasRun": bool(root.property("previewHasRun")),
        "verdictText": verdict.property("text") or "",
        "scriptText": script_el.property("text") or "",
        "artifactsText": artifacts.property("text") or "",
        "emptyVisible": bool(empty.property("visible")),
        "emptyText": empty.property("text") or "",
        "runsDir": root.property("previewRunsDir"),
        "warnings": messages,
    })

    if scenario == "image":
        status = image_status()
        end = time.time() + 5.0
        while status != IMAGE_READY and time.time() < end:
            app.processEvents()
            time.sleep(0.02)
            status = image_status()
        source = image.property("source")
        source_text = source.toString() if source is not None else ""
        result.update({
            "imageStatus": status,
            "imageSource": source_text,
            "sourceBustsCache": ("?run=" in source_text
                                 and png_path in source_text),
        })
        result["ok"] = bool(
            result["windowVisibleBefore"] is False
            and result["windowVisibleAfter"] is True
            and result["hasRun"] is True
            and result["imageStatus"] == IMAGE_READY
            and result["sourceBustsCache"]
            and "volume 2.88786" in result["verdictText"]
            and "watertight yes" in result["verdictText"]
            and "72 verts / 144 faces" in result["verdictText"]
            and result["scriptText"] == SCRIPT_TEXT
            and STAMP_NAME in result["artifactsText"]
            and result["runsDir"] == tmp)
    elif scenario == "noimage":
        result["ok"] = bool(
            result["windowVisibleAfter"] is True
            and result["hasRun"] is True
            and result["emptyVisible"] is True
            and "produced no image" in result["emptyText"]
            and "volume 2.88786" in result["verdictText"]
            and "72 verts / 144 faces" in result["verdictText"]
            and GLB_NAME in result["artifactsText"])
    elif scenario == "off":
        suppressed = result["windowVisibleAfter"] is False
        invoke("openPreview")
        settle(0.3)
        result["windowAfterDemand"] = bool(
            root.property("previewOpen"))
        result["ok"] = bool(
            suppressed and result["hasRun"] is True
            and result["windowAfterDemand"] is True)
    elif scenario == "reopen":
        opened = result["windowVisibleAfter"] is True
        invoke("closePreview")
        settle(0.2)
        closed = root.property("previewOpen") is False
        invoke("openPreview")
        settle(0.3)
        result["windowAfterReopen"] = bool(
            root.property("previewOpen"))
        result["ok"] = bool(
            opened and closed and result["windowAfterReopen"])
    else:
        result.update({"ok": False,
                       "error": "unknown scenario " + scenario})
    print(json.dumps(result))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
