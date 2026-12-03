// Ghost Catalog: SOM-DOC-11015 | somacomarchy.forma | SoMaCoSF
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import Quickshell
import Quickshell.Io
import qs.Commons

// somacomarchy.forma panel: install, run, and serve forma
// (wrong-nebula/forma) — a pure-Rust headless 3D modeling
// engine built for agents.
//
// The shell contract mirrors the estate's other panels: a
// panel entry point is an Item exposing open(payloadJson) and
// close(), owning its own FloatingWindow, reporting a
// user-initiated close back through the injected `shell`
// facade.
//
// Forma's shape drives this panel's shape (BUILD.md has the
// full read): forma's core is a ONE-SHOT CLI (eval / render /
// draw), so runs are a verb here — script in, typed envelope
// out, artifacts kept in the runs folder (the panel's Runs
// folder setting, default ~/Forma/runs — the operator's work
// product in a folder they can open, not the state dir). The
// only long-running process is the opt-in forma-server HTTP
// worker, and this panel is its lifecycle owner (Start/Stop,
// loopback only).
//
// GPU honesty: forma is a zero-GPU engine — its studio
// renderer is CPU by design — so this panel installs no CUDA
// and forma needs none. The GPU/CUDA block below is a status
// read: what GPU and driver are present, whether a CUDA
// toolkit is on PATH, and whether the Tessera lane (which
// owns CUDA on an Omarchy box) is present. If a future forma
// ever needs CUDA, the route is the Tessera lane, and this
// panel will say so; it will never install a toolkit itself.
//
// Settings are panel controls (founder law): server port,
// workers, strict default, render size, autostart, expanded —
// persisted by bin/forma-state, written by this panel. No
// file editing, ever.
//
// Chat (SOM-DOC-11018): this panel also carries the native
// chat call on the forma surface — the Chat tab below talks
// to the local model through bin/forma-chat, which assembles
// each turn from this surface's state (current script, latest
// run receipts) and renders the model's typed proposals as
// tap-to-execute cards. Geometry proposals are design cards
// for the headless Blender lane: one carrying a script offers
// an Assemble tap — the person's tap runs it through the
// engine and the Python gateway, and the ASSEMBLED receipt
// lands in the thread; the model itself executes nothing.
//
// Tabs (SOM-DOC-11039, Panel Standard B1): the panel's groups
// are tab seats — Server (engine install + forma-server
// lifecycle + server settings), Script (the editor and runs),
// Chat (the chat call + chat settings), State (this panel's
// own truth: identity, the PLUGIN update button, health,
// footprint, records, verdicts), Docs (the shipped docs, read
// in-panel). The panel reopens on the tab it was left on
// (bin/forma-state activeTab).
//
// SEE (v0.4.5): the Script tab shows the current run's
// render inline under its receipt summary — upstream's
// interaction is script → render → look, and a render that
// exists only as a file in runs/ is that loop left open.
// The panel reads the image path from the run envelope's
// render/draw field (never a path it constructs), and the
// Image source carries a per-run nonce with caching off, so
// a run is never shown an earlier model's picture.
//
// STATE/DOCS (v0.4.8): the Docs read streams through
// bin/forma-doc as bounded line records — the one-shot
// cat of the 9,121-char README into a wait-for-end
// collector rendered blank on the real shell while the
// same chain filled under the rig — and the State tab's
// verdict line is one channel (verdictLine()) with
// precedence, so a failed check can never stand over a
// stale "already current" again. Both seats name their
// failures in place, never as silence.
//
// Two updates live in this panel and are never the same
// thing: the ENGINE install/refresh (Server tab,
// bin/forma-install, the pinned forma build) and the PLUGIN
// update (State tab, bin/forma-update, this panel from its
// repo). The labels say which is which, both ways.
Item {
  id: root

  property var settings: ({})

  // Host-injected by the panel Loader (shell.pluginShellFor
  // facade): summon/hide/toggle scoped to this plugin.
  property var shell: null
  property bool closingFromHost: false

  readonly property bool opened: window.visible
  property string notice: ""
  property bool noticeIsError: false
  property string runSummary: ""
  // SEE state for the Script tab (v0.4.5; see finishRunImage):
  // the current run's image path exactly as the run envelope
  // named it, the file's basename (the run's stamp, for the
  // caption), whether that image failed to load here, a
  // per-run nonce that makes the Image source unique per run,
  // and whether any run has finished — the empty state shows
  // only once one has.
  property string runImagePath: ""
  property string runImageName: ""
  property bool runImageError: false
  property int runImageNonce: 0
  property bool runFinished: false

  // Section paint (panel-details item 3, LCARS-HEX): a hex
  // seat drawn once, used at two sizes of emphasis — the
  // tab rail (gold ONLY on the active tab: selected is one
  // of the two states gold may mark) and the section
  // labels (always matte: a header is neither live nor
  // selected). Paint only — this component carries no
  // behavior, and neither do the labels built from it.
  component HexMark: Canvas {
    property bool active: false
    width: 16
    height: 16
    onActiveChanged: requestPaint()
    onPaint: {
      var ctx = getContext("2d")
      ctx.reset()
      var w = width, h = height, cx = w / 2, cy = h / 2
      var r = Math.min(w, h) / 2 - 1
      ctx.beginPath()
      for (var i = 0; i < 6; i++) {
        var a = Math.PI / 3 * i - Math.PI / 2
        var x = cx + r * Math.cos(a), y = cy + r * Math.sin(a)
        if (i === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y)
      }
      ctx.closePath()
      ctx.fillStyle = active ? "#C9A227" : "#232b31"
      ctx.fill()
      ctx.strokeStyle = active ? "#C9A227" : "#46525b"
      ctx.lineWidth = 1
      ctx.stroke()
    }
  }

  component SectionLabel: RowLayout {
    property string text: ""
    spacing: 6
    HexMark { active: false }
    Text {
      text: parent.text
      color: Color.foreground
      font.pixelSize: Style.font.body
    }
  }
  // The chat thread's image nonce (v0.5.0): an assembly
  // note's render shows inline in the thread under the
  // same cache discipline as the SEE block — the source
  // carries this nonce, bumped on every thread load, and
  // the Image caches nothing, so a note can never be
  // answered with an earlier render's pixels.
  property int chatImageNonce: 0
  // The folder the last completed run landed in, exactly as
  // its envelope named it (runsDir) — the panel answers
  // "where did it go" on its own face, with an Open act
  // pointing at that folder (the runs folder, never the
  // state dir).
  property string lastRunDir: ""

  // Preview state (panel-details item 1): the last finished
  // run as the preview window shows it — built ONCE per run
  // by finishRunPreview from the same envelope the SEE block
  // reads, so the window and the tab can never disagree
  // about a run. The image is the envelope's named render
  // file (render, else draw, else a Blender assembly's png
  // when the tie-in lands), the verdict line is composed
  // from the envelope's own measures, the script is the
  // exact text the operator ran (snapshotted at the press),
  // and the artifact lines are the envelope's outputs. The
  // auto-open setting (forma-state previewAutoOpen, default
  // ON) gates only the window's appearance at completion;
  // the state is built either way, so the Preview press
  // beside the SEE block opens the same window on demand.
  property bool previewAutoOpen: true
  property bool previewHasRun: false
  // The panel-side record that the preview window is open:
  // set by the open acts, cleared by the window's own
  // visible change (however the shell closed it). The
  // window's visible property is the shell's fact; this is
  // the panel's, kept in step by onVisibleChanged below.
  property bool previewOpen: false
  property string previewImagePath: ""
  property string previewImageName: ""
  property bool previewImageError: false
  property int previewNonce: 0
  property string previewTitle: ""
  property string previewVerdict: ""
  property string previewScript: ""
  property string previewArtifacts: ""
  property string previewRunsDir: ""
  property string runScriptSnapshot: ""

  // Run history (panel-details item 2): the previous runs
  // as bin/forma-history reduces them from the runs root's
  // persisted receipts — each row the run's time, verdict
  // line, and script, with a Rerun press that executes the
  // script as a NEW run through the same runProcess (new
  // receipt + artifacts; the old run is never overwritten).
  property var runHistory: []

  readonly property string pluginDir: {
    var url = String(Qt.resolvedUrl("."))
    return url.replace(/^file:\/\//, "")
  }
  readonly property string installPath: pluginDir + "bin/forma-install"
  readonly property string ctlPath: pluginDir + "bin/forma-server-ctl"
  readonly property string runPath: pluginDir + "bin/forma-run"
  readonly property string statePath: pluginDir + "bin/forma-state"
  readonly property string chatPath: pluginDir + "bin/forma-chat"
  readonly property string updateCheckPath: pluginDir + "bin/forma-update-check"
  readonly property string updatePath: pluginDir + "bin/forma-update"
  readonly property string docPath: pluginDir + "bin/forma-doc"
  readonly property string historyPath: pluginDir + "bin/forma-history"

  // Tab seats (SOM-DOC-11039): the active tab is part of the
  // panel's state slice — persisted through bin/forma-state,
  // restored on open, so the panel reopens as it was left.
  property string activeTab: "server"

  // Plugin update (SOM-DOC-11016 via the State tab): the last
  // check verb result (typed JSON) and the last apply verdict
  // line. The ENGINE install state is probe.install — a
  // different thing, on the Server tab.
  property var updateCheck: null
  property string updateVerdict: ""
  // The check verb's stderr tail, kept beside a failed
  // check so an unreadable result names its evidence
  // instead of standing as a bare generic line.
  property string updateCheckDetail: ""

  // Docs seat (DC1–DC4): the selected shipped doc and its
  // text, read from the tree at selection time — no copy.
  // The read STREAMS (bin/forma-doc emits the document as
  // bounded line records, the chat event discipline): the
  // one-shot `cat` into a wait-for-end collector rendered
  // blank on the real shell (founder's box, 2026-12-03)
  // while the same chain filled under the rig, whose
  // collector is a reimplementation — no single large
  // delivery is ever trusted to survive the collector
  // intact. docSeq tags each read; records from any other
  // read are refused, so a reselect can never interleave
  // two documents. docSettled marks a read that reached
  // its done/error record; a stream that ends unsettled
  // is named in the tab, never left blank.
  property string docName: ""
  property string docText: ""
  property int docSeq: 0
  property bool docSettled: true
  property string docPending: ""

  // Chat surface state (SOM-DOC-11018, the native chat call on
  // this surface): the thread as bin/forma-chat reports it, and
  // the in-flight ask's live slot — the conversation panel's
  // pattern, so a slow generation is seen, never silent.
  property var chatThread: []
  property var pendingChat: null
  property string liveChatReply: ""
  property int chatElapsed: 0
  property int chatMaxTokens: 8192
  property int chatHistoryDepth: 8
  // The last ask's budget as bin/forma-chat reported it
  // (v0.4.6; window arithmetic since v0.4.10): {setting,
  // effective, capacity, promptEstimate} from the meta
  // event — the lane's model card may state a capacity
  // (the model's whole context window), and the effective
  // completion budget is what the prompt left in it. Null
  // until the first ask; the Chat max tokens caption
  // states the window arithmetic beside the setting when
  // the effective budget differs from it.
  property var chatBudget: null
  // The token meter (v0.5.6, founder 2026-12-03): the
  // standing price of the next ask, from bin/forma-chat
  // estimate — the ask's own window arithmetic computed
  // WITHOUT sending, over the surface state plus the
  // draft in the ask box, so the meter's numbers ARE the
  // ask's numbers for the same inputs (one computation,
  // two callers). Null until the first estimate lands;
  // chatEstimateDraft records the draft the landed
  // estimate describes, so a draft it no longer matches
  // reads as remeasuring, never as current.
  property var chatEstimate: null
  property string chatEstimateDraft: ""
  property bool chatEstimatePending: false

  // The thread flattened to rows for the ListView: one row
  // per exchange, one per proposal (so a proposal card is a
  // delegate of its own, with its record id on the row), one
  // per system note.
  readonly property var chatModel: {
    var rows = []
    for (var i = 0; i < root.chatThread.length; i++) {
      var rec = root.chatThread[i]
      if (rec.kind === "note") {
        rows.push({ rowKind: "note", text: rec.text || "",
                    ts: rec.ts || "", png: rec.png || "" })
        continue
      }
      rows.push({ rowKind: "exchange", prompt: rec.prompt || "",
                  reply: rec.reply || "", ts: rec.ts || "",
                  model: rec.model || "", pending: false,
                  failed: false })
      var props = rec.proposals || []
      for (var j = 0; j < props.length; j++)
        rows.push({ rowKind: "proposal", recordId: rec.id,
                    prop: props[j] })
    }
    if (pendingChat) rows.push({ rowKind: "exchange",
      prompt: pendingChat.prompt, reply: liveChatReply, ts: "",
      model: "", pending: true,
      failed: pendingChat.failed === true })
    return rows
  }

  Timer {
    interval: 1000
    repeat: true
    running: root.pendingChat !== null
    onTriggered: root.chatElapsed = root.chatElapsed + 1
  }

  // Working copies of the panel settings, loaded once from the
  // probe (which reads bin/forma-state) and persisted on every
  // change. The bin scripts read the persisted file themselves,
  // so what the controls show is what the verbs use.
  property bool settingsLoaded: false
  property int serverPort: 8791
  property int serverWorkers: 4
  property bool strictDefault: true
  property int renderSize: 512
  property bool autoStartServer: false
  property bool expanded: false
  // The runs folder as the probe resolves it (the runsDir
  // setting, else ~/Forma/runs): the Settings field shows
  // this effective path, so what the operator reads is
  // where the next run will actually land.
  property string runsDir: ""

  function open(payloadJson) {
    window.visible = true
    probe.refresh()
    loadThread()
    loadHistory()
    root.refreshEstimate()
  }

  // ---- run history (panel-details item 2) -----------------
  // The list is the receipts' reduction, read by
  // bin/forma-history — the panel invents no rows. It
  // refreshes on open and after every run this panel
  // finishes (the new run's receipt is on disk by then).

  function loadHistory() {
    if (historyProcess.running) return
    historyProcess.command = [historyPath]
    historyProcess.running = true
  }

  // Rerun: the row's stored script, executed as a NEW run
  // through the panel's own run path — the editor takes the
  // script first (the operator sees exactly what is about
  // to run, and runForma's snapshot carries it), then the
  // run proceeds with the row's subcommand and its kernel
  // flag, so the rerun reproduces the original act. The
  // finished rerun lands in the SEE block, the preview
  // (auto-open setting included), and the history list like
  // any operator-triggered run; the old run's receipt and
  // artifacts are never touched.
  function rerunRun(row) {
    if (!row || typeof row.script !== "string"
        || row.script.trim() === "")
      return
    if (runProcess.running) return
    scriptField.text = row.script
    root.runForma(String(row.subcommand || "eval"),
                  row.kernel === true)
  }

  // ---- chat (SOM-DOC-11018) --------------------------------
  // The chat talks to the local Tessera model through
  // bin/forma-chat, which assembles each turn from THIS
  // surface's state (current script + latest run receipts).
  // Proposals in a reply are offers: applying a script,
  // running a run, and assembling a geometry proposal are
  // separate taps below, executed by this plugin's own
  // verbs. A geometry proposal has no run path; its path is
  // the Assemble tap, and only when it carries a script.

  function loadThread() {
    if (chatThreadProcess.running) return
    chatThreadProcess.command = [chatPath, "thread"]
    chatThreadProcess.running = true
  }

  function chatAsk() {
    var prompt = chatField.text.trim()
    if (prompt === "" || chatAskProcess.running) return
    root.pendingChat = { prompt: prompt, failed: false }
    root.liveChatReply = ""
    root.chatElapsed = 0
    chatField.text = ""
    chatAskProcess.command = [chatPath, "ask", "--script",
      scriptField.text, prompt]
    chatAskProcess.running = true
  }

  function onChatEvent(line) {
    var ev = root.parseJson(line)
    if (!ev || !ev.event) return
    if (ev.event === "meta") {
      if (ev.budget) root.chatBudget = ev.budget
    } else if (ev.event === "delta") {
      root.liveChatReply = root.liveChatReply + String(ev.text || "")
    } else if (ev.event === "done") {
      root.liveChatReply = String(ev.reply || root.liveChatReply)
      root.pendingChat = null
      loadThread()
      probe.refresh()
      // The thread grew by this exchange: reprice the
      // meter against the new standing state.
      root.scheduleEstimate()
    } else if (ev.event === "error") {
      root.liveChatReply = String(ev.message || "the ask failed")
      if (root.pendingChat) root.pendingChat.failed = true
    }
  }

  // The token meter's engine (v0.5.6): the draft, the
  // script, the thread, and the settings all move the
  // price, so every edit schedules a reprice (debounced —
  // typing is faster than the verb), and a reprice asked
  // for while one is in flight runs when it lands. The
  // verb is forma-chat estimate: GETs only, nothing sent.
  function scheduleEstimate() {
    chatEstimateTimer.restart()
  }

  function refreshEstimate() {
    // No probe has landed yet: there is no lane verdict
    // to price against, and the meter invents nothing —
    // the probe's landing schedules the estimate again
    // (its onStatusChanged), so the first price follows
    // the first verdict by moments.
    if (!probe.status) return
    if (estimateProcess.running) {
      root.chatEstimatePending = true
      return
    }
    var draft = chatField.text.trim()
    root.chatEstimateDraft = draft
    estimateProcess.command = [chatPath, "estimate",
      "--script", scriptField.text, draft]
    estimateProcess.running = true
  }

  function onEstimateResult(text) {
    var r = root.parseJson(text)
    if (r && r.promptEstimate !== undefined)
      root.chatEstimate = r
    if (root.chatEstimatePending) {
      root.chatEstimatePending = false
      root.refreshEstimate()
    }
  }

  // The meter's face: three numbers when the lane serves
  // and states a window — the prompt as it would be sent
  // (surface + thread + the draft in the box), the
  // window, and what the window leaves for the answer.
  // Overflow is stated BEFORE Ask is pressed, in the
  // ask's own numbers. A lane that is down, or a card
  // that states no window, is named as such — the meter
  // invents no number.
  function meterText() {
    if (!probe.tessera)
      return "token meter: not measured yet — the lane "
        + "verdict and the first estimate are still landing"
    if (!probe.tesseraServing)
      return "token meter: the Tessera lane is "
        + String(probe.tesseraState || "down")
        + " — no window to measure against until it serves"
    var est = root.chatEstimate
    if (!est) return "token meter: measuring…"
    var stale = root.chatEstimateDraft !== chatField.text.trim()
      ? " · remeasuring…" : ""
    if (est.capacity === null || est.capacity === undefined)
      return "token meter: prompt ~" + String(est.promptEstimate)
        + " · the lane reports no window — an ask sends "
        + "your full setting (" + String(est.effective) + ")"
        + stale
    if (est.overflow)
      return "token meter: the prompt alone (~"
        + String(est.promptEstimate) + ") leaves less than "
        + String(est.floor) + " of this model's "
        + String(est.capacity) + "-token window — an ask "
        + "now would refuse before sending; shorten the "
        + "thread (Chat history) or the ask"
    return "token meter: prompt ~" + String(est.promptEstimate)
      + " of " + String(est.capacity) + " window · ~"
      + String(est.effective) + " left for the answer" + stale
  }

  function applyProposal(recordId, prop) {
    if (chatActionProcess.running) return
    chatActionProcess.command = [chatPath, "apply-script",
      String(recordId), String(prop.index)]
    chatActionProcess.running = true
  }

  function runProposal(recordId, prop) {
    if (chatActionProcess.running) return
    chatActionProcess.command = [chatPath, "run",
      String(recordId), String(prop.index), "--script",
      scriptField.text]
    chatActionProcess.running = true
  }

  // The Assemble tap (v0.5.0): the geometry proposal's
  // execution path. No script argument — the proposal
  // carries its own script; the verb runs it through the
  // engine and the Blender gateway, and the outcome (the
  // ASSEMBLED note, or its named refusal) lands in the
  // thread, which the action process reloads on completion.
  function assembleProposal(recordId, prop) {
    if (chatActionProcess.running) return
    chatActionProcess.command = [chatPath, "assemble",
      String(recordId), String(prop.index)]
    chatActionProcess.running = true
  }

  // An assembly's render joins the Script tab's SEE block
  // under its discipline: the path is the gateway
  // envelope's own png field (carried on the action result
  // as r.png), never a path reconstructed here.
  function finishAssembleImage(r) {
    if (!r || !r.ok || typeof r.png !== "string"
        || r.png === "") return
    root.runImagePath = r.png
    root.runImageName = r.png.split("/").pop()
    root.runImageError = false
    root.runImageNonce = root.runImageNonce + 1
    root.runFinished = true
  }

  // Host-initiated close (`shell hide`): flip visibility
  // without notifying the host back; it already knows.
  function close() {
    closingFromHost = true
    window.visible = false
    closingFromHost = false
  }

  // User-initiated close (window chrome / Esc): tell the shell
  // so its open-state map stays consistent.
  function requestClose() {
    if (shell && typeof shell.hide === "function")
      shell.hide("somacomarchy.forma")
    else window.visible = false
  }

  function applySettings() {
    if (settingsLoaded || !probe.settings) return
    settingsLoaded = true
    serverPort = probe.cfgServerPort
    serverWorkers = probe.cfgServerWorkers
    strictDefault = probe.cfgStrict
    renderSize = probe.cfgRenderSize
    autoStartServer = probe.cfgAutoStart
    expanded = probe.expanded
    chatMaxTokens = probe.cfgChatMaxTokens
    chatHistoryDepth = probe.cfgChatHistoryDepth
    previewAutoOpen = probe.cfgPreviewAutoOpen
    activeTab = probe.cfgActiveTab
    runsDir = probe.outputRoot
  }

  function saveSetting(key, value) {
    stateProcess.command = [statePath, "set", key, String(value)]
    stateProcess.running = true
  }

  function showResult(text, isError) {
    root.notice = text
    root.noticeIsError = isError
  }

  function parseJson(text) {
    try {
      return JSON.parse(String(text || ""))
    } catch (e) {
      return null
    }
  }

  function install() {
    if (installProcess.running) return
    installProcess.command = [root.installPath]
    showResult("installing forma at the pinned commit — the first cargo build takes minutes; progress is in the plugin's install log surface (stderr), the result lands here", false)
    installProcess.running = true
  }

  function ctl(verb) {
    if (ctlProcess.running) return
    ctlProcess.command = [ctlPath, verb]
    ctlProcess.running = true
  }

  // ---- tabs (SOM-DOC-11039) --------------------------------

  function setTab(name) {
    if (root.activeTab === name) return
    root.activeTab = name
    root.saveSetting("activeTab", name)
    if (name === "docs" && root.docName === "")
      root.loadDoc("README.md")
  }

  // ---- plugin update (SOM-DOC-11016, State tab) ------------
  // This updates the PANEL from its repo. The forma ENGINE's
  // install/refresh is root.install() on the Server tab —
  // the two are labeled separately everywhere they appear.

  function checkUpdate() {
    if (updateCheckProcess.running) return
    root.updateCheckDetail = ""
    updateCheckProcess.running = true
  }

  function applyUpdate() {
    if (updateProcess.running) return
    if (!root.updateCheck || root.updateCheck.state !== "available")
      return
    root.updateVerdict = ""
    updateProcess.running = true
  }

  // Gloss-first readout of a typed update state (contract §4).
  function updateGloss(state, reason, current, upstream) {
    if (state === "current")
      return "Up to date (" + current + ")"
    if (state === "available")
      return "Update available: " + current + " → " + upstream
    if (state === "ahead")
      return "This build (" + current + ") is ahead of the published "
        + upstream + " — nothing to install"
    if (state === "unknown")
      return "Could not check — " + root.updateUnknownReason(reason)
    return "Not checked yet — Check reads the repo's manifest and says which of current / available / ahead / unknown this panel is."
  }

  // The reason an unreadable check carries: the verb's own
  // reason when it produced one; when it produced nothing
  // readable at all, its stderr tail rides along — the
  // failure's evidence on the surface, not a bare generic.
  function updateUnknownReason(reason) {
    var base = reason || "no reason given"
    if (base === "the check verb returned no readable result"
        && root.updateCheckDetail !== "")
      return base + " (the verb's stderr: "
        + root.updateCheckDetail + ")"
    return base
  }

  function updateReadout() {
    if (root.updateCheck) {
      var c = root.updateCheck.components
        && root.updateCheck.components[0]
      return root.updateGloss(root.updateCheck.state,
        c ? c.reason : null,
        c && c.current ? String(c.current.version || "?") : "?",
        c && c.upstream ? String(c.upstream.version || "?") : "?")
    }
    // No fresh check this session: read the state the check
    // verb persisted (it survives restarts), without inventing
    // the versions it did not store.
    var cached = probe.cfgUpdateState
    if (cached === "current")
      return "Up to date (" + probe.pluginVersion
        + ") — the last check this panel ran"
    if (cached === "available")
      return "Update available — the last check this panel ran said so; Check again for the versions"
    if (cached === "ahead")
      return "This build (" + probe.pluginVersion
        + ") is ahead of the published one — nothing to install"
    if (cached === "unknown")
      return "Could not check — "
        + (probe.cfgUpdateReason || "no reason was kept")
    return root.updateGloss("unchecked", null, probe.pluginVersion, "?")
  }

  // The State tab's verdict line — ONE channel, with
  // precedence, so the surface can never contradict
  // itself (founder's box, 2026-12-03: a failed check
  // read "Could not check" on the identity line while
  // the verdict line below it still showed the persisted
  // "verdict: already current" from an earlier apply —
  // two unconnected channels rendered as one truth).
  // A check run this session outranks the persisted
  // apply verdict: when it could not run, the line says
  // exactly that and no currency is claimed; when it
  // read, the line is the apply verdict if one followed,
  // else the check's own gloss. The persisted verdict
  // (probe.cfgLastVerdict) shows only before any check
  // this session — it is a past act's record, labeled by
  // the readout above it as the last check this panel ran.
  function verdictLine() {
    if (root.updateCheck) {
      var c = root.updateCheck.components
        && root.updateCheck.components[0]
      if (root.updateCheck.state === "unknown")
        return "verdict: the update check could not run — "
          + root.updateUnknownReason(c ? c.reason : null)
      if (root.updateVerdict !== "")
        return root.updateVerdict
      return "check — " + root.updateReadout()
    }
    if (root.updateVerdict !== "")
      return root.updateVerdict
    return probe.cfgLastVerdict
  }

  // ---- docs seat (SOM-DOC-11039, DC1–DC4) -------------------

  function loadDoc(name) {
    root.docSeq = root.docSeq + 1
    root.docName = name
    root.docText = ""
    if (docProcess.running) {
      // A read is in flight: its records are already
      // refused (the seq just moved), and the wanted
      // read starts the moment it ends. The panel never
      // kill-and-restarts the process in one breath —
      // a running=false -> true toggle can drop the
      // start on a Process implementation that clears
      // its running flag only when the kill lands.
      root.docPending = name
    } else {
      root.docPending = ""
      root.startDoc()
    }
  }

  function startDoc() {
    root.docSettled = false
    docProcess.command = [docPath, root.docName,
                          String(root.docSeq)]
    docProcess.running = true
  }

  // One streamed record from bin/forma-doc. Records from
  // any read but the current one (seq mismatch) are
  // refused — a killed read's late lines never land in
  // the newly selected document.
  function onDocEvent(line) {
    var ev = root.parseJson(line)
    if (!ev || ev.seq !== root.docSeq) return
    if (ev.event === "chunk") {
      root.docText = root.docText + String(ev.text || "")
    } else if (ev.event === "error") {
      root.docText = String(ev.reason
        || (root.docName + " could not be read from the installed tree"))
      root.docSettled = true
    } else if (ev.event === "done") {
      if (Number(ev.bytes || 0) === 0)
        root.docText = root.docName
          + " is empty in the installed tree — there is nothing to read."
      root.docSettled = true
    }
  }

  function fmtBytes(v) {
    if (v === null || v === undefined) return "—"
    var n = Number(v)
    if (n < 1024) return n + " B"
    if (n < 1024 * 1024) return (n / 1024).toFixed(1) + " KB"
    return (n / (1024 * 1024)).toFixed(1) + " MB"
  }

  function runForma(sub, kernelLane) {
    if (runProcess.running) return
    var script = scriptField.text
    if (script.trim() === "") {
      showResult("the script is empty — write a Forma-Pipe script (or keep the flange sample) and run again", true)
      return
    }
    root.runSummary = ""
    root.runFinished = false
    root.runImagePath = ""
    root.runImageName = ""
    root.runImageError = false
    root.runScriptSnapshot = script
    root.lastRunDir = ""
    var cmd = [runPath, sub]
    if (kernelLane) cmd.push("--kernel")
    cmd.push("--script", script)
    runProcess.command = cmd
    runProcess.running = true
  }

  // The SEE wiring (founder, 2026-12-03 ~04:33 PT — "how do
  // i interact — and see"): upstream's loop is script →
  // render → LOOK, and until v0.4.5 a render landed as a file
  // in runs/ that this panel never showed. The image a run
  // produced is read from the envelope's own render/draw
  // field — the path forma-run named in its result — never a
  // path reconstructed here from the runs dir or the stamp.
  // The nonce bump makes every run's Image source unique, so
  // the QML image cache cannot answer this run with an
  // earlier model's picture; cache: false on the Image is the
  // second lock on the same door.
  function finishRunImage(r) {
    var img = ""
    if (r && r.ok) {
      if (typeof r.render === "string" && r.render !== "")
        img = r.render
      else if (typeof r.draw === "string" && r.draw !== "")
        img = r.draw
    }
    root.runImagePath = img
    root.runImageName = img !== "" ? img.split("/").pop() : ""
    root.runImageError = false
    root.runImageNonce = root.runImageNonce + 1
    root.runFinished = true
    root.lastRunDir = (r && typeof r.runsDir === "string")
      ? r.runsDir : ""
  }

  // Open the runs folder in the box's file manager: the
  // last run's folder when a run has completed, else the
  // runs folder the probe resolved. Always the output
  // root — the state dir is plumbing, never the target.
  function openRunsFolder() {
    var dir = root.lastRunDir !== "" ? root.lastRunDir
      : probe.outputRoot
    if (dir === "" || openFolderProcess.running) return
    openFolderProcess.command = ["xdg-open", dir]
    openFolderProcess.running = true
  }

  // The preview verdict for one run envelope: the head line
  // (what ran, whether it held, how long), then the measured
  // line from the envelope's own measures — bin/forma-run's
  // top-level measures field, or the kernel block's forma
  // measures when a kernel run carried them there — then the
  // kernel agreement and a Blender assembly's own counts
  // when the envelope carries them (the tie-in's shape:
  // meshes/verts/faces at the top level). Nothing is read
  // from the raw stdout tail and nothing is invented: a run
  // whose envelope carries no measures shows its head line
  // and its artifacts, and says no more than it knows.
  function previewVerdictFor(r) {
    if (!r) return "the run returned no readable result"
    if (!r.ok)
      return "FAILED — " + String(r.error || "forma run failed")
    var lines = ["ok — forma " + String(r.subcommand || "run")
      + " in " + String(r.ms || 0) + " ms"]
    var m = null
    if (r.measures && typeof r.measures === "object")
      m = r.measures
    else if (r.kernel && r.kernel.forma
        && typeof r.kernel.forma === "object")
      m = r.kernel.forma
    if (m && m.volume !== undefined && m.volume !== null) {
      lines.push("volume " + String(m.volume)
        + " · watertight "
        + (m.watertight === true ? "yes"
          : m.watertight === false ? "no" : "—")
        + " · " + String(m.verts !== undefined && m.verts !== null
          ? m.verts : "—") + " verts / "
        + String(m.faces !== undefined && m.faces !== null
          ? m.faces : "—") + " faces")
    }
    if (r.kernel && r.kernel.status === "compared")
      lines.push("kernel lane: " + String(r.kernel.verdict || "")
        + " (Δvolume " + String((r.kernel.delta || {}).volume)
        + ")")
    if (typeof r.meshes === "number")
      lines.push("Blender assembly: " + String(r.meshes)
        + " meshes · " + String(r.verts) + " verts / "
        + String(r.faces) + " faces")
    return lines.join("\n")
  }

  // Build the preview state from a finished run's envelope
  // and, when the auto-open setting is on, open the window.
  // Called ONLY from runProcess's terminal branches — a run
  // the operator triggered from this panel — so probe and
  // check refreshes can never pop the window. A failed or
  // unreadable run still builds its state (verdict + the
  // named no-image state): the window shows what the run
  // was, never a blank frame.
  function finishRunPreview(r) {
    var img = ""
    if (r && r.ok) {
      if (typeof r.render === "string" && r.render !== "")
        img = r.render
      else if (typeof r.draw === "string" && r.draw !== "")
        img = r.draw
      else if (typeof r.png === "string" && r.png !== "")
        img = r.png
    }
    root.previewImagePath = img
    root.previewImageName = img !== "" ? img.split("/").pop() : ""
    root.previewImageError = false
    root.previewNonce = root.previewNonce + 1
    root.previewTitle = r
      ? "forma " + String(r.subcommand || "run") + " — "
        + (r.ok ? "ok" : "FAILED")
      : "forma run — no readable result"
    root.previewVerdict = root.previewVerdictFor(r)
    root.previewScript = root.runScriptSnapshot
    var arts = []
    var dir = ""
    var outs = (r && r.outputs) || []
    for (var i = 0; i < outs.length; i++) {
      var p = String(outs[i].path || "")
      if (p === "") continue
      arts.push(String(outs[i].kind || "out") + ": "
        + p.split("/").pop() + " (" + String(outs[i].bytes || 0)
        + " bytes)")
      if (dir === "") dir = p.substring(0, p.lastIndexOf("/"))
    }
    if (r && typeof r.receipt === "string" && r.receipt !== "") {
      arts.push("receipt: " + r.receipt.split("/").pop())
      if (dir === "")
        dir = r.receipt.substring(0, r.receipt.lastIndexOf("/"))
    }
    if (dir === "" && img !== "")
      dir = img.substring(0, img.lastIndexOf("/"))
    root.previewArtifacts = arts.join("\n")
    root.previewRunsDir = dir
    root.previewHasRun = true
    if (root.previewAutoOpen)
      root.openPreviewWindow()
  }

  function openPreviewWindow() {
    root.previewOpen = true
    previewWindow.visible = true
  }

  function closePreview() {
    root.previewOpen = false
    previewWindow.visible = false
  }

  // The demand path: the Preview press beside the SEE block
  // opens the window for the latest finished run, whatever
  // the auto-open setting says.
  function openPreview() {
    if (root.previewHasRun)
      root.openPreviewWindow()
  }

  // The kernel lane's comparison lines for the run output:
  // both lanes' measured receipts + the agreement verdict,
  // or the lane's status with its reason (refused / skipped /
  // unavailable / failed / unmeasured) — never silence.
  function kernelLines(k) {
    if (!k) return []
    if (k.status !== "compared")
      return ["kernel lane " + String(k.status || "unknown")
        + (k.reason ? ": " + String(k.reason) : "")]
    var kl = k.kernel_lane || {}
    var fm = k.forma || {}
    var d = k.delta || {}
    var lines = [
      "— kernel lane (OpenGeometry " + String(kl.crate_version || "?")
        + " @ " + String(kl.pin || "").substring(0, 7) + ") —",
      "kernel: volume " + String(kl.volume)
        + ", valid " + String(kl.valid)
        + ", closed " + String(kl.closed)
        + ", " + String(kl.faces || 0) + " faces (tessellation)",
      "forma:  volume " + String(fm.volume)
        + ", watertight " + String(fm.watertight)
        + ", " + String(fm.faces || 0) + " faces",
      "agreement: Δvolume " + String(d.volume)
        + ", Δbbox " + String(d.bbox_max_abs)
        + " — " + String(k.verdict || "")]
    var probs = k.problems || []
    for (var j = 0; j < probs.length; j++)
      lines.push("  diverged: " + String(probs[j]))
    return lines
  }

  Probe {
    id: probe
    intervalSec: 20
    onStatusChanged: {
      root.applySettings()
      // The probe's cadence is the meter's standing
      // refresh: receipts and runs move the context
      // between asks, and the price follows.
      root.scheduleEstimate()
    }
  }

  Process {
    id: installProcess
    running: false
    stdout: StdioCollector {
      waitForEnd: true
      onStreamFinished: function (text) {
        var r = root.parseJson(text)
        if (r && r.ok) {
          root.showResult("installed: " + String(r.version || "forma")
            + " at pin " + String(r.pin || "").substring(0, 7), false)
        } else {
          root.showResult("install failed: "
            + String(r && r.error ? r.error : "no readable result"), true)
        }
        probe.refresh()
      }
    }
  }

  Process {
    id: ctlProcess
    running: false
    stdout: StdioCollector {
      waitForEnd: true
      onStreamFinished: function (text) {
        var r = root.parseJson(text)
        if (r && r.ok === false) {
          root.showResult("server control failed: "
            + String(r.error || "no detail"), true)
        }
        probe.refresh()
      }
    }
  }

  Process {
    id: runProcess
    running: false
    stdout: StdioCollector {
      waitForEnd: true
      onStreamFinished: function (text) {
        var r = root.parseJson(text)
        if (!r) {
          root.runSummary = "the run returned no readable result"
          root.finishRunImage(null)
          root.finishRunPreview(null)
          root.loadHistory()
          return
        }
        if (!r.ok) {
          root.runSummary = "FAILED — " + String(r.error || "forma run failed")
            + (r.stderr ? "\n" + String(r.stderr) : "")
          root.finishRunImage(r)
          root.finishRunPreview(r)
          root.loadHistory()
          return
        }
        var lines = ["ok — forma " + String(r.subcommand || "")
          + " in " + String(r.ms || 0) + " ms"]
        var outs = r.outputs || []
        for (var i = 0; i < outs.length; i++) {
          lines.push(String(outs[i].kind || "out") + ": "
            + String(outs[i].path || "") + " (" + String(outs[i].bytes || 0) + " bytes)")
        }
        if (r.stdout && String(r.stdout).trim() !== "")
          lines.push("— output —\n" + String(r.stdout).trim())
        var klines = root.kernelLines(r.kernel)
        for (var n = 0; n < klines.length; n++)
          lines.push(klines[n])
        root.runSummary = lines.join("\n")
        root.finishRunImage(r)
        root.finishRunPreview(r)
        root.loadHistory()
      }
    }
  }

  // The preview window's Open runs folder press: the OS
  // file browser on the run's own folder (the artifacts'
  // directory, read from the envelope's paths — never a
  // reconstructed runs/ path). Fire-and-forget by design.
  Process {
    id: openFolderProcess
    running: false
  }

  Process {
    id: historyProcess
    running: false
    stdout: StdioCollector {
      waitForEnd: true
      onStreamFinished: function (text) {
        var r = root.parseJson(text)
        if (r && r.runs) root.runHistory = r.runs
      }
    }
  }

  Process {
    id: stateProcess
    running: false
    stdout: StdioCollector {
      waitForEnd: true
      onStreamFinished: probe.refresh()
    }
  }

  Process {
    id: chatAskProcess
    running: false
    stdout: SplitParser {
      onRead: function (line) { root.onChatEvent(line) }
    }
    onRunningChanged: {
      // A process that ends without a done/error event must
      // not leave a forever-pending slot.
      if (!running && root.pendingChat && !root.pendingChat.failed
          && root.liveChatReply === "") {
        root.liveChatReply = "the ask ended without an answer — see the Tessera panel's serve log"
        root.pendingChat.failed = true
      }
    }
  }

  Process {
    id: chatThreadProcess
    running: false
    stdout: StdioCollector {
      waitForEnd: true
      onStreamFinished: function (text) {
        var r = root.parseJson(text)
        if (r && r.records) {
          root.chatThread = r.records
          root.chatImageNonce = root.chatImageNonce + 1
        }
      }
    }
  }

  // The token meter's verb (v0.5.6): forma-chat estimate
  // prices the next ask without sending it. The output is
  // ONE small JSON object — a waitForEnd collector is
  // safe here (unlike the streamed docs read).
  Process {
    id: estimateProcess
    running: false
    stdout: StdioCollector {
      waitForEnd: true
      onStreamFinished: function (text) {
        root.onEstimateResult(text)
      }
    }
  }

  // The meter's debounce: a draft changes per keystroke;
  // the estimate is cheap but not free, so edits coalesce
  // into one reprice per pause.
  Timer {
    id: chatEstimateTimer
    interval: 350
    repeat: false
    onTriggered: root.refreshEstimate()
  }

  // One process for the proposal taps (apply-script, run,
  // assemble): an apply result carries the script payload,
  // which lands in the editor HERE — the panel owns the
  // editor, the verb only validated and recorded the tap. A
  // run or assembly result's receipt is already in the
  // thread as a system note; reloading shows it. An
  // assembly's render also joins the Script tab's SEE block.
  Process {
    id: chatActionProcess
    running: false
    stdout: StdioCollector {
      waitForEnd: true
      onStreamFinished: function (text) {
        var r = root.parseJson(text)
        if (r && r.ok && typeof r.script === "string") {
          if (r.mode === "append")
            scriptField.text = scriptField.text + "\n" + r.script
          else
            scriptField.text = r.script
          root.showResult("script applied to the editor — not run; Eval is a separate tap", false)
        } else if (r && r.ok === false && r.reason) {
          root.showResult(String(r.reason), true)
        }
        if (r && r.ok && r.action === "assemble")
          root.finishAssembleImage(r)
        loadThread()
        probe.refresh()
      }
    }
  }

  Process {
    id: updateCheckProcess
    running: false
    command: [root.updateCheckPath]
    stdout: StdioCollector {
      waitForEnd: true
      onStreamFinished: function (text) {
        var r = root.parseJson(text)
        if (r && r.state) root.updateCheck = r
        else root.updateCheck = { state: "unknown",
          components: [{ reason: "the check verb returned no readable result" }] }
      }
    }
    stderr: StdioCollector {
      waitForEnd: true
      onStreamFinished: function (text) {
        var t = String(text || "").trim()
        if (t !== "")
          root.updateCheckDetail = t.split("\n").pop()
      }
    }
  }

  Process {
    id: updateProcess
    running: false
    command: [root.updatePath]
    stdout: StdioCollector {
      waitForEnd: true
      onStreamFinished: function (text) {
        // The verdict is the apply verb's last line (contract).
        var lines = String(text || "").trim().split("\n")
        for (var i = lines.length - 1; i >= 0; i--) {
          if (lines[i].indexOf("verdict:") === 0) {
            root.updateVerdict = lines[i]
            break
          }
        }
        if (root.updateVerdict === "")
          root.updateVerdict = "verdict: the update returned no verdict line"
        root.updateCheck = null
        probe.refresh()
      }
    }
  }

  Process {
    id: docProcess
    running: false
    stdout: SplitParser {
      onRead: function (line) { root.onDocEvent(line) }
    }
    onRunningChanged: {
      if (running) return
      if (root.docPending !== "") {
        // The wanted read starts now that the abandoned
        // one has actually ended (see loadDoc).
        root.docPending = ""
        root.startDoc()
      } else if (!root.docSettled && root.docName !== "") {
        // A stream that ends without its done/error
        // record (the verb died mid-read) is named in
        // the tab — the chat ask's never-silent
        // discipline, DC side.
        root.docText = root.docName
          + " could not be read from the installed tree"
          + " — the read ended before it completed."
      }
    }
  }

  // The run preview window (panel-details item 1): the
  // panel's OWN window, not a tab swap — it opens over the
  // operator's place and closing it returns there. It shows
  // the finished run as finishRunPreview built it: the
  // render large, the verdict line, the script that made
  // it, the artifact names, and the two acts (Open runs
  // folder, Close). A run with no image shows the named
  // empty state beside its verdict — never a blank frame.
  FloatingWindow {
    id: previewWindow
    objectName: "previewWindow"
    title: "Forma — run preview"
    color: Color.popups.background
    implicitWidth: Math.min(760,
      Screen.width > 0 ? Screen.width - 40 : 760)
    implicitHeight: Math.min(880,
      Screen.height > 0 ? Screen.height - 60 : 880)
    visible: false

    onVisibleChanged: {
      if (!visible) root.previewOpen = false
    }

    Rectangle {
      anchors.fill: parent
      color: Color.popups.background
      radius: Style.cornerRadius
      focus: true
      Keys.onEscapePressed: root.closePreview()

      Flickable {
        anchors.fill: parent
        anchors.margins: Style.space(16)
        contentWidth: width
        contentHeight: previewCol.implicitHeight
        clip: true
        interactive: contentHeight > height
        ScrollBar.vertical: ScrollBar { policy: ScrollBar.AsNeeded }

        ColumnLayout {
          id: previewCol
          width: parent.width
          spacing: Style.space(10)

          RowLayout {
            Layout.fillWidth: true
            spacing: 8

            HexMark {
              active: false
              Layout.alignment: Qt.AlignVCenter
            }

            Text {
              Layout.fillWidth: true
              text: root.previewTitle
              color: Color.foreground
              font.pixelSize: Style.font.title || Style.font.body
              font.bold: true
              wrapMode: Text.Wrap
            }
          }

          Rectangle {
            Layout.fillWidth: true
            Layout.preferredHeight: 420
            visible: root.previewImagePath !== ""
              && !root.previewImageError
            color: "#0b0e0d"
            radius: Style.cornerRadius
            border.color: Qt.darker(Color.foreground, 1.8)

            Image {
              id: previewImage
              objectName: "previewImage"
              anchors.fill: parent
              anchors.margins: 8
              source: root.previewImagePath !== ""
                ? "file://" + root.previewImagePath
                  + "?run=" + root.previewNonce
                : ""
              fillMode: Image.PreserveAspectFit
              cache: false
              asynchronous: true
              onStatusChanged: {
                if (status === Image.Error)
                  root.previewImageError = true
              }
            }
          }

          Text {
            objectName: "previewEmpty"
            Layout.fillWidth: true
            visible: root.previewImagePath === ""
              || root.previewImageError
            text: root.previewImageError
              ? "this run's image did not load in the preview — the file is in the runs folder as "
                + root.previewImageName
              : "this run produced no image — the verdict and the artifacts are below"
            color: Qt.darker(Color.foreground, 1.5)
            font.pixelSize: Style.font.caption
            wrapMode: Text.Wrap
          }

          Text {
            objectName: "previewVerdict"
            Layout.fillWidth: true
            text: root.previewVerdict
            color: Color.foreground
            font.pixelSize: Style.font.body
            font.family: "monospace"
            wrapMode: Text.Wrap
          }

          Text {
            Layout.fillWidth: true
            text: "Script"
            color: Qt.darker(Color.foreground, 1.5)
            font.pixelSize: Style.font.caption
          }

          TextEdit {
            objectName: "previewScript"
            Layout.fillWidth: true
            text: root.previewScript
            readOnly: true
            selectByMouse: true
            color: Color.foreground
            font.pixelSize: Style.font.caption
            font.family: "monospace"
            wrapMode: TextEdit.Wrap
          }

          Text {
            objectName: "previewArtifacts"
            Layout.fillWidth: true
            visible: root.previewArtifacts !== ""
            text: root.previewArtifacts
            color: Qt.darker(Color.foreground, 1.5)
            font.pixelSize: Style.font.caption
            font.family: "monospace"
            wrapMode: Text.Wrap
          }

          RowLayout {
            Layout.fillWidth: true
            spacing: Style.space(8)

            Button {
              text: "Open runs folder"
              enabled: root.previewRunsDir !== ""
              onClicked: {
                openFolderProcess.command =
                  ["xdg-open", root.previewRunsDir]
                openFolderProcess.running = true
              }
            }

            Button {
              text: "Close"
              onClicked: root.closePreview()
            }
          }
        }
      }
    }
  }

  FloatingWindow {
    id: window
    title: "Forma"
    color: Color.popups.background
    implicitWidth: Math.min(root.expanded ? 860 : 620,
      Screen.width > 0 ? Screen.width - 40 : 620)
    implicitHeight: Math.min(root.expanded ? 940 : 720,
      Screen.height > 0 ? Screen.height - 60 : 720)
    visible: false

    onVisibleChanged: {
      if (!visible && !root.closingFromHost) root.requestClose()
    }

    Rectangle {
      anchors.fill: parent
      color: Color.popups.background
      radius: Style.cornerRadius
      focus: true
      Keys.onEscapePressed: root.requestClose()

      Flickable {
        id: flick
        anchors.fill: parent
        anchors.margins: Style.space(16)
        contentWidth: width
        contentHeight: panelCol.implicitHeight
        clip: true
        interactive: contentHeight > height
        ScrollBar.vertical: ScrollBar { policy: ScrollBar.AsNeeded }

        ColumnLayout {
          id: panelCol
          width: flick.width
          spacing: Style.space(10)

          RowLayout {
            Layout.fillWidth: true
            spacing: Style.space(8)

            // The Imbue hex mark: gold means live/active in
            // estate grammar — here, forma-server answering.
            Canvas {
              id: hexMark
              width: 22
              height: 22
              property bool live: probe.serverRunning
              onLiveChanged: requestPaint()
              onPaint: {
                var ctx = getContext("2d")
                ctx.reset()
                var w = width, h = height, cx = w / 2, cy = h / 2
                var r = Math.min(w, h) / 2 - 1
                ctx.beginPath()
                for (var i = 0; i < 6; i++) {
                  var a = Math.PI / 3 * i - Math.PI / 2
                  var x = cx + r * Math.cos(a), y = cy + r * Math.sin(a)
                  if (i === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y)
                }
                ctx.closePath()
                ctx.fillStyle = live ? "#C9A227"
                  : Qt.darker(Color.foreground, 1.8)
                ctx.fill()
              }
            }

            Text {
              text: "Forma"
              color: Color.foreground
              font.pixelSize: Style.font.title || Style.font.body
              font.bold: true
            }

            Text {
              Layout.fillWidth: true
              text: !probe.status ? "checking…"
                : probe.installInFlight
                  ? "installing since " + probe.installSince
                : probe.installFailed ? "install failed"
                : !probe.installed ? "not installed"
                : probe.version
                  + (probe.serverRunning ? "  ·  server :" + probe.serverPort : "  ·  server down")
              color: Qt.darker(Color.foreground, 1.5)
              font.pixelSize: Style.font.caption
            }

            Button {
              text: root.expanded ? "Shrink" : "Expand"
              onClicked: {
                root.expanded = !root.expanded
                root.saveSetting("expanded", root.expanded)
              }
            }

            Button {
              text: "Refresh"
              onClicked: probe.refresh()
            }
          }

          Text {
            Layout.fillWidth: true
            visible: root.notice !== ""
            text: root.notice
            color: root.noticeIsError ? "#c0392b" : Color.foreground
            font.pixelSize: Style.font.caption
            wrapMode: Text.Wrap
          }

          // Tab seats (SOM-DOC-11039): Server / Script / Chat /
          // State / Docs. The active tab persists through
          // bin/forma-state; the panel reopens as it was left.
          RowLayout {
            Layout.fillWidth: true
            spacing: Style.space(6)

            Repeater {
              model: [
                { tabId: "server", label: "Server" },
                { tabId: "script", label: "Script" },
                { tabId: "chat", label: "Chat" },
                { tabId: "state", label: "State" },
                { tabId: "docs", label: "Docs" }
              ]

              RowLayout {
                spacing: 4

                HexMark {
                  active: root.activeTab === modelData.tabId
                  Layout.alignment: Qt.AlignVCenter
                }

                Button {
                  text: modelData.label
                  highlighted: root.activeTab === modelData.tabId
                  onClicked: root.setTab(modelData.tabId)
                }
              }
            }

            Text {
              Layout.fillWidth: true
              text: "Server = the forma engine · State = this panel itself"
              color: Qt.darker(Color.foreground, 1.6)
              font.pixelSize: Style.font.caption
              wrapMode: Text.Wrap
            }
          }

          // Installing: the state is DATA (bin/forma-install's
          // marker in the state dir, read by the probe), not
          // this instance's memory — a panel reopened
          // mid-install lands here from the marker, whoever
          // started the build.
          GroupBox {
            Layout.fillWidth: true
            title: "Forma is installing"
            label: SectionLabel { text: "Forma is installing" }
            background: Rectangle { color: "#12181d"; radius: Style.cornerRadius; border.color: "#2a3238"; border.width: 1 }
            visible: root.activeTab === "server"
              && probe.status !== null && probe.installInFlight

            ColumnLayout {
              anchors.fill: parent
              spacing: Style.space(8)

              Text {
                Layout.fillWidth: true
                text: "Installing forma at the pinned commit since "
                  + probe.installSince + " — the cargo build takes "
                  + "minutes. The state is the install marker in the "
                  + "plugin's state dir, so it survives this panel "
                  + "closing; reopen and it still reads installing "
                  + "until the receipt lands or the act fails."
                color: Color.foreground
                font.pixelSize: Style.font.body
                wrapMode: Text.Wrap
              }
            }
          }

          // Failed: the failure record the install verb
          // persisted (its error line verbatim), with the
          // retry in the operator's hand.
          GroupBox {
            Layout.fillWidth: true
            title: "Forma install failed"
            label: SectionLabel { text: "Forma install failed" }
            background: Rectangle { color: "#12181d"; radius: Style.cornerRadius; border.color: "#2a3238"; border.width: 1 }
            visible: root.activeTab === "server"
              && probe.status !== null && probe.installFailed

            ColumnLayout {
              anchors.fill: parent
              spacing: Style.space(8)

              Text {
                Layout.fillWidth: true
                text: "The last install act failed"
                  + (probe.installSince ? " at " + probe.installSince : "")
                  + ": " + probe.installError
                color: Color.foreground
                font.pixelSize: Style.font.body
                wrapMode: Text.Wrap
              }

              Button {
                text: installProcess.running ? "Installing…" : "Install forma"
                enabled: !installProcess.running
                onClicked: root.install()
              }
            }
          }

          // Not installed: say what Install does, plainly.
          GroupBox {
            Layout.fillWidth: true
            title: "Forma is not installed"
            label: SectionLabel { text: "Forma is not installed" }
            background: Rectangle { color: "#12181d"; radius: Style.cornerRadius; border.color: "#2a3238"; border.width: 1 }
            visible: root.activeTab === "server"
              && probe.status !== null && !probe.installed
              && !probe.installInFlight && !probe.installFailed

            ColumnLayout {
              anchors.fill: parent
              spacing: Style.space(8)

              Text {
                Layout.fillWidth: true
                text: "Install clones wrong-nebula/forma at the pinned commit ("
                  + "ead121e) into this plugin's state dir and builds it with "
                  + "cargo (forma, forma-mcp, forma-server). Nothing is "
                  + "installed system-wide, and no CUDA toolkit or driver is "
                  + "touched — forma is a zero-GPU engine. The first build "
                  + "takes minutes."
                color: Color.foreground
                font.pixelSize: Style.font.body
                wrapMode: Text.Wrap
              }

              Button {
                text: installProcess.running ? "Installing…" : "Install forma"
                enabled: !installProcess.running
                onClicked: root.install()
              }
            }
          }

          // Installed but the checkout moved off the pin.
          GroupBox {
            Layout.fillWidth: true
            title: "Install is off the pin"
            label: SectionLabel { text: "Install is off the pin" }
            background: Rectangle { color: "#12181d"; radius: Style.cornerRadius; border.color: "#2a3238"; border.width: 1 }
            visible: root.activeTab === "server"
              && probe.installed && !probe.pinCurrent

            ColumnLayout {
              anchors.fill: parent
              spacing: Style.space(8)

              Text {
                Layout.fillWidth: true
                text: "The installed forma reports pin " + probe.pinShort
                  + ", but this plugin's pin is ead121e. Refresh re-checks "
                  + "out the pinned commit and rebuilds."
                color: Color.foreground
                font.pixelSize: Style.font.body
                wrapMode: Text.Wrap
              }

              Button {
                text: installProcess.running ? "Refreshing…" : "Refresh install"
                enabled: !installProcess.running
                onClicked: root.install()
              }
            }
          }

          GroupBox {
            Layout.fillWidth: true
            title: "Status"
            label: SectionLabel { text: "Status" }
            background: Rectangle { color: "#12181d"; radius: Style.cornerRadius; border.color: "#2a3238"; border.width: 1 }
            visible: root.activeTab === "server" && probe.installed

            ColumnLayout {
              anchors.fill: parent
              spacing: Style.space(4)

              Text {
                Layout.fillWidth: true
                text: "Engine: " + probe.version + "  ·  pin " + probe.pinShort
                  + (probe.pinCurrent ? " (current)" : " (STALE)")
                  + (probe.builtAt ? "  ·  built " + probe.builtAt.substring(0, 10) : "")
                color: Color.foreground
                font.pixelSize: Style.font.body
                wrapMode: Text.Wrap
              }

              Text {
                id: engineCredit
                objectName: "engineCredit"
                Layout.fillWidth: true
                text: "The Forma geometry engine is by WrongNebula (@WrongNebula), github.com/wrong-nebula/forma, MIT. This panel is a Somacomarchy wrap around his engine: install, receipts, chat, and lanes are the wrap; the geometry is his."
                color: Color.foreground
                font.pixelSize: Style.font.body
                font.bold: true
                wrapMode: Text.Wrap
              }

              Text {
                Layout.fillWidth: true
                text: "Binaries: " + probe.binDir
                  + " (forma, forma-mcp for agent clients, forma-server)"
                color: Qt.darker(Color.foreground, 1.5)
                font.pixelSize: Style.font.caption
                wrapMode: Text.Wrap
              }

              Text {
                Layout.fillWidth: true
                text: probe.serverRunning
                  ? "Server: running on 127.0.0.1:" + probe.serverPort
                    + (probe.serverHealth
                      ? "  ·  health ok, forma-server "
                        + String(probe.serverHealth.version || "?")
                        + ", " + String(probe.serverHealth.workers || "?")
                        + " workers"
                      : "")
                  : "Server: not running (the CLI and MCP server work without it)"
                color: Color.foreground
                font.pixelSize: Style.font.body
                wrapMode: Text.Wrap
              }
            }
          }

          GroupBox {
            Layout.fillWidth: true
            title: "GPU / CUDA (status only)"
            label: SectionLabel { text: "GPU / CUDA (status only)" }
            background: Rectangle { color: "#12181d"; radius: Style.cornerRadius; border.color: "#2a3238"; border.width: 1 }
            visible: root.activeTab === "server"

            ColumnLayout {
              anchors.fill: parent
              spacing: Style.space(4)

              Text {
                Layout.fillWidth: true
                text: probe.nvidiaSmi
                  ? "GPU: " + (probe.gpuName || "NVIDIA GPU")
                    + (probe.gpuDriver ? "  ·  driver " + probe.gpuDriver : "")
                  : "GPU: no NVIDIA GPU answered (nvidia-smi absent or no device)"
                color: Color.foreground
                font.pixelSize: Style.font.body
                wrapMode: Text.Wrap
              }

              Text {
                Layout.fillWidth: true
                text: "CUDA toolkit (nvcc): " + (probe.cudaToolkit ? "present" : "not on PATH")
                  + "  ·  Tessera lane: " + (probe.tesseraPresent
                    ? "present (CUDA on this box is the Tessera lane's)"
                    : "not detected")
                color: Color.foreground
                font.pixelSize: Style.font.body
                wrapMode: Text.Wrap
              }

              Text {
                Layout.fillWidth: true
                text: "Forma needs no GPU and no CUDA: its studio renderer is "
                  + "zero-GPU by design and every forma binary is CPU. This "
                  + "block is a status read — the plugin installs no toolkit "
                  + "or driver, and if a future forma ever needs CUDA, the "
                  + "route is the Tessera lane (somacomarchy.tessera)."
                color: Qt.darker(Color.foreground, 1.5)
                font.pixelSize: Style.font.caption
                wrapMode: Text.Wrap
              }
            }
          }

          GroupBox {
            Layout.fillWidth: true
            title: "forma-server (HTTP worker)"
            label: SectionLabel { text: "forma-server (HTTP worker)" }
            background: Rectangle { color: "#12181d"; radius: Style.cornerRadius; border.color: "#2a3238"; border.width: 1 }
            visible: root.activeTab === "server"

            ColumnLayout {
              anchors.fill: parent
              spacing: Style.space(8)

              RowLayout {
                Layout.fillWidth: true
                spacing: Style.space(8)

                Button {
                  text: "Start server"
                  enabled: probe.installed && !probe.serverRunning && !ctlProcess.running
                  onClicked: root.ctl("start")
                }

                Button {
                  text: "Stop server"
                  enabled: probe.serverRunning && !ctlProcess.running
                  onClicked: root.ctl("stop")
                }

                Text {
                  Layout.fillWidth: true
                  text: "binds 127.0.0.1:" + root.serverPort + " only — "
                    + "GET /health, GET /spec, POST /v1/eval, POST /v1/process"
                  color: Qt.darker(Color.foreground, 1.5)
                  font.pixelSize: Style.font.caption
                  wrapMode: Text.Wrap
                }
              }

              Text {
                Layout.fillWidth: true
                text: "The server is forma's opt-in HTTP worker for agent "
                  + "pipelines. The CLI on the Script tab and the forma-mcp "
                  + "stdio server do not need it. Port and workers are "
                  + "Settings below and apply at the next start."
                color: Qt.darker(Color.foreground, 1.5)
                font.pixelSize: Style.font.caption
                wrapMode: Text.Wrap
              }

              Text {
                Layout.fillWidth: true
                text: "Engine vs panel: Install / Refresh above rebuilds "
                  + "the forma ENGINE at its pin. Updating this PANEL "
                  + "from its repo is a different act — it lives on the "
                  + "State tab, and neither act does the other's job."
                color: Qt.darker(Color.foreground, 1.5)
                font.pixelSize: Style.font.caption
                wrapMode: Text.Wrap
              }
            }
          }

          GroupBox {
            Layout.fillWidth: true
            title: "Run a script"
            label: SectionLabel { text: "Run a script" }
            background: Rectangle { color: "#12181d"; radius: Style.cornerRadius; border.color: "#2a3238"; border.width: 1 }
            visible: root.activeTab === "script"

            ColumnLayout {
              anchors.fill: parent
              spacing: Style.space(8)

              TextArea {
                id: scriptField
                Layout.fillWidth: true
                Layout.preferredHeight: 110
                // The script rides the chat context, so
                // editing it reprices the token meter too.
                onTextChanged: root.scheduleEstimate()
                text: "flange = box(4, 2, 0.4)\n  | cut(cyl(0.5, 1))\n  | cut(cyl(0.25, 1), at=[(-1.4,-0.5,0), (-1.4,0.5,0), (1.4,-0.5,0), (1.4,0.5,0)])"
                wrapMode: TextArea.Wrap
                color: Color.foreground
                font.pixelSize: Style.font.body
                font.family: "monospace"
                background: Rectangle {
                  color: Color.popups.background
                  radius: Style.cornerRadius
                  border.color: Qt.darker(Color.foreground, 1.8)
                }
              }

              RowLayout {
                Layout.fillWidth: true
                spacing: Style.space(8)

                Button {
                  text: runProcess.running ? "Running…" : "Eval (.glb)"
                  enabled: probe.installed && !runProcess.running
                  onClicked: root.runForma("eval")
                }

                Button {
                  text: "Render (.png)"
                  enabled: probe.installed && !runProcess.running
                  onClicked: root.runForma("render")
                }

                Button {
                  text: "Draw (.svg)"
                  enabled: probe.installed && !runProcess.running
                  onClicked: root.runForma("draw")
                }

                Button {
                  text: "Eval + Kernel lane"
                  enabled: probe.installed && !runProcess.running
                  onClicked: root.runForma("eval", true)
                }

                Text {
                  Layout.fillWidth: true
                  text: "runs are one-shot forma CLI calls; script + artifacts land in the runs folder — "
                    + (probe.outputRoot || "~/Forma/runs")
                    + " (the Runs folder setting on the Server tab)"
                  color: Qt.darker(Color.foreground, 1.5)
                  font.pixelSize: Style.font.caption
                  wrapMode: Text.Wrap
                }
              }

              TextEdit {
                Layout.fillWidth: true
                visible: root.runSummary !== ""
                font.family: "monospace"
                text: root.runSummary
                readOnly: true
                selectByMouse: true
                color: Color.foreground
                font.pixelSize: Style.font.caption
                wrapMode: TextEdit.Wrap
              }

              // Where this run went, on the panel's face:
              // the folder the completed run's envelope
              // named, and the act that opens it.
              RowLayout {
                Layout.fillWidth: true
                visible: root.runFinished && root.lastRunDir !== ""
                spacing: Style.space(8)

                Text {
                  Layout.fillWidth: true
                  text: "this run landed in: " + root.lastRunDir
                  color: Color.foreground
                  font.pixelSize: Style.font.caption
                  font.family: "monospace"
                  wrapMode: Text.Wrap
                }

                Button {
                  text: "Open runs folder"
                  onClicked: root.openRunsFolder()
                }
              }

              // The SEE block (v0.4.5): the current run's
              // render, inline under its receipt summary the
              // moment the run finishes — script → render →
              // LOOK, the loop upstream's interaction is built
              // on. A finished run with no image (an eval, a
              // failure) shows the empty state by name, never a
              // stale picture of an earlier model.
              ColumnLayout {
                objectName: "runImageBlock"
                Layout.fillWidth: true
                visible: root.runFinished
                spacing: Style.space(4)

                Rectangle {
                  Layout.fillWidth: true
                  Layout.preferredHeight: 320
                  visible: root.runImagePath !== ""
                    && !root.runImageError
                  color: "#0b0e0d"
                  radius: Style.cornerRadius
                  border.color: Qt.darker(Color.foreground, 1.8)

                  Image {
                    id: runImage
                    objectName: "runImage"
                    anchors.fill: parent
                    anchors.margins: 8
                    source: root.runImagePath !== ""
                      ? "file://" + root.runImagePath
                        + "?run=" + root.runImageNonce
                      : ""
                    fillMode: Image.PreserveAspectFit
                    cache: false
                    asynchronous: true
                    onStatusChanged: {
                      if (status === Image.Error)
                        root.runImageError = true
                    }
                  }
                }

                Text {
                  Layout.fillWidth: true
                  visible: root.runImagePath !== ""
                    && !root.runImageError
                  text: root.runImageName
                  color: Qt.darker(Color.foreground, 1.5)
                  font.pixelSize: Style.font.caption
                  font.family: "monospace"
                }

                Text {
                  objectName: "runImageEmpty"
                  Layout.fillWidth: true
                  visible: root.runImagePath === ""
                    || root.runImageError
                  text: root.runImageError
                    ? "this run's image did not load in the panel — the file is in the runs folder as "
                      + root.runImageName
                    : "no render for this run — press Render"
                  color: Qt.darker(Color.foreground, 1.5)
                  font.pixelSize: Style.font.caption
                  wrapMode: Text.Wrap
                }

                RowLayout {
                  Layout.fillWidth: true
                  spacing: Style.space(8)

                  Button {
                    objectName: "previewOpenButton"
                    text: "Preview"
                    onClicked: root.openPreview()
                  }

                  Text {
                    Layout.fillWidth: true
                    text: "opens the preview window for this run — the render large, its verdict, and the script that made it"
                    color: Qt.darker(Color.foreground, 1.5)
                    font.pixelSize: Style.font.caption
                    wrapMode: Text.Wrap
                  }
                }
              }
            }
          }

          // Previous runs (panel-details item 2): the runs
          // root's receipts as bin/forma-history reduces
          // them — time, verdict, the script behind a
          // Rerun press. Rerun is a NEW run of the stored
          // script; the listed run is never overwritten.
          GroupBox {
            Layout.fillWidth: true
            title: "Previous runs"
            label: SectionLabel { text: "Previous runs" }
            background: Rectangle { color: "#12181d"; radius: Style.cornerRadius; border.color: "#2a3238"; border.width: 1 }
            visible: root.activeTab === "script"

            ColumnLayout {
              anchors.fill: parent
              spacing: Style.space(6)

              RowLayout {
                Layout.fillWidth: true
                spacing: Style.space(8)

                Text {
                  Layout.fillWidth: true
                  text: "from the runs folder's receipts, newest first — Rerun executes the stored script as a new run; the run listed is never overwritten"
                  color: Qt.darker(Color.foreground, 1.5)
                  font.pixelSize: Style.font.caption
                  wrapMode: Text.Wrap
                }

                Button {
                  text: "Refresh"
                  onClicked: root.loadHistory()
                }
              }

              Text {
                objectName: "runHistoryEmpty"
                Layout.fillWidth: true
                visible: root.runHistory.length === 0
                text: "no previous runs yet — runs you make land here with their verdicts, and any of them can be run again"
                color: Qt.darker(Color.foreground, 1.5)
                font.pixelSize: Style.font.caption
                wrapMode: Text.Wrap
              }

              Repeater {
                model: root.runHistory

                RowLayout {
                  Layout.fillWidth: true
                  spacing: Style.space(8)

                  ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 2

                    Text {
                      Layout.fillWidth: true
                      text: String(modelData.at || "")
                        + "  ·  " + String(modelData.verdict || "")
                      color: Color.foreground
                      font.pixelSize: Style.font.caption
                      font.family: "monospace"
                      wrapMode: Text.Wrap
                    }

                    Text {
                      Layout.fillWidth: true
                      text: String(modelData.script || "")
                        .split("\n")[0]
                      color: Qt.darker(Color.foreground, 1.5)
                      font.pixelSize: Style.font.caption
                      font.family: "monospace"
                      elide: Text.ElideRight
                    }
                  }

                  Button {
                    text: "Rerun"
                    enabled: !runProcess.running
                      && typeof modelData.script === "string"
                      && modelData.script !== ""
                    onClicked: root.rerunRun(modelData)
                  }
                }
              }
            }
          }

          GroupBox {
            Layout.fillWidth: true
            title: "Chat — this surface, with the local model"
            label: SectionLabel { text: "Chat — this surface, with the local model" }
            background: Rectangle { color: "#12181d"; radius: Style.cornerRadius; border.color: "#2a3238"; border.width: 1 }
            visible: root.activeTab === "chat"

            ColumnLayout {
              anchors.fill: parent
              spacing: Style.space(8)

              Text {
                Layout.fillWidth: true
                text: "The native chat call on the forma surface (SOM-DOC-11018): every ask carries this panel's own state — the current script and the latest run receipts — so the model answers about THIS geometry, with its measured verdicts. Proposals in a reply are offers: applying a script, running a run, and assembling a geometry proposal are separate taps. A geometry proposal is a design card for the headless Blender lane; one carrying a script offers the Assemble tap — your tap runs it through the engine and the gateway, the ASSEMBLED receipt and the render land in this thread, and the model itself never executes anything."
                color: Qt.darker(Color.foreground, 1.5)
                font.pixelSize: Style.font.caption
                wrapMode: Text.Wrap
              }

              Text {
                Layout.fillWidth: true
                text: probe.tessera
                  ? (probe.tesseraServing
                    ? "Tessera lane: serving"
                      + (probe.tesseraModel
                        ? "  ·  model " + probe.tesseraModel : "")
                      + "  ·  talk check passed (one minimal "
                      + "exchange answered)"
                      + (probe.tesseraLogErrors > 0
                        ? "  ·  serve log warnings: "
                          + probe.tesseraLogErrors
                          + " recent error line"
                          + (probe.tesseraLogErrors === 1
                            ? "" : "s")
                          + (probe.tesseraLogLatest
                            ? ", latest: "
                              + probe.tesseraLogLatest : "")
                        : "")
                    : probe.tesseraUnreachable
                    ? "Tessera lane: model unreachable — "
                      + probe.tesseraReason
                      + (probe.tesseraLogLatest
                        ? ". Latest serve log error: "
                          + probe.tesseraLogLatest : "")
                      + ". Every send runs the talk check "
                      + "first and refuses while the model "
                      + "cannot be talked to; raise the lane "
                      + "from the Conversation panel's serve "
                      + "state."
                    : "Tessera lane: down — " + probe.tesseraReason
                      + ". Every send checks the lane first "
                      + "(GET /health, then one minimal talk "
                      + "exchange) and refuses while it is "
                      + "down; raise it from the Conversation "
                      + "panel's serve state.")
                  : "Tessera lane: not probed yet — every send checks it first (GET /health, then one minimal talk exchange) and refuses while the model cannot be talked to."
                color: probe.tesseraServing
                  ? Color.foreground : Qt.darker(Color.foreground, 1.5)
                font.pixelSize: Style.font.caption
                wrapMode: Text.Wrap
              }

              ListView {
                id: chatView
                Layout.fillWidth: true
                Layout.preferredHeight: root.expanded ? 380 : 260
                clip: true
                spacing: Style.space(8)
                model: root.chatModel
                onCountChanged: positionViewAtEnd()

                delegate: ColumnLayout {
                  width: ListView.view.width
                  spacing: Style.space(2)

                  // System note: a run's measured receipt, an
                  // applied marker — the thread's evidence.
                  Text {
                    Layout.fillWidth: true
                    visible: modelData.rowKind === "note"
                    text: "· " + String(modelData.text || "")
                    color: Qt.darker(Color.foreground, 1.3)
                    font.pixelSize: Style.font.caption
                    wrapMode: Text.Wrap
                  }

                  // An assembly note's render, inline
                  // (v0.5.0): the path is the gateway
                  // envelope's own png field, carried on the
                  // note record — never a runs/ path
                  // reconstructed here — under the SEE
                  // block's cache discipline (per-load nonce
                  // in the source, cache off). A render that
                  // cannot load falls back to naming the
                  // file, never to a stale picture.
                  ColumnLayout {
                    id: noteImg
                    Layout.fillWidth: true
                    visible: modelData.rowKind === "note"
                      && String(modelData.png || "") !== ""
                    spacing: Style.space(4)
                    property bool imgFailed: false

                    Rectangle {
                      Layout.fillWidth: true
                      Layout.preferredHeight: 240
                      visible: !noteImg.imgFailed
                      color: "#0b0e0d"
                      radius: Style.cornerRadius
                      border.color: Qt.darker(Color.foreground, 1.8)

                      Image {
                        anchors.fill: parent
                        anchors.margins: 8
                        source: String(modelData.png || "") !== ""
                          ? "file://" + String(modelData.png)
                            + "?run=" + root.chatImageNonce
                          : ""
                        fillMode: Image.PreserveAspectFit
                        cache: false
                        asynchronous: true
                        onStatusChanged: {
                          if (status === Image.Error)
                            noteImg.imgFailed = true
                        }
                      }
                    }

                    Text {
                      Layout.fillWidth: true
                      text: noteImg.imgFailed
                        ? "the assembly's render did not load in the panel — the file is "
                          + String(modelData.png || "")
                        : String(modelData.png || "").split("/").pop()
                      color: Qt.darker(Color.foreground, 1.5)
                      font.pixelSize: Style.font.caption
                      font.family: "monospace"
                      wrapMode: Text.Wrap
                    }
                  }

                  // Exchange: the person's words.
                  Text {
                    Layout.fillWidth: true
                    visible: modelData.rowKind === "exchange"
                    text: "you — " + String(modelData.prompt || "")
                    color: modelData.pending ? "#C9A227" : Color.accent
                    font.pixelSize: Style.font.body
                    wrapMode: Text.Wrap
                  }

                  // Exchange: the model's reply (or the live
                  // slot while it generates, or the honest
                  // error in the slot the reply would fill).
                  TextEdit {
                    Layout.fillWidth: true
                    visible: modelData.rowKind === "exchange"
                    text: modelData.pending && String(modelData.reply || "") === ""
                      ? "asking… " + root.chatElapsed + "s — generation is the slow part on CPU; the reply grows here as it streams"
                      : String(modelData.reply || "")
                    readOnly: true
                    selectByMouse: true
                    color: modelData.failed
                      ? "#c0392b"
                      : modelData.pending
                        ? Qt.darker(Color.foreground, 1.2)
                        : Color.foreground
                    font.pixelSize: Style.font.body
                    wrapMode: TextEdit.Wrap
                  }

                  // Proposal card: typed, labeled with its
                  // risk class, executed only by its tap.
                  Rectangle {
                    Layout.fillWidth: true
                    visible: modelData.rowKind === "proposal"
                    color: "transparent"
                    radius: Style.cornerRadius
                    border.width: 1
                    border.color: modelData.prop && modelData.prop.risk === "design"
                      ? "#7d6608" : Qt.darker(Color.foreground, 1.8)
                    implicitHeight: propCol.implicitHeight + 16

                    ColumnLayout {
                      id: propCol
                      anchors.fill: parent
                      anchors.margins: 8
                      spacing: Style.space(4)

                      Text {
                        Layout.fillWidth: true
                        text: modelData.prop
                          ? (modelData.prop.risk === "design"
                              ? "PROPOSAL · DESIGN — "
                              : modelData.prop.risk === "edit"
                                ? "PROPOSAL · EDIT — "
                                : "PROPOSAL · ACT — ")
                            + String(modelData.prop.label || modelData.prop.kind || "")
                          : ""
                        color: Color.foreground
                        font.pixelSize: Style.font.body
                        font.bold: true
                        wrapMode: Text.Wrap
                      }

                      Text {
                        Layout.fillWidth: true
                        visible: modelData.prop && modelData.prop.kind === "pipe-script"
                        text: modelData.prop
                          ? "a Forma-Pipe script for the editor (mode: "
                            + String(modelData.prop.mode || "replace")
                            + "). Applying puts it in the editor above — it does not run it."
                          : ""
                        color: Qt.darker(Color.foreground, 1.5)
                        font.pixelSize: Style.font.caption
                        wrapMode: Text.Wrap
                      }

                      Text {
                        Layout.fillWidth: true
                        visible: modelData.prop && modelData.prop.kind === "run"
                        text: modelData.prop
                          ? "runs bin/forma-run " + String(modelData.prop.subcommand || "")
                            + " on the editor's current script; the measured receipt lands in this thread."
                          : ""
                        color: Qt.darker(Color.foreground, 1.5)
                        font.pixelSize: Style.font.caption
                        wrapMode: Text.Wrap
                      }

                      Text {
                        Layout.fillWidth: true
                        visible: modelData.prop && modelData.prop.kind === "geometry"
                        text: modelData.prop
                          ? (typeof modelData.prop.script === "string"
                              && modelData.prop.script !== ""
                            ? String(modelData.prop.detail || "")
                              + "\nYour tap runs this proposal's script through bin/forma-run eval and the derived GLB through the Blender gateway (bin/forma-blender): the engine receipt and Blender's ASSEMBLED counts land in this thread, with the render."
                            : String(modelData.prop.detail || "")
                              + "\nWould invoke: " + String(modelData.prop.wouldInvoke || "")
                              + " — this card carries no runnable script, so there is no Assemble button.")
                          : ""
                        color: Qt.darker(Color.foreground, 1.3)
                        font.pixelSize: Style.font.caption
                        wrapMode: Text.Wrap
                      }

                      RowLayout {
                        Layout.fillWidth: true
                        spacing: Style.space(8)
                        visible: modelData.prop && modelData.prop.kind === "geometry"
                          && typeof modelData.prop.script === "string"
                          && modelData.prop.script !== ""

                        Button {
                          text: modelData.prop && modelData.prop.assembled
                            ? "Assembled" : "Assemble in Blender"
                          enabled: modelData.prop && !modelData.prop.assembled
                            && !chatActionProcess.running
                          onClicked: root.assembleProposal(modelData.recordId, modelData.prop)
                        }

                        Text {
                          Layout.fillWidth: true
                          text: modelData.prop && modelData.prop.assembled
                            ? "assembled — the receipt and the render are in this thread"
                            : "your tap is the act — the model proposed it; nothing runs from the reply alone"
                          color: Qt.darker(Color.foreground, 1.6)
                          font.pixelSize: Style.font.caption
                          wrapMode: Text.Wrap
                        }
                      }

                      RowLayout {
                        Layout.fillWidth: true
                        spacing: Style.space(8)
                        visible: modelData.prop && modelData.prop.kind !== "geometry"

                        Button {
                          visible: modelData.prop && modelData.prop.kind === "pipe-script"
                          text: modelData.prop && modelData.prop.applied
                            ? "Applied" : "Apply to editor"
                          enabled: modelData.prop && !modelData.prop.applied
                            && !chatActionProcess.running
                          onClicked: root.applyProposal(modelData.recordId, modelData.prop)
                        }

                        Button {
                          visible: modelData.prop && modelData.prop.kind === "run"
                          text: modelData.prop && modelData.prop.ran
                            ? "Ran (exit " + String(modelData.prop.runExit) + ")"
                            : modelData.prop
                              ? "Run forma " + String(modelData.prop.subcommand || "")
                              : ""
                          enabled: modelData.prop && !modelData.prop.ran
                            && !chatActionProcess.running
                          onClicked: root.runProposal(modelData.recordId, modelData.prop)
                        }

                        Text {
                          Layout.fillWidth: true
                          text: "your tap is the act — nothing here runs from the reply alone"
                          color: Qt.darker(Color.foreground, 1.6)
                          font.pixelSize: Style.font.caption
                          wrapMode: Text.Wrap
                        }
                      }
                    }
                  }
                }

                Text {
                  anchors.centerIn: parent
                  visible: chatView.count === 0
                  text: "No chat yet on this surface — ask below about the script or its receipts."
                  color: Qt.darker(Color.foreground, 1.5)
                  font.pixelSize: Style.font.body
                }
              }

              RowLayout {
                Layout.fillWidth: true
                spacing: Style.space(8)

                TextArea {
                  id: chatField
                  objectName: "chatField"
                  Layout.fillWidth: true
                  Layout.preferredHeight: 56
                  placeholderText: "ask about this surface… (Enter sends, Shift+Enter newline)"
                  wrapMode: TextArea.Wrap
                  // The token meter reprices as the draft
                  // changes — the overflow state is visible
                  // BEFORE Ask is pressed (v0.5.6).
                  onTextChanged: root.scheduleEstimate()
                  color: Color.foreground
                  font.pixelSize: Style.font.body
                  background: Rectangle {
                    color: Color.popups.background
                    radius: Style.cornerRadius
                    border.color: Qt.darker(Color.foreground, 1.8)
                  }
                  Keys.onPressed: function (event) {
                    if ((event.key === Qt.Key_Return || event.key === Qt.Key_Enter)
                        && !(event.modifiers & Qt.ShiftModifier)) {
                      event.accepted = true
                      root.chatAsk()
                    }
                  }
                }

                Button {
                  text: chatAskProcess.running ? "…" : "Ask"
                  enabled: !chatAskProcess.running
                  onClicked: root.chatAsk()
                }
              }

              // The token meter (v0.5.6): the next ask's
              // price, live beside the ask box — prompt,
              // window, answer budget — from forma-chat
              // estimate, the ask's own arithmetic. The
              // overflow state paints in the failure red
              // the chat already uses; no new gold.
              Text {
                id: chatMeter
                objectName: "chatMeter"
                Layout.fillWidth: true
                text: root.meterText()
                color: (root.chatEstimate
                        && root.chatEstimate.overflow
                        && probe.tesseraServing)
                  ? "#c0392b" : Qt.darker(Color.foreground, 1.5)
                font.pixelSize: Style.font.caption
                font.family: "monospace"
                wrapMode: Text.Wrap
              }

              Text {
                Layout.fillWidth: true
                text: "Thread-aware: each ask sends the last " + root.chatHistoryDepth
                  + " exchanges plus this surface's state. The thread is this surface's own log ("
                  + root.chatThread.length + " records), keyed surface: forma. Each send checks the Tessera lane first (GET /health, then one minimal talk exchange through the chat path): a lane that is down or whose model cannot be talked to refuses with its named state and the Conversation panel route that raises it — this panel starts no server."
                color: Qt.darker(Color.foreground, 1.5)
                font.pixelSize: Style.font.caption
                wrapMode: Text.Wrap
              }

              Text {
                Layout.fillWidth: true
                text: "Chat settings — stored by the panel itself (bin/forma-state); they apply to the next ask."
                color: Qt.darker(Color.foreground, 1.5)
                font.pixelSize: Style.font.caption
                wrapMode: Text.Wrap
              }
              RowLayout {
                Layout.fillWidth: true
                spacing: Style.space(8)

                Text {
                  text: "Chat max tokens"
                  color: Color.foreground
                  font.pixelSize: Style.font.body
                  Layout.preferredWidth: 130
                }

                SpinBox {
                  id: chatMaxTokensBox
                  from: 256
                  to: 32768
                  stepSize: 256
                  editable: true
                  value: root.chatMaxTokens
                  onValueModified: {
                    root.chatMaxTokens = value
                    root.saveSetting("chatMaxTokens", value)
                    root.scheduleEstimate()
                  }
                }

                Text {
                  Layout.fillWidth: true
                  text: (root.chatBudget
                      && root.chatBudget.effective !== undefined
                      && root.chatBudget.effective !== root.chatMaxTokens)
                    ? "generation budget per chat ask — this model's window is "
                      + root.chatBudget.capacity + " tokens and the prompt takes ~"
                      + root.chatBudget.promptEstimate + ", so asks send "
                      + root.chatBudget.effective + "; your setting stays the ceiling"
                    : "generation budget per chat ask — reasoning spends from the same budget"
                  color: Qt.darker(Color.foreground, 1.5)
                  font.pixelSize: Style.font.caption
                  wrapMode: Text.Wrap
                }
              }

              RowLayout {
                Layout.fillWidth: true
                spacing: Style.space(8)

                Text {
                  text: "Chat history"
                  color: Color.foreground
                  font.pixelSize: Style.font.body
                  Layout.preferredWidth: 130
                }

                SpinBox {
                  id: chatHistoryDepthBox
                  from: 0
                  to: 50
                  stepSize: 1
                  editable: true
                  value: root.chatHistoryDepth
                  onValueModified: {
                    root.chatHistoryDepth = value
                    root.saveSetting("chatHistoryDepth", value)
                    root.scheduleEstimate()
                  }
                }

                Text {
                  Layout.fillWidth: true
                  text: "prior chat exchanges sent with each ask (0 = the model sees only the surface state and your new message)"
                  color: Qt.darker(Color.foreground, 1.5)
                  font.pixelSize: Style.font.caption
                  wrapMode: Text.Wrap
                }
              }

            }
          }

          GroupBox {
            Layout.fillWidth: true
            title: "Settings"
            label: SectionLabel { text: "Settings" }
            background: Rectangle { color: "#12181d"; radius: Style.cornerRadius; border.color: "#2a3238"; border.width: 1 }
            visible: root.activeTab === "server"

            ColumnLayout {
              anchors.fill: parent
              spacing: Style.space(6)

              RowLayout {
                Layout.fillWidth: true
                spacing: Style.space(8)

                Text {
                  text: "Server port"
                  color: Color.foreground
                  font.pixelSize: Style.font.body
                  Layout.preferredWidth: 130
                }

                SpinBox {
                  id: serverPortBox
                  from: 1024
                  to: 65535
                  stepSize: 1
                  editable: true
                  value: root.serverPort
                  onValueModified: {
                    root.serverPort = value
                    root.saveSetting("serverPort", value)
                  }
                }

                Text {
                  Layout.fillWidth: true
                  text: "loopback port for forma-server (8791 default, clear of the Tessera server's 8080)"
                  color: Qt.darker(Color.foreground, 1.5)
                  font.pixelSize: Style.font.caption
                  wrapMode: Text.Wrap
                }
              }

              RowLayout {
                Layout.fillWidth: true
                spacing: Style.space(8)

                Text {
                  text: "Server workers"
                  color: Color.foreground
                  font.pixelSize: Style.font.body
                  Layout.preferredWidth: 130
                }

                SpinBox {
                  id: serverWorkersBox
                  from: 1
                  to: 32
                  stepSize: 1
                  editable: true
                  value: root.serverWorkers
                  onValueModified: {
                    root.serverWorkers = value
                    root.saveSetting("serverWorkers", value)
                  }
                }

                Text {
                  Layout.fillWidth: true
                  text: "forma-server worker threads"
                  color: Qt.darker(Color.foreground, 1.5)
                  font.pixelSize: Style.font.caption
                  wrapMode: Text.Wrap
                }
              }

              RowLayout {
                Layout.fillWidth: true
                spacing: Style.space(8)

                Text {
                  text: "Render size"
                  color: Color.foreground
                  font.pixelSize: Style.font.body
                  Layout.preferredWidth: 130
                }

                SpinBox {
                  id: renderSizeBox
                  from: 128
                  to: 4096
                  stepSize: 128
                  editable: true
                  value: root.renderSize
                  onValueModified: {
                    root.renderSize = value
                    root.saveSetting("renderSize", value)
                  }
                }

                Text {
                  Layout.fillWidth: true
                  text: "pixel size for Render runs (forma --size)"
                  color: Qt.darker(Color.foreground, 1.5)
                  font.pixelSize: Style.font.caption
                  wrapMode: Text.Wrap
                }
              }

              RowLayout {
                Layout.fillWidth: true
                spacing: Style.space(8)

                Text {
                  text: "Strict runs"
                  color: Color.foreground
                  font.pixelSize: Style.font.body
                  Layout.preferredWidth: 130
                }

                CheckBox {
                  id: strictBox
                  checked: root.strictDefault
                  onToggled: {
                    root.strictDefault = checked
                    root.saveSetting("strictDefault", checked)
                  }
                }

                Text {
                  Layout.fillWidth: true
                  text: "runs pass --strict (manifold-strict eval); off passes --no-strict"
                  color: Qt.darker(Color.foreground, 1.5)
                  font.pixelSize: Style.font.caption
                  wrapMode: Text.Wrap
                }
              }

              RowLayout {
                Layout.fillWidth: true
                spacing: Style.space(8)

                Text {
                  text: "Autostart server"
                  color: Color.foreground
                  font.pixelSize: Style.font.body
                  Layout.preferredWidth: 130
                }

                CheckBox {
                  id: autoStartBox
                  checked: root.autoStartServer
                  onToggled: {
                    root.autoStartServer = checked
                    root.saveSetting("autoStartServer", checked)
                  }
                }

                Text {
                  Layout.fillWidth: true
                  text: "the service starts forma-server when the shell loads"
                  color: Qt.darker(Color.foreground, 1.5)
                  font.pixelSize: Style.font.caption
                  wrapMode: Text.Wrap
                }
              }

              RowLayout {
                Layout.fillWidth: true
                spacing: Style.space(8)

                Text {
                  text: "Preview"
                  color: Color.foreground
                  font.pixelSize: Style.font.body
                  Layout.preferredWidth: 130
                }

                CheckBox {
                  id: previewBox
                  checked: root.previewAutoOpen
                  onToggled: {
                    root.previewAutoOpen = checked
                    root.saveSetting("previewAutoOpen", checked)
                  }
                }

                Text {
                  Layout.fillWidth: true
                  text: "Preview: auto-open on run — a finished run opens its render in the preview window; off leaves the render in the Script tab only (the Preview press there still opens it)"
                  color: Qt.darker(Color.foreground, 1.5)
                  font.pixelSize: Style.font.caption
                  wrapMode: Text.Wrap
                }
              }

              RowLayout {
                Layout.fillWidth: true
                spacing: Style.space(8)

                Text {
                  text: "Runs folder"
                  color: Color.foreground
                  font.pixelSize: Style.font.body
                  Layout.preferredWidth: 130
                }

                TextField {
                  id: runsDirField
                  Layout.fillWidth: true
                  text: root.runsDir
                  placeholderText: "~/Forma/runs"
                  selectByMouse: true
                  onEditingFinished: {
                    root.runsDir = text
                    root.saveSetting("runsDir", text)
                  }
                }
              }

              Text {
                Layout.fillWidth: true
                text: probe.outputRoot === ""
                  ? "where every run lands — script, GLB, render and receipt — in a folder you can open"
                  : probe.outputWritable
                    ? "every run lands in " + probe.outputRoot + " — script, GLB, render and receipt, in a folder you can open. Applies to the next run; runs already made stay where they are. Clear the field and press Enter to return to the default, ~/Forma/runs."
                    : "the runs folder " + probe.outputRoot + " is not writable — runs will refuse, naming it, until the folder is fixed or this setting changes."
                color: probe.outputRoot !== "" && !probe.outputWritable
                  ? Color.error : Qt.darker(Color.foreground, 1.5)
                font.pixelSize: Style.font.caption
                wrapMode: Text.Wrap
              }

              Text {
                Layout.fillWidth: true
                text: "Settings are stored by the panel itself (bin/forma-state) — no file editing. Port and workers apply at the next server start; strict, render size and the runs folder apply to the next run. Chat settings live on the Chat tab."
                color: Qt.darker(Color.foreground, 1.5)
                font.pixelSize: Style.font.caption
                wrapMode: Text.Wrap
              }
            }
          }

          // ---- State tab (SOM-DOC-11039, ST1–ST5) ------------
          // This panel's own truth, rendered from its own
          // probe/state verbs — nothing re-measured here.

          GroupBox {
            Layout.fillWidth: true
            title: "Identity — this panel"
            label: SectionLabel { text: "Identity — this panel" }
            background: Rectangle { color: "#12181d"; radius: Style.cornerRadius; border.color: "#2a3238"; border.width: 1 }
            visible: root.activeTab === "state"

            ColumnLayout {
              anchors.fill: parent
              spacing: Style.space(4)

              Text {
                Layout.fillWidth: true
                text: "Plugin: " + probe.pluginId + " · version "
                  + (probe.pluginVersion || "?")
                  + " (the installed manifest, read from bytes)"
                color: Color.foreground
                font.pixelSize: Style.font.body
                wrapMode: Text.Wrap
              }

              Text {
                Layout.fillWidth: true
                text: "Plugin update state: " + root.updateReadout()
                color: Color.foreground
                font.pixelSize: Style.font.body
                wrapMode: Text.Wrap
              }

              Text {
                Layout.fillWidth: true
                text: "Checked against SoMaCoSF/omarchy-forma — the repo's manifest fetch (primary source), a clone of the repo (fallback). The forma ENGINE's state is a different thing: it lives on the Server tab (pin ead121e, the install receipt)."
                color: Qt.darker(Color.foreground, 1.5)
                font.pixelSize: Style.font.caption
                wrapMode: Text.Wrap
              }
            }
          }

          GroupBox {
            Layout.fillWidth: true
            title: "Plugin update — this panel, not the engine"
            label: SectionLabel { text: "Plugin update — this panel, not the engine" }
            background: Rectangle { color: "#12181d"; radius: Style.cornerRadius; border.color: "#2a3238"; border.width: 1 }
            visible: root.activeTab === "state"

            ColumnLayout {
              anchors.fill: parent
              spacing: Style.space(8)

              Text {
                Layout.fillWidth: true
                text: "Updates this PANEL (somacomarchy.forma) from its GitHub repo: snapshot to the state dir, clone, copy over, rescan and enable, one verdict. It never touches the forma engine — the engine's pinned build is installed and refreshed from the Server tab, and an engine refresh never changes this panel. An installed build ahead of the repo is stated, never overwritten."
                color: Qt.darker(Color.foreground, 1.3)
                font.pixelSize: Style.font.caption
                wrapMode: Text.Wrap
              }

              RowLayout {
                Layout.fillWidth: true
                spacing: Style.space(8)

                Button {
                  text: updateCheckProcess.running ? "Checking…" : "Check"
                  enabled: !updateCheckProcess.running && !updateProcess.running
                  onClicked: root.checkUpdate()
                }

                Button {
                  text: updateProcess.running ? "Updating…" : "Update panel"
                  enabled: root.updateCheck !== null
                    && root.updateCheck.state === "available"
                    && !updateProcess.running && !updateCheckProcess.running
                  onClicked: root.applyUpdate()
                }

                Text {
                  Layout.fillWidth: true
                  text: root.updateCheck
                    ? root.updateReadout()
                    : "Update is enabled only when a check reads available."
                  color: Qt.darker(Color.foreground, 1.5)
                  font.pixelSize: Style.font.caption
                  wrapMode: Text.Wrap
                }
              }

              TextEdit {
                Layout.fillWidth: true
                // One channel, verdictLine()'s precedence:
                // a check run this session — failed or read —
                // outranks the persisted apply verdict, so
                // the line can never claim a currency the
                // check above it just failed to confirm.
                visible: root.verdictLine() !== ""
                text: root.verdictLine()
                readOnly: true
                selectByMouse: true
                color: Color.foreground
                font.pixelSize: Style.font.caption
                wrapMode: TextEdit.Wrap
              }
            }
          }

          GroupBox {
            Layout.fillWidth: true
            title: "Health — what this panel owns"
            label: SectionLabel { text: "Health — what this panel owns" }
            background: Rectangle { color: "#12181d"; radius: Style.cornerRadius; border.color: "#2a3238"; border.width: 1 }
            visible: root.activeTab === "state"

            ColumnLayout {
              anchors.fill: parent
              spacing: Style.space(4)

              Text {
                Layout.fillWidth: true
                text: !probe.status ? "Probe: no answer yet"
                  : probe.error !== "" ? "Probe: " + probe.error
                  : "Probe: answering (20s interval) — the fields below are its last read, not a re-measurement"
                color: Color.foreground
                font.pixelSize: Style.font.body
                wrapMode: Text.Wrap
              }

              Text {
                Layout.fillWidth: true
                text: probe.installed
                  ? "Engine: installed — forma " + probe.version
                    + " · pin " + probe.pinShort
                    + (probe.pinCurrent ? " (current)" : " (STALE)")
                  : "Engine: not installed (Server tab installs it)"
                color: Color.foreground
                font.pixelSize: Style.font.body
                wrapMode: Text.Wrap
              }

              Text {
                Layout.fillWidth: true
                text: probe.serverRunning
                  ? "forma-server: running on 127.0.0.1:" + probe.serverPort
                    + (probe.serverHealth ? " · health ok" : "")
                  : "forma-server: not running (the CLI and MCP server work without it)"
                color: Color.foreground
                font.pixelSize: Style.font.body
                wrapMode: Text.Wrap
              }

              Text {
                Layout.fillWidth: true
                text: "Settings store: bin/forma-state → "
                  + (probe.stateDir ? probe.stateDir + "/ui-state.json" : "the panel state dir")
                color: Qt.darker(Color.foreground, 1.5)
                font.pixelSize: Style.font.caption
                wrapMode: Text.Wrap
              }
            }
          }

          GroupBox {
            Layout.fillWidth: true
            title: "State footprint"
            label: SectionLabel { text: "State footprint" }
            background: Rectangle { color: "#12181d"; radius: Style.cornerRadius; border.color: "#2a3238"; border.width: 1 }
            visible: root.activeTab === "state"

            ColumnLayout {
              anchors.fill: parent
              spacing: Style.space(4)

              Text {
                Layout.fillWidth: true
                text: "Runs folder (your work product): "
                  + (probe.outputRoot || "—")
                color: Color.foreground
                font.pixelSize: Style.font.body
                wrapMode: Text.Wrap
              }

              Text {
                Layout.fillWidth: true
                text: root.fmtBytes(probe.fpEntries
                    ? probe.fpEntries.runs : null)
                  + " · " + probe.runReceipts + " run receipts"
                  + (probe.outputRoot === "" ? ""
                     : probe.outputWritable ? " · writable"
                       : " · NOT writable — runs refuse until it is fixed")
                  + " — every run's script, artifacts and receipt; open it from the Script tab after a run"
                color: Qt.darker(Color.foreground, 1.5)
                font.pixelSize: Style.font.caption
                wrapMode: Text.Wrap
              }

              Text {
                Layout.fillWidth: true
                text: "State dir (machine records): "
                  + (probe.stateDir || "—")
                  + " · total " + root.fmtBytes(probe.footprint
                      ? probe.footprint.totalBytes : null)
                color: Color.foreground
                font.pixelSize: Style.font.body
                wrapMode: Text.Wrap
              }

              Text {
                Layout.fillWidth: true
                text: probe.fpEntries
                  ? "install receipt " + root.fmtBytes(probe.fpEntries.installReceipt)
                    + " · chat thread " + root.fmtBytes(probe.fpEntries.chatThread)
                    + " · backups/ " + root.fmtBytes(probe.fpEntries.backups)
                    + " · ui-state " + root.fmtBytes(probe.fpEntries.uiState)
                  : "footprint not read yet"
                color: Qt.darker(Color.foreground, 1.5)
                font.pixelSize: Style.font.caption
                wrapMode: Text.Wrap
              }

              Text {
                Layout.fillWidth: true
                text: "Backups of this panel (plugin update snapshots) live under backups/ here — never inside the plugins dir, where a second manifest would break plugin add."
                color: Qt.darker(Color.foreground, 1.5)
                font.pixelSize: Style.font.caption
                wrapMode: Text.Wrap
              }
            }
          }

          GroupBox {
            Layout.fillWidth: true
            title: "Records this surface has written"
            label: SectionLabel { text: "Records this surface has written" }
            background: Rectangle { color: "#12181d"; radius: Style.cornerRadius; border.color: "#2a3238"; border.width: 1 }
            visible: root.activeTab === "state"

            ColumnLayout {
              anchors.fill: parent
              spacing: Style.space(4)

              Text {
                Layout.fillWidth: true
                text: "Chat thread: " + probe.threadRecords
                  + " records (chat-thread.jsonl in the state dir, keyed surface: forma — importable by imbuuid-mem)"
                color: Color.foreground
                font.pixelSize: Style.font.body
                wrapMode: Text.Wrap
              }

              Text {
                Layout.fillWidth: true
                text: "Run receipts: " + probe.runReceipts
                  + " (one envelope per completed run, in the runs folder — "
                  + (probe.outputRoot || "~/Forma/runs")
                  + " — the chat adapter's evidence)"
                color: Color.foreground
                font.pixelSize: Style.font.body
                wrapMode: Text.Wrap
              }
            }
          }

          GroupBox {
            Layout.fillWidth: true
            title: "Last verdicts"
            label: SectionLabel { text: "Last verdicts" }
            background: Rectangle { color: "#12181d"; radius: Style.cornerRadius; border.color: "#2a3238"; border.width: 1 }
            visible: root.activeTab === "state"

            ColumnLayout {
              anchors.fill: parent
              spacing: Style.space(4)

              Repeater {
                model: probe.verdicts

                Text {
                  Layout.fillWidth: true
                  text: "· " + String(modelData)
                  color: Color.foreground
                  font.pixelSize: Style.font.caption
                  wrapMode: Text.Wrap
                }
              }

              Text {
                Layout.fillWidth: true
                visible: probe.verdicts.length === 0
                text: "This panel has produced no verdicts yet — nothing installed, run, or updated since its state began."
                color: Qt.darker(Color.foreground, 1.5)
                font.pixelSize: Style.font.caption
                wrapMode: Text.Wrap
              }
            }
          }

          // ---- Docs seat (SOM-DOC-11039, DC1–DC4) ------------

          GroupBox {
            Layout.fillWidth: true
            title: "Docs — shipped with this panel"
            label: SectionLabel { text: "Docs — shipped with this panel" }
            background: Rectangle { color: "#12181d"; radius: Style.cornerRadius; border.color: "#2a3238"; border.width: 1 }
            visible: root.activeTab === "docs"

            ColumnLayout {
              anchors.fill: parent
              spacing: Style.space(8)

              Text {
                Layout.fillWidth: true
                text: "These are files in the plugin tree — what the repo ships is what you read here; there is no second copy. Rendering is plain text (Panel Standard DC3): the markdown's structure is carried by its own line breaks, and diagrams show as their source text."
                color: Qt.darker(Color.foreground, 1.5)
                font.pixelSize: Style.font.caption
                wrapMode: Text.Wrap
              }

              RowLayout {
                Layout.fillWidth: true
                spacing: Style.space(8)

                Button {
                  text: "README"
                  highlighted: root.docName === "README.md"
                  onClicked: root.loadDoc("README.md")
                }

                Button {
                  text: "BUILD record"
                  highlighted: root.docName === "BUILD.md"
                  onClicked: root.loadDoc("BUILD.md")
                }

                Button {
                  text: "Harvest verdict"
                  highlighted: root.docName === "docs/HARVEST-VERDICT.md"
                  onClicked: root.loadDoc("docs/HARVEST-VERDICT.md")
                }

                Text {
                  Layout.fillWidth: true
                  text: root.docName === ""
                    ? "pick a doc"
                    : root.docName + " — from the installed tree"
                  color: Qt.darker(Color.foreground, 1.5)
                  font.pixelSize: Style.font.caption
                  wrapMode: Text.Wrap
                }
              }

              TextEdit {
                Layout.fillWidth: true
                Layout.preferredHeight: 430
                text: root.docText
                readOnly: true
                selectByMouse: true
                color: Color.foreground
                font.pixelSize: Style.font.caption
                wrapMode: TextEdit.Wrap
              }
            }
          }

          Text {
            Layout.fillWidth: true
            text: "Bridge only: this panel wraps the external forma binaries (MIT, wrong-nebula/forma) built into the plugin state dir. forma-server binds loopback only; nothing here exposes forma on the network, and nothing installs CUDA — that lane is the Tessera panel's."
            color: Qt.darker(Color.foreground, 1.6)
            font.pixelSize: Style.font.caption
            wrapMode: Text.Wrap
          }
        }
      }
    }
  }
}
