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

  // The install STATE as data (the probe's install.state,
  // read from bin/forma-install's marker/failure/receipt
  // files): "absent" | "installing" | "installed" |
  // "failed", with since (the state's own timestamp) and
  // error (the failure record's line). This is what lets a
  // reopened panel show an install another instance — or a
  // terminal — started: the state is a file fact, not this
  // instance's memory. "" until the first probe lands.
  readonly property string installState: install && install.state
    ? String(install.state) : ""
  readonly property bool installInFlight: installState === "installing"
  readonly property bool installFailed: installState === "failed"
  readonly property string installSince: install && install.since
    ? String(install.since) : ""
  readonly property string installError: install && install.error
    ? String(install.error) : ""

  // The kernel lane's install state, same discipline.
  readonly property var kernel: status && status.kernel ? status.kernel : null
  readonly property string kernelState: kernel && kernel.state
    ? String(kernel.state) : ""
  readonly property string kernelSince: kernel && kernel.since
    ? String(kernel.since) : ""
  readonly property string kernelError: kernel && kernel.error
    ? String(kernel.error) : ""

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

  // The Tessera serving lane's CONNECTION verdict (the
  // probe's tessera block): the same check bin/forma-chat
  // runs FIRST before any ask, in the same words — state
  // "serving" only when the talk check's one minimal
  // exchange answered (with the model the lane reports),
  // "unreachable-model" when health answers but the model
  // cannot be talked to, or "down" with the reason. The
  // block's log field is the serve log's evidence: recent
  // error lines counted, the latest quoted; it rides
  // beside the verdict and never overrides it. Null until
  // the first probe lands.
  readonly property var tessera: status && status.tessera ? status.tessera : null
  readonly property string tesseraState: tessera && tessera.state
    ? String(tessera.state) : ""
  readonly property bool tesseraServing: tesseraState === "serving"
  readonly property bool tesseraUnreachable: tesseraState === "unreachable-model"
  readonly property string tesseraModel: tessera && tessera.model
    ? String(tessera.model) : ""
  readonly property string tesseraReason: tessera && tessera.reason
    ? String(tessera.reason) : ""
  readonly property var tesseraLog: tessera && tessera.log
    ? tessera.log : null
  readonly property int tesseraLogErrors: tesseraLog
    && tesseraLog.errors !== undefined ? Number(tesseraLog.errors) : 0
  readonly property string tesseraLogLatest: tesseraLog && tesseraLog.latest
    ? String(tesseraLog.latest) : ""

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
  // Preview auto-open (the run preview window): default ON,
  // the forma-state default — a stored false is the only
  // thing that turns it off.
  readonly property bool cfgPreviewAutoOpen: settings
    ? settings.previewAutoOpen !== false : true

  // State tab material (SOM-DOC-11039): this panel's identity,
  // its persisted tab + plugin-update state, its state dir's
  // footprint, the records this surface has written, and its
  // last verdicts — all from the probe's own blocks.
  readonly property string cfgActiveTab: settings
    && settings.activeTab ? String(settings.activeTab) : "server"
  readonly property string cfgUpdateState: settings
    && settings.updateState ? String(settings.updateState) : "unchecked"
  readonly property string cfgUpdateReason: settings
    && settings.updateReason ? String(settings.updateReason) : ""
  readonly property string cfgLastVerdict: settings
    && settings.lastVerdict ? String(settings.lastVerdict) : ""
  readonly property string cfgRunsDir: settings
    && settings.runsDir ? String(settings.runsDir) : ""

  // The runs folder (the probe's output block): the runsDir
  // setting resolved — a stored path, else ~/Forma/runs —
  // and whether a run could write there. Every run artifact
  // and receipt lands at this root; the panel's Runs folder
  // setting displays it and the State tab reports it.
  readonly property var output: status && status.output
    ? status.output : null
  readonly property string outputRoot: output && output.root
    ? String(output.root) : ""
  readonly property bool outputWritable: !!(output
    && output.writable)

  readonly property var plugin: status && status.plugin ? status.plugin : null
  readonly property string pluginId: plugin && plugin.id
    ? String(plugin.id) : "somacomarchy.forma"
  readonly property string pluginVersion: plugin && plugin.version
    ? String(plugin.version) : ""

  readonly property var footprint: status && status.footprint
    ? status.footprint : null
  readonly property string stateDir: footprint && footprint.stateDir
    ? String(footprint.stateDir) : ""
  readonly property var fpEntries: footprint && footprint.entries
    ? footprint.entries : null

  readonly property var records: status && status.records
    ? status.records : null
  readonly property int threadRecords: records && records.chatThread
    ? Number(records.chatThread) : 0
  readonly property int runReceipts: records && records.runReceipts
    ? Number(records.runReceipts) : 0

  readonly property var verdicts: status && status.verdicts
    ? status.verdicts : []
}
