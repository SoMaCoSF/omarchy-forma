#!/usr/bin/env python3
# Tab renders for the forma panel's visual pass
# (panel-details item 3): one PNG per tab plus the preview
# window, from the real Panel.qml under the fleet qml-rig,
# against a fixture HOME carrying a planted install
# receipt + stub binary + two run receipts, so the tabs
# render populated rather than empty.
#
# This is a ship-evidence tool, not a test: it prints the
# paths it wrote; a human (or the calling suite) READS
# them. The renders grade layout and paint only — the
# rig's windows are offscreen grabs, and the real shell's
# rendering stays UNVERIFIED until the founder's box, as
# every wave before.
#
# Run under the RIG's venv python:
#
#   <rig>/venv/bin/python tests/qml_tab_render.py <outdir>
#
# Writes <outdir>/tab-<name>.png and preview.png.

import json
import os
import sys
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QUICK_BACKEND", "software")
os.environ.setdefault("QSG_RHI_BACKEND", "software")

HERE = os.path.dirname(os.path.abspath(__file__))
PLUGIN = os.path.dirname(HERE)

TABS = ["server", "script", "chat", "state", "docs"]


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


def plant_fixture(home):
    """A forma state dir the probe grades as installed,
    with two run receipts for the history list."""
    state = os.path.join(home, ".local", "state",
                         "omarchy", "forma")
    bindir = os.path.join(state, "bin")
    runs = os.path.join(state, "runs")
    os.makedirs(bindir)
    os.makedirs(runs)
    stub = os.path.join(bindir, "forma")
    with open(stub, "w") as fh:
        fh.write("#!/bin/sh\necho 'forma 0.4.0'\n")
    os.chmod(stub, 0o755)
    with open(os.path.join(state, "install.json"), "w") as fh:
        json.dump({"ok": True,
                   "pin": "ead121e73d28bb0b7fd02a2b6e63fa5e7c076fb8",
                   "version": "forma 0.4.0",
                   "binDir": bindir,
                   "builtAt": "2026-12-03T05:06:00"}, fh)
    script = ("flange = box(4, 2, 0.4)\n  | cut(cyl(0.5, 1))\n"
              "  | cut(cyl(0.25, 1), at=[(-1.4,-0.5,0), "
              "(-1.4,0.5,0), (1.4,-0.5,0), (1.4,0.5,0)])")
    for stamp, sub, ms, vol in (
            ("20261203-050650-26742", "render", 87, 2.88786),
            ("20261203-051649-99336", "eval", 132, 8451.2)):
        spath = os.path.join(runs, "%s-%s.forma" % (stamp, sub))
        with open(spath, "w") as fh:
            fh.write(script)
        env = {"ok": True, "subcommand": sub, "ms": ms,
               "script": spath,
               "measures": {"volume": vol, "watertight": True,
                            "verts": 72, "faces": 144},
               "outputs": [{"kind": "png" if sub == "render"
                            else "glb",
                            "path": os.path.join(
                                runs, stamp + ".png"
                                if sub == "render"
                                else stamp + ".glb"),
                            "bytes": 20480}]}
        if sub == "render":
            env["render"] = env["outputs"][0]["path"]
        with open(os.path.join(runs, stamp + ".receipt.json"),
                  "w") as fh:
            json.dump(env, fh)
    return state


def main(argv):
    outdir = argv[1] if len(argv) > 1 else "renders"
    rig = find_rig()
    if rig is None:
        print(json.dumps({"ok": False,
                          "error": "no qml-rig reachable"}))
        return 2
    sys.path.insert(0, rig)

    import tempfile
    home = tempfile.mkdtemp(prefix="forma-visual-")
    os.environ["HOME"] = home
    state = plant_fixture(home)

    from PySide6.QtCore import (QUrl, QMetaObject, Q_ARG,
                                QObject, Qt, qInstallMessageHandler,
                                QtMsgType)
    from PySide6.QtGui import QGuiApplication, QImage, QColor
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

    # The preview's fixture render: a real PNG in the runs
    # dir, painted by Qt.
    runs = os.path.join(state, "runs")
    png_path = os.path.join(runs, "20261203-050650-26742.png")
    fixture = QImage(320, 240, QImage.Format.Format_RGB32)
    fixture.fill(QColor(58, 56, 48))
    fixture.save(png_path, "PNG")

    component = QQmlComponent(
        engine, QUrl.fromLocalFile(os.path.join(PLUGIN, "Panel.qml")))
    if component.isError():
        print(json.dumps({"ok": False, "errors": [
            e.toString() for e in component.errors()]}))
        return 1
    root = component.create()
    if root is None:
        print(json.dumps({"ok": False, "created": False}))
        return 1

    def pump(seconds):
        end = time.time() + seconds
        while time.time() < end:
            app.processEvents()
            time.sleep(0.02)

    pump(1.2)
    QMetaObject.invokeMethod(root, "open",
                             Qt.ConnectionType.DirectConnection,
                             Q_ARG("QVariant", "{}"))
    pump(1.0)

    def window_by_title(title):
        for win in app.topLevelWindows():
            if win.title() == title:
                return win
        return None

    def grab(win, path, w=1120, h=860):
        win.setTransientParent(None)
        if not win.isVisible():
            win.show()
        win.resize(w, h)
        pump(1.0)
        image = app.primaryScreen().grabWindow(
            win.winId()).toImage()
        if image.isNull():
            return False
        os.makedirs(os.path.dirname(os.path.abspath(path)),
                    exist_ok=True)
        return image.save(path)

    written = []
    main_win = window_by_title("Forma")
    if main_win is None:
        print(json.dumps({"ok": False,
                          "error": "main window not found"}))
        return 1
    for tab in TABS:
        QMetaObject.invokeMethod(
            root, "setTab", Qt.ConnectionType.DirectConnection,
            Q_ARG("QVariant", tab))
        pump(0.9)
        path = os.path.join(outdir, "tab-%s.png" % tab)
        if grab(main_win, path):
            written.append(path)

    # The preview window over the latest fixture run.
    root.setProperty("runScriptSnapshot",
                     "flange = box(4, 2, 0.4)\n  | cut(cyl(0.5, 1))")
    envelope = {
        "ok": True, "subcommand": "render", "ms": 87,
        "render": png_path,
        "measures": {"volume": 2.88786, "watertight": True,
                     "verts": 72, "faces": 144},
        "outputs": [{"kind": "png", "path": png_path,
                     "bytes": 20480}],
        "receipt": os.path.join(
            runs, "20261203-050650-26742.receipt.json"),
    }
    QMetaObject.invokeMethod(
        root, "finishRunPreview",
        Qt.ConnectionType.DirectConnection,
        Q_ARG("QVariant", envelope))
    pump(0.8)
    preview_win = window_by_title("Forma — run preview")
    if preview_win is not None:
        path = os.path.join(outdir, "preview.png")
        if grab(preview_win, path, 820, 900):
            written.append(path)

    print(json.dumps({"ok": True, "written": written,
                      "warnings": len(messages)}))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
