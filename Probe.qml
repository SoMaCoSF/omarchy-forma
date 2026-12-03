import QtQuick
import Quickshell.Io

// Shared state probe for somacomarchy.forma.
//
// Runs bin/forma-probe on an interval and parses its single JSON
// status object: the install receipt (present? on the pin? what
// version answers?), the forma-server state (pidfile + /health),
// the GPU/CUDA/Tessera-lane status block, and this panel's own
// settings. The QML never invents state — a field the probe
// could not read stays null and the surface says so.
//
// Path seam (UNVERIFIED in the real shell, same note as the
// sibling probes): the script path is derived from this file's
// own URL via Qt.resolvedUrl, standard Quickshell behavior.
Item {
  id: root
  visible: false

  property int intervalSec: 20

  // Parsed probe output; null until the first probe lands.
  property var status: null
  property string error: ""

  readonly property string pluginDir: {
    var url = String(Qt.resolvedUrl("."))
    return url.replace(/^file:\/\//, "")
  }
  readonly property string probePath: pluginDir + "bin/forma-probe"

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
    interval: Math.max(5, root.intervalSec) * 1000
    running: true
    repeat: true
    onTriggered: root.refresh()
  }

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
      root.error = "probe returned no readable status"
      return
    }
    root.status = parsed
    root.error = parsed.error || ""
  }

  // Convenience views over the raw status.
  readonly property var install: status && status.install ? status.install : null
  readonly property bool installed: !!(install && install.installed)
  readonly property string version: install && install.version
    ? String(install.version) : ""
  readonly property string pin: install && install.pin
    ? String(install.pin) : ""
  readonly property string pinShort: pin ? pin.substring(0, 7) : ""
  readonly property bool pinCurrent: !!(install && install.pinCurrent)
  readonly property string builtAt: install && install.builtAt
    ? String(install.builtAt) : ""
  readonly property string binDir: install && install.binDir
    ? String(install.binDir) : ""

  readonly property var server: status && status.server ? status.server : null
  readonly property bool serverRunning: !!(server && server.running)
  readonly property var serverHealth: server && server.health ? server.health : null
  readonly property int serverPort: server && server.port
    ? Number(server.port) : 8791

  readonly property var gpu: status && status.gpu ? status.gpu : null
  readonly property bool nvidiaSmi: !!(gpu && gpu.nvidiaSmi)
  readonly property string gpuName: gpu && gpu.name ? String(gpu.name) : ""
  readonly property string gpuDriver: gpu && gpu.driver ? String(gpu.driver) : ""
  readonly property bool cudaToolkit: !!(gpu && gpu.cudaToolkit)
  readonly property var tesseraLane: gpu && gpu.tesseraLane ? gpu.tesseraLane : null
  readonly property bool tesseraPresent: !!(tesseraLane
    && (tesseraLane.binary || tesseraLane.plugin))

  // This panel's settings, as persisted by bin/forma-state
  // (defaults merged there). Null until the first probe lands;
  // the panel falls back to the documented defaults meanwhile.
  readonly property var settings: status && status.settings ? status.settings : null
  readonly property int cfgServerPort: settings && settings.serverPort
    ? Number(settings.serverPort) : 8791
  readonly property int cfgServerWorkers: settings && settings.serverWorkers
    ? Number(settings.serverWorkers) : 4
  readonly property bool cfgStrict: settings ? settings.strictDefault !== false : true
  readonly property int cfgRenderSize: settings && settings.renderSize
    ? Number(settings.renderSize) : 512
  readonly property bool cfgAutoStart: !!(settings && settings.autoStartServer)
  readonly property bool expanded: !!(settings && settings.expanded)
  readonly property int cfgChatMaxTokens: settings && settings.chatMaxTokens
    ? Number(settings.chatMaxTokens) : 8192
  readonly property int cfgChatHistoryDepth: settings
    && settings.chatHistoryDepth !== undefined
    && settings.chatHistoryDepth !== null
    ? Number(settings.chatHistoryDepth) : 8
}
