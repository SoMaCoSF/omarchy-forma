import QtQuick
import Quickshell.Io

// somacomarchy.forma service: the headless owner of the forma
// probe, plus the one autostart decision.
//
// Mounted at startup (manifest keepLoaded: true). It keeps the
// probe warm so the panel opens on fresh state. On load it runs
// bin/forma-server-ctl's autostart verb exactly once: that verb
// starts forma-server only when the panel's autoStartServer
// setting is on and forma is installed — the decision lives in
// the script and the setting, not in QML. Everything else about
// the server lifecycle is the panel's explicit Start/Stop.
Item {
  id: root
  visible: false

  readonly property string pluginDir: {
    var url = String(Qt.resolvedUrl("."))
    return url.replace(/^file:\/\//, "")
  }
  readonly property string ctlPath: pluginDir + "bin/forma-server-ctl"

  Probe {
    id: probe
    intervalSec: 20
  }

  Process {
    id: autostartProcess
    running: false
    command: [root.ctlPath, "autostart"]
    stdout: StdioCollector {
      waitForEnd: true
      onStreamFinished: probe.refresh()
    }
  }

  Component.onCompleted: autostartProcess.running = true

  // State mirrors, for anything the host lets look this service up.
  readonly property var status: probe.status
  readonly property bool installed: probe.installed
  readonly property bool serverRunning: probe.serverRunning

  function refresh() {
    probe.refresh()
  }
}
