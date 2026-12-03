// Ghost Catalog: SOM-DOC-11018 | somacomarchy.forma widgets | SoMaCoSF
import QtQuick
import Quickshell.Io

// Latest render — forma's newest run picture as a module
// (SOM-DOC-11054 §11 W10, the single-file form; founder,
// 2026-12-03: "the widget can show the images in a
// module"). The data channel is this plugin's own probe
// (bin/forma-probe, resolved against this file's tree —
// the panel's own seam): its latestRun block names the
// newest receipt's render (or draw) file, the envelope's
// own field, never a path reconstructed here. The Image
// shows THAT file: each run's picture is its own file, so
// a new run replaces the old picture in place, and
// caching is off so no earlier picture can stand in. An
// image the host cannot load falls back to naming the
// file — never a blank module, never a stand-in picture.
// Face hosts (the container strip) read title / detail;
// card hosts render the content below.
Item {
  id: root

  readonly property string probePath: {
    var url = String(Qt.resolvedUrl("../bin/forma-probe"))
    return url.replace(/^file:\/\//, "")
  }

  // The probe's latestRun block; null until the first
  // probe lands, and null after when no run is recorded.
  property var latestRun: null
  property string probeError: ""

  readonly property string imageFile: {
    if (!latestRun) return ""
    return String(latestRun.render || latestRun.draw || "")
  }
  readonly property string imageName: {
    if (!imageFile) return ""
    var parts = imageFile.split("/")
    return parts[parts.length - 1]
  }
  // The run's stamp rides the source as the cache-bust:
  // a new run is a new file AND a new query, so the
  // picture on the module is the newest run's, in place.
  readonly property string imageSource: {
    if (!imageFile) return ""
    var stamp = latestRun && latestRun.stamp
      ? String(latestRun.stamp) : ""
    return "file://" + imageFile + "?run=" + stamp
  }
  readonly property int imageStatus: pic.status
  readonly property bool imageReady: pic.status === Image.Ready
  readonly property bool imageFailed: imageFile !== ""
    && pic.status === Image.Error

  readonly property string title: "latest render"
  readonly property string detail: {
    if (probeError) return probeError
    if (!latestRun) return "none recorded"
    return String(latestRun.verdict || "")
  }

  implicitWidth: 0
  implicitHeight: imageFile ? 184 : 0

  Process {
    id: probeProcess
    running: false
    command: [root.probePath]

    stdout: StdioCollector {
      waitForEnd: true
      onStreamFinished: root.apply(text)
    }
  }

  Timer {
    interval: 60000
    repeat: true
    running: root.hostOpened
    onTriggered: root.refresh()
  }

  readonly property bool hostOpened: (typeof center === "undefined"
    || !center || center.opened === undefined)
    ? true : !!center.opened
  onHostOpenedChanged: if (hostOpened) refresh()

  Component.onCompleted: refresh()

  function refresh() {
    if (!probeProcess.running) probeProcess.running = true
  }

  function apply(output) {
    var parsed = null
    try {
      parsed = JSON.parse(String(output || ""))
    } catch (e) {
      parsed = null
    }
    if (!parsed || typeof parsed !== "object") {
      root.probeError = "probe returned no readable status"
      root.latestRun = null
      return
    }
    root.probeError = ""
    root.latestRun = parsed.latestRun || null
  }

  Column {
    anchors.fill: parent
    spacing: 4

    Item {
      width: parent.width
      height: 156
      visible: root.imageFile !== ""

      Image {
        id: pic
        anchors.fill: parent
        source: root.imageSource
        cache: false
        fillMode: Image.PreserveAspectFit
        asynchronous: true
        visible: !root.imageFailed
      }

      // The fallback: an unloadable image names its file.
      Text {
        anchors.centerIn: parent
        width: parent.width
        visible: root.imageFailed
        text: "render not loadable: " + root.imageName
        color: root.ink
        font.pixelSize: 12
        wrapMode: Text.Wrap
        horizontalAlignment: Text.AlignHCenter
      }
    }

    Text {
      width: parent.width
      visible: root.imageFile !== ""
      text: root.detail + (root.latestRun && root.latestRun.at
        ? " · " + String(root.latestRun.at) : "")
      color: root.ink
      font.pixelSize: 12
      elide: Text.ElideRight
    }
  }

  readonly property color ink: (typeof center !== "undefined"
    && center && center.foreground) ? center.foreground
    : "#d8d5cc"
}
