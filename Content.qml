// Ghost Catalog: SOM-DOC-11056 | somacomarchy.forma | SoMaCoSF
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import Quickshell.Io
import qs.Commons

// somacomarchy.forma as CONTAINER CONTENT (SOM-DOC-11054
// §3, SOM-DOC-11056): the component the panel container
// loads when a forma instance is displayed. It owns no
// window and no header — the container's chrome carries
// those — and it renders this surface's standing from its
// own probe: the engine's install and pin, the worker's
// state, the run receipts' count, and the last verdicts.
//
// The contained act is the panel's own server verb —
// bin/forma-server-ctl start/stop, bound to Ctrl+Shift+S
// per the SOM-DOC-11058 map the registration declares in
// full. The Script and Chat seats stay in the standalone
// panel in v1; chat itself rides the docked conversation
// box, and this surface's registered adapter
// (bin/forma-chat context, SOM-DOC-11018) answers for it —
// the emissions are the adapter's closed list, unchanged.
//
// The container hands the instance context in through the
// `containerContext` property ({surface, panelId, instanceId,
// sessionUuid, pluginRoot, capabilities}) after loading.
//
// Every text element is a read-only TextEdit with
// selectByMouse (CT7). QML rendering is UNVERIFIED until the
// box, the fleet's standing grade.
Item {
  id: root

  property var containerContext: null

  readonly property string pluginDir: {
    var url = String(Qt.resolvedUrl("."))
    return url.replace(/^file:\/\//, "")
  }
  readonly property string serverCtlPath:
    pluginDir + "bin/forma-server-ctl"

  property bool serverBusy: false
  property string serverNotice: ""

  Probe {
    id: probe
    intervalSec: 20
  }

  Shortcut {
    sequence: "Ctrl+Shift+S"
    onActivated: root.toggleServer()
  }

  function toggleServer() {
    if (serverBusy) return
    serverBusy = true
    serverNotice = probe.serverRunning
      ? "stopping the worker…" : "starting the worker…"
    serverProcess.command = [serverCtlPath,
      probe.serverRunning ? "stop" : "start"]
    serverProcess.running = true
  }

  Process {
    id: serverProcess
    running: false
    stdout: StdioCollector {
      waitForEnd: true
      onStreamFinished: function (text) {
        root.serverBusy = false
        root.serverNotice = "worker act returned — the "
          + "standing above re-reads from the probe."
        probe.refresh()
      }
    }
    stderr: StdioCollector {
      waitForEnd: true
      onStreamFinished: function (text) {
        var line = String(text || "").trim().split("\n")[0]
        if (line)
          root.serverNotice = line
      }
    }
  }

  Flickable {
    anchors.fill: parent
    contentWidth: width
    contentHeight: col.implicitHeight
    clip: true
    ScrollBar.vertical: ScrollBar { policy: ScrollBar.AsNeeded }

    ColumnLayout {
      id: col
      width: parent.width
      spacing: Style.space(8)

      TextEdit {
        Layout.fillWidth: true
        text: "Forma — the headless 3D engine for agents: "
          + "scripts in, measured geometry out, every run "
          + "receipted. This seat is the engine's standing; "
          + "the scripting and the chat stay the panel's."
        readOnly: true
        selectByMouse: true
        color: Color.foreground
        font.pixelSize: Style.font.body
        wrapMode: TextEdit.Wrap
      }

      TextEdit {
        Layout.fillWidth: true
        visible: root.containerContext !== null
        text: root.containerContext
          ? "instance " + String(root.containerContext.instanceId)
            + " · session "
            + String(root.containerContext.sessionUuid)
            + " · panel " + String(root.containerContext.panelId)
          : ""
        readOnly: true
        selectByMouse: true
        color: Color.accent
        font.pixelSize: Style.font.caption
        wrapMode: TextEdit.Wrap
      }

      TextEdit {
        Layout.fillWidth: true
        text: probe.installed
          ? "Engine — forma " + probe.version
            + " · pin " + probe.pinShort
            + (probe.pinCurrent ? " (current)" : " (behind)")
            + (probe.builtAt
               ? " · built " + probe.builtAt : "")
          : "Engine — not installed on this box (the "
            + "standalone panel's install act is the route; "
            + "it builds the pinned commit with cargo)."
        readOnly: true
        selectByMouse: true
        color: Color.foreground
        font.pixelSize: Style.font.body
        wrapMode: TextEdit.Wrap
      }

      TextEdit {
        Layout.fillWidth: true
        text: "Worker — "
          + (probe.serverRunning
             ? "running on port " + String(probe.serverPort)
             : "stopped")
          + " · Tessera lane "
          + (probe.tesseraPresent ? "present" : "absent")
          + (probe.nvidiaSmi
             ? " · GPU " + probe.gpuName : " · no nvidia-smi")
          + " · " + String(probe.runReceipts)
          + " run receipts · " + String(probe.threadRecords)
          + " chat records"
        readOnly: true
        selectByMouse: true
        color: Color.foreground
        font.pixelSize: Style.font.caption
        wrapMode: TextEdit.Wrap
      }

      RowLayout {
        spacing: Style.space(8)
        Button {
          text: root.serverBusy
            ? "Working…"
            : (probe.serverRunning
               ? "Stop worker" : "Start worker")
          enabled: !root.serverBusy && probe.installed
          onClicked: root.toggleServer()
        }
        TextEdit {
          Layout.fillWidth: true
          text: root.serverNotice
          visible: root.serverNotice !== ""
          readOnly: true
          selectByMouse: true
          color: Color.accent
          font.pixelSize: Style.font.caption
          wrapMode: TextEdit.Wrap
        }
      }

      TextEdit {
        Layout.fillWidth: true
        visible: probe.verdicts.length > 0
        text: "Last verdicts:"
        readOnly: true
        selectByMouse: true
        color: Color.foreground
        font.pixelSize: Style.font.caption
        wrapMode: TextEdit.Wrap
      }

      Repeater {
        model: probe.verdicts.slice(0, 5)
        delegate: TextEdit {
          Layout.fillWidth: true
          text: String(modelData)
          readOnly: true
          selectByMouse: true
          color: Color.foreground
          font.pixelSize: Style.font.caption
          wrapMode: TextEdit.Wrap
        }
      }

      TextEdit {
        Layout.fillWidth: true
        visible: probe.error !== ""
        text: probe.error
        readOnly: true
        selectByMouse: true
        color: Color.accent
        font.pixelSize: Style.font.caption
        wrapMode: TextEdit.Wrap
      }

      TextEdit {
        Layout.fillWidth: true
        text: "Declared artifacts — the install receipt, "
          + "the chat thread, and the run receipts — are "
          + "listed by the container's door below. The "
          + "script editor and the chat seat stay in the "
          + "standalone panel in v1; the conversation box "
          + "below speaks into this surface through its "
          + "registered adapter."
        readOnly: true
        selectByMouse: true
        color: Color.foreground
        font.pixelSize: Style.font.caption
        wrapMode: TextEdit.Wrap
      }
    }
  }
}
