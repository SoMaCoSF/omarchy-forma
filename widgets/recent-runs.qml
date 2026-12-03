// Ghost Catalog: SOM-DOC-11018 | somacomarchy.forma widgets | SoMaCoSF
import QtQuick
import Quickshell.Io

// Recent runs — the previous inputs as a list (founder,
// 2026-12-03: "the previous inputs can be in a list
// widget to be rerun"). The list itself is this widget's
// whole job: the probe's recentRuns block (bin/forma-
// probe, resolved against this file's tree) — newest
// first, each row the run's time, its verdict line and
// its script's first line, bounded at the probe's
// runsBound with the bound stated on the footer.
//
// READ-ONLY, by the contract: the widget language's list
// form (the §11 W10 file form, the board's card host)
// carries no per-item action channel back to the panel,
// so no rerun press is declared here and nothing in this
// file executes a run. Rerun lives in the panel, where
// the run act is; this module is the list, honestly
// labelled. Face hosts read title / detail; card hosts
// render the rows.
Item {
  id: root

  readonly property string probePath: {
    var url = String(Qt.resolvedUrl("../bin/forma-probe"))
    return url.replace(/^file:\/\//, "")
  }

  // The probe's recentRuns block + its stated bound.
  property var runs: []
  property int runsBound: 0
  property string probeError: ""

  readonly property int rowCount: runs.length
  readonly property string firstRowText: runs.length
    ? rowText(runs[0]) : ""
  readonly property string title: "recent runs"
  readonly property string detail: {
    if (probeError) return probeError
    if (!runs.length) return "none recorded"
    return String(runs[0].verdict || "")
  }

  implicitWidth: 0
  implicitHeight: runs.length
    ? rows.implicitHeight + 22 : 0

  function rowText(r) {
    if (!r) return ""
    var out = String(r.at || r.stamp || "") + " · "
      + String(r.verdict || "")
    if (r.script) out += " · " + String(r.script)
    return out
  }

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
      root.runs = []
      return
    }
    root.probeError = ""
    root.runs = parsed.recentRuns || []
    root.runsBound = parsed.runsBound || root.runs.length
  }

  Column {
    id: rows
    anchors.left: parent.left
    anchors.right: parent.right
    anchors.top: parent.top
    spacing: 3

    Repeater {
      model: root.runs

      delegate: Text {
        width: rows.width
        text: root.rowText(modelData)
        color: root.ink
        font.pixelSize: 12
        elide: Text.ElideRight
      }
    }

    Text {
      width: rows.width
      visible: root.runs.length > 0
      text: "newest first · at most " + root.runsBound
        + " runs (the probe's bound) · rerun lives in the"
        + " Forma panel"
      color: root.dimInk
      font.pixelSize: 11
      wrapMode: Text.Wrap
    }
  }

  readonly property color ink: (typeof center !== "undefined"
    && center && center.foreground) ? center.foreground
    : "#d8d5cc"
  readonly property color dimInk: (typeof center !== "undefined"
    && center && center.foreground)
    ? Qt.darker(center.foreground, 1.6) : "#8f8c82"
}
