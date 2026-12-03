<!-- SOM-DOC-11015-v1.0.0 -->
<!-- Ghost Catalog: SOM-DOC-11015 | Forma panel somacomarchy.forma, build record | SoMaCoSF -->

# Forma panel — build record

Founder directive, 2026-12-02: "let make an omarchy plugin
that runs this" (forma, github.com/wrong-nebula/forma — the
rederive / hall-building candidate the parallel eval crew
grades as SOM-DOC-11014), with the same day's steering: CUDA
reaches Omarchy via the tessomaco (Tessera) plugin lane, so
this plugin rides that stack and installs no CUDA of its own;
and the panel-editing law — every setting a user might change
is a panel control, persisted by the panel itself. Stamp
SOM-DOC-11015 pre-assigned by Prime and recorded in
~/workspace/STAMP-LEDGER.md before dispatch.

## Forma's run shape, as found (Tier-1 source read)

Read from a fresh clone at the pin below (README.md,
Cargo.toml, crates/forma-cli/src/main.rs,
crates/forma-server/src/main.rs) — the plugin wraps exactly
this, nothing imagined:

- **`forma` CLI** (crate forma-cli, binary `forma`): a
  one-shot command line — `version`, `spec`, and
  `eval | render | draw [--strict | --no-strict] [--json]
  [--size N] [--out PATH] [SCRIPT]`. Strict defaults to true
  in the binary. There is no daemon in the core.
- **`forma-mcp`** (crate forma-mcp): a stdio MCP server (4
  tools: eval / inspect / tx / export). Spawn-on-demand by an
  agent client; nothing to lifecycle-manage.
- **`forma-server`** (crate forma-server, NOT in the
  workspace default-members — opt-in): an HTTP/1.1 worker,
  `--bind` (default `127.0.0.1:8080`, env FORMA_BIND) and
  `--workers` (env FORMA_WORKERS). Endpoints: `GET /health`
  → `{"status":"ok","version":"0.4.0","workers":N}`,
  `GET /spec`, `POST /v1/eval`, `POST /v1/process`. This is
  the stack's only long-running process.
- **Zero-GPU by design.** The README's renderer claim is
  "built-in zero-GPU studio renderer"; no crate in the
  workspace touches CUDA. Forma is CPU-fine, full stop.
- **License / pin.** MIT, © 2026 wrong-nebula. Workspace
  version 0.4.0. Pin: `ead121e73d28bb0b7fd02a2b6e63fa5e7c076fb8`.

## Shape decision

`service` + `panel`, keepLoaded, following the estate pattern
(tessera-panel / conversation-panel / imbuuid-mem):

- The **service** owns the probe and runs the server
  autostart decision once on shell load (the decision itself
  lives in `bin/forma-server-ctl autostart` + the panel
  setting, not in QML).
- The **panel** owns install/refresh, the forma-server
  lifecycle, script runs, and all settings.
- **Honest-equivalent note:** forma's core does not fit a
  service shape — it is a one-shot CLI. So runs are a *verb*
  (`bin/forma-run`) whose typed JSON envelope the panel
  renders, and lifecycle management applies only to the
  opt-in forma-server. Claiming a "forma service" for the
  CLI would be inventing a daemon upstream does not have.

```mermaid
flowchart LR
  OP["Operator"] --> PANEL["Panel.qml<br/>status + install + server + run + settings"]
  SVC["Service.qml<br/>probe warm + autostart verb"] --> PROBE
  PANEL --> PROBE["bin/forma-probe<br/>one JSON status"]
  PANEL -->|"Process"| INST["bin/forma-install<br/>clone at pin + cargo build"]
  PANEL -->|"Process"| CTL["bin/forma-server-ctl<br/>start / stop / status / autostart"]
  PANEL -->|"Process"| RUN["bin/forma-run<br/>eval / render / draw envelope"]
  PANEL -->|"Process"| STATE["bin/forma-state<br/>ui-state.json (panel-written)"]
  INST --> SRC["state/src<br/>pinned checkout"]
  INST --> BIN["state/bin<br/>forma · forma-mcp · forma-server"]
  INST --> RCPT["state/install.json"]
  CTL --> SRV["forma-server<br/>127.0.0.1:port (loopback only)"]
  RUN --> BIN
  RUN --> RUNS["state/runs/<br/>script + artifacts"]
  PROBE --> RCPT
  PROBE --> CTL
  PROBE --> GPU["nvidia-smi / nvcc / Tessera lane<br/>STATUS READ ONLY"]
  TESS["somacomarchy.tessera<br/>owns CUDA on the box"] -.->|"status only;<br/>this plugin installs no CUDA"| GPU
```

## CUDA behavior (founder steering, implemented)

- The plugin **never installs** a CUDA toolkit, driver, or
  runtime. There is no code path that tries.
- `bin/forma-probe` detects, as status only: `nvidia-smi`
  presence + GPU name/driver, `nvcc` presence, and the
  Tessera lane's presence (tesserax binary at
  `~/.local/bin/tesserax`, the `somacomarchy.tessera` plugin
  dir, its state dir). The panel renders all of it in a
  "GPU / CUDA (status only)" block.
- The probe carries `formaGpuNeed: "none"`, and the panel
  states the finding plainly: forma's binaries are CPU; if a
  future forma ever needs CUDA and none is present, the panel
  names the Tessera lane as the source. (On the founder's box
  the lane is real: tesserax 0.4.20 was built
  features=cuda,rocm.)

## Settings (panel law — all panel controls)

| Setting | Range / default | Consumed by |
|---|---|---|
| serverPort | 1024..65535, 8791 | forma-server-ctl start (loopback bind; 8791 chosen clear of the Tessera server's 8080) |
| serverWorkers | 1..32, 4 | forma-server-ctl start |
| strictDefault | bool, true | forma-run (--strict / --no-strict) |
| renderSize | 128..4096, 512 | forma-run render (--size) |
| autoStartServer | bool, false | forma-server-ctl autostart (service) |
| expanded | bool, false | the panel window itself |

Persisted by `bin/forma-state` in
`~/.local/state/omarchy/forma/ui-state.json`, with the
estate's corrupt-file discipline (an unparseable file is
preserved aside, never wiped). Port/workers apply at the
next server start; strict/render size at the next run.

## Tests

`python3 -m unittest discover -s tests` — **24 tests, all
green on final bytes.** Coverage: settings defaults /
round-trip / clamping / bad-value refusal / corrupt-file
preservation; installer success + receipt + idempotent
refresh + wrong-remote refusal + missing-cargo honesty
(against a fake git/cargo toolchain materializing fake
forma binaries); probe fresh / installed / stale-pin states;
server start→health→already→stop and autostart honoring the
setting; run envelopes for eval/render/draw, strict flowing
from the setting into argv, a forma failure surfacing as a
typed error (exit + stderr), and the not-installed route;
manifest shape and exec bits.

**Grades, honestly:**

- **QML device rendering: UNVERIFIED.** No QML runtime on
  this VM; Panel/Probe/Service are pattern-built on the
  sibling plugins (conversation-panel), whose shell contract
  is device-proven. First device run is the acceptance test.
- **Real cargo build: UNVERIFIED on this VM** (no cargo
  here). The installer's build commands and the binaries it
  expects are source-verified against forma's Cargo.toml /
  README at the pin; the installer logic itself is exercised
  end-to-end against the fake toolchain. The first real
  install runs on the founder's box, from the panel.
- **Forma behavior claims** (endpoints, flags, /health
  shape, zero-GPU) are Tier-1: read at the pinned source,
  not exercised against a real build in this round.

## Package

`dist/forma-panel.zip` — top folder `somacomarchy.forma/`,
manifest + QML + bin (exec bits preserved) + tests +
README/BUILD/LICENSE. Local package only: nothing pushed,
nothing installed on the founder's box; install is his call
(`omarchy plugin add` from a repo or the zip, as with the
sibling panels).

## Honest remainders

- The panel's Install button surfaces the install result
  JSON; cargo's live progress goes to the installer's stderr,
  which the panel does not stream — a multi-minute first
  build shows "Installing…" and then the verdict. Honest,
  but quiet; streaming build progress is a v0.2 nicety.
- forma-server is started with nohup + pidfile, not a
  systemd user unit — matching the estate's other plugin
  servers. A shell restart leaves the pidfile stale;
  `forma-server-ctl status` reads through it (dead pid =
  not running) and Start replaces it.
- The MCP server is installed and named in the panel's
  status, but wiring it into any specific agent client is
  that client's config, deliberately not this panel's job.

---

# Chat on the forma surface — SOM-DOC-11018 (v0.2.0)

Founder architecture directive, 2026-12-02 16:03 PT: the
reverse direction of the RYD chat — any plugin can make a
native chat call, contextually aware of its surface; the
forma plugin's chat knows the forma surface (current pipe
script, eval receipts) and knows when to propose creating
geometry (the headless Blender lane). The fleet contract is
`~/workspace/omarchy-plugin/CHAT-CONTRACT.md` (SOM-DOC-11018);
this section is the forma instance's build record. Forma is
**instance #2** (conversation = #0, RYD = #1). The forma tree
is not a git repository — nothing was committed; this round
lands as the rebuilt local package, like the rounds before it.

## Surface registration (forma)

```json
{
  "surface": "forma",
  "displayName": "Forma",
  "adapter": "bin/forma-chat context",
  "modes": ["surface"],
  "threadKey": "forma",
  "proposalKinds": ["pipe-script", "run", "geometry"]
}
```

## What was built

- **`bin/forma-chat`** — the chat verb, structured so the
  context adapter is a separable section (`build_context()`):
  - **Adapter emissions (closed list):** the installed
    engine's version + pin standing (install.json + `forma
    version`); the panel's current script (the panel passes
    its editor content per ask; fallback = the newest run's
    script in `runs/`); the latest 3 run receipts from
    `runs/*.receipt.json`, each reduced to verdict lines
    (subcommand, ok/exit, ms, outputs, measured lines —
    watertight / non-manifold / genus / volume / bbox / verts
    / faces — extracted from the eval stdout's JSON by a
    tolerant known-key walk, verbatim-line fallback). Nothing
    else: no settings file, no other plugin's state, no
    memory store. The suite plants sentinels in state the
    adapter must not emit and asserts their absence.
  - **Ask path:** the fleet serving contract (port file →
    model from GET /v1/models → streamed POST with one whole
    retry); messages = surface system prompt + adapter block
    + last N thread exchanges + the new message. Server down
    = one error event naming the Tessera panel.
  - **Proposals:** fenced `forma-proposal` JSON blocks,
    extracted + validated, capped at 4 per reply; invalid
    blocks stay prose. Kinds: `pipe-script` (risk `edit`;
    payload script + mode replace/append), `run` (risk `act`;
    subcommand eval/render/draw, runVerb bin/forma-run),
    `geometry` (risk `design`; label + detail + a stated
    wouldInvoke: the headless Blender assembly lane,
    `blender --background --python` fed by the derived GLB +
    manifest, per SOM-DOC-10905).
  - **Tap verbs:** `apply-script <id> <index>` returns the
    payload to the panel (which owns the editor) and records
    the tap as a note — it runs nothing, and applying never
    runs the script. `run <id> <index>` executes ONE
    bin/forma-run on the panel's current script and appends
    the measured verdict as a system note; an already-ran
    proposal refuses. `run` on a geometry proposal refuses by
    kind with the design reason — there is no code path from
    a geometry card to an execution.
  - **Thread:** `chat-thread.jsonl` in the forma state dir,
    mode 0600, records in the imbuuid-mem envelope (kind
    `conversation` / `note`, `body.surface: "forma"`),
    per-line tolerant — importable into imbuuid-mem through
    its existing mem-import (contract §4).
- **`bin/forma-run`** now persists every completed run's
  envelope as `runs/<stamp>.receipt.json` (and returns its
  path as envelope `receipt`): runs/ was already the run
  record; the receipt is what makes the measured verdict
  readable by the adapter later instead of only visible in
  the panel at run time.
- **`bin/forma-state`** gains the chat settings (panel law):
  `chatMaxTokens` (256..32768, default 8192) and
  `chatHistoryDepth` (0..50, default 8), consumed by
  forma-chat, controlled from the panel's Settings group.
- **Panel.qml** gains the Chat group: thread ListView
  (exchanges, proposal cards labeled by risk class — design
  cards visually distinct, with the wouldInvoke statement and
  NO run button — and system notes), composer with the
  conversation panel's streaming live slot + elapsed counter,
  error-in-slot honesty, and Apply / Run buttons per card
  ("your tap is the act"). Probe.qml surfaces the two chat
  settings. Manifest version 0.2.0.

## Tests

`python3 -m unittest discover -s tests` — **38 tests, all
green on final bytes** (24 from the 11015 round + 14 new in
`tests/test_forma_chat.py`). New coverage: chat settings
defaults/round-trip/clamps; forma-run writing its receipt;
the adapter's closed emissions (script + receipt verdicts +
pin present; install-receipt and settings sentinels absent);
latest-run script fallback; fresh-state honesty; an
end-to-end ask against a fake tesserax (context block +
history in the request body; proposals extracted per kind
with risk classes; the invalid fourth block staying prose;
thread persisted in the envelope with surface "forma");
apply-script tap-gating (the fake forma's argv log proves
nothing ran) + kind refusal + already-applied refusal; the
run tap executing through forma-run with the receipt landing
in the thread + already-ran refusal; geometry non-execution
(argv log untouched, no run note); server-down honesty (no
port file and dead port); thread per-line tolerance.

## Grades, honestly

- **QML device rendering: UNVERIFIED** (no QML runtime on
  this VM; brace/paren/bracket balance verified, patterns
  cloned from the device-proven conversation panel). First
  device run is the acceptance test.
- Adapter / extraction / tap discipline: PROVEN against the
  fakes, at the same grade as the rest of this plugin.
- The real forma binary still has not run on this VM (no
  cargo): the receipt extractor's key list is Tier-1 from
  the SOM-DOC-11014 harvest (WT / NM / genus / volume /
  bbox), and its tolerance (known-key walk + verbatim
  fallback) is the designed answer to that gap.
- Nothing pushed, nothing installed on the founder's box.

---

# Tabs, plugin update, State, Docs — SOM-DOC-11039 (v0.3.0)

Conformance wave 3 of the founder's rollout (2026-12-02):
the forma panel takes the Panel Standard's (SOM-DOC-11033)
remaining seats — tabs (B1), the in-panel Update button
(C1–C4, contract SOM-DOC-11016), the State tab (ST1–ST5),
and the Docs seat (DC1–DC4). Reorganization plus the two new
seats; every existing behavior is preserved (the 11015/11018
suites stay green untouched).

## Tabs

The single scroll of groups becomes five tab seats; the
panel reopens on the tab it was left on (`activeTab` in
bin/forma-state, restored by the probe like every other
setting):

- **Server** — the engine's tab: not-installed / off-pin
  boxes, Status, GPU/CUDA status, forma-server lifecycle,
  and the server settings group. A caption in the
  forma-server group states the engine-vs-panel distinction
  from this side.
- **Script** — the editor + Eval/Render/Draw + run summary,
  unchanged.
- **Chat** — the 11018 chat group, unchanged, plus the two
  chat settings rows (max tokens, history depth) moved out
  of the old Settings group to sit with the surface they
  govern.
- **State** — new (below).
- **Docs** — new (below).

## The plugin Update button — and what it is not

`bin/forma-update-check` and `bin/forma-update` implement
the SOM-DOC-11016 contract for THIS PANEL against its own
repo, SoMaCoSF/omarchy-forma:

- Check prints one typed JSON object (contract 1, one
  `plugin` component), exits 0 on every handled path, and
  degrades every failure into `unknown` with its reason.
  States come from dotted-numeric compare (string `!=` is
  forbidden — it flags ahead builds as updates). Sources are
  graded in the output: the repo's raw manifest fetch is
  `primary`; a clone/pull into the state dir's `clones/`,
  read from bytes, is the `fallback`. The result is also
  persisted through forma-state (`updateState` /
  `updateReason`) for ST1.
- Apply runs the contract's steps — check (installed and
  clone manifests read; clone id verified; unorderable
  versions refused; an installed build AHEAD of the repo
  refused at check, never overwritten, never offered as a
  downgrade) → fetch (clone/pull the plugin's own repo) →
  snapshot (the installed tree copied to the state dir's
  `backups/somacomarchy.forma/<stamp>/`, outside the plugins
  dir per C3) → install (clone root copied over, `.git`
  excluded) → restart (`omarchy-shell shell rescanPlugins`,
  then `omarchy plugin enable somacomarchy.forma`) — and its
  last stdout line is exactly one `verdict:` line. A pidfile
  refuses concurrent applies. The verdict is persisted
  (`lastVerdict`) for ST5.
- **Separation from the engine, labeled both ways.** The
  engine's pinned build is installed/refreshed by
  `bin/forma-install` (Server tab) and this wave does not
  touch that path: the update verbs never read the install
  receipt and never re-run the installer. In the panel, the
  State tab's group is titled "Plugin update — this panel,
  not the engine" with the gloss on its face, and the Server
  tab carries the mirror caption. Env seams keep the two
  apart in tests too: the plugin verbs read
  `FORMA_PLUGIN_REPO_URL` / `FORMA_PLUGIN_MANIFEST_URL`,
  never forma-install's `FORMA_REPO_URL`.

One consequence of the repo shape (SOM-DOC-11024: the repo
excludes `dist/`): a plugin update replaces the installed
tree with the repo's, so the local `dist/` package copy does
not survive an update on a box. `dist/` is a build artifact
of this VM, not a runtime input — stated, not hidden.

## State tab (ST1–ST5)

Rendered from the panel's own verbs; nothing is re-measured
in QML. bin/forma-probe gains four blocks:

- `plugin` {id, version} — the installed manifest read from
  the tree (ST1's byte fact), beside the check verb's typed
  update state and its named source.
- `footprint` — the state dir path, total bytes, and the
  named entries (install receipt, runs/, chat thread,
  backups/, ui-state); a missing piece reports null (ST3).
- `records` — chat-thread record count + run-receipt count,
  forma's store being its own thread log and receipts (ST4).
- `verdicts` — newest first: the persisted plugin-update
  verdict, the engine install receipt as a sentence, the
  latest three run receipts reduced to one line each; an
  empty list renders as "no verdicts yet" (ST5).

Health (ST2) renders the probe's existing fields (install,
server, probe error) as-is.

## Docs seat (DC1–DC4)

The Docs tab lists the shipped docs and renders the
selected one in-panel, read from the installed tree at
selection time (`cat` through a Process — no panel-side
copy, DC4): README.md, BUILD.md, and the new
`docs/HARVEST-VERDICT.md` — the named excerpt of the
SOM-DOC-11014 harvest this panel relies on (Q1 connect as
complement lane, OpenGeometry kernel of record; Q2 yes as
authoring layer at the GLB seam; MIT at the pin; exercise
UNVERIFIED), shipped in the tree per DC1. Rendering is
plain text and the tab says so (DC3): markdown structure
is carried by the source's own line breaks.

## Tests

`python3 -m unittest discover -s tests` — **54 tests, all
green on final bytes** (the 38 from 11015/11018 untouched
and passing, + 16 new in `tests/test_forma_update.py`).
New coverage: check states from the primary manifest
(available / current / ahead-as-fact), unknown with reason
when no source answers, the clone fallback graded as such,
upstream id mismatch as unknown; apply end-to-end against
a local bare remote (verdict line exact, installed tree
replaced, snapshot in the state dir holding the pre-update
manifest and never inside the plugins dir, rescan+enable
argv logged by the fake shell verbs, verdict + state
persisted), ahead refusal with the local tree byte-untouched
and no snapshot taken, already-current, id-mismatch
refusal; the new forma-state keys (defaults, round-trips,
enum validation); statics (manifest 0.3.0, the five tab
seats and the update group's label in Panel.qml, the Docs
files shipped).

## Grades, honestly

- **QML device rendering: UNVERIFIED** (no QML runtime on
  this VM; delimiter balance verified — Panel.qml 254/254
  braces, 431/431 parens, 26/26 brackets — and the tab
  pattern follows the fleet's group/visibility shape). The
  first device render is the acceptance test.
- Update check/apply: PROVEN against the local bare remote
  and fake shell verbs, at the same grade as the manager's
  identical mechanics (SOM-DOC-11027).
- **Forma exercise remains UNVERIFIED, unchanged by this
  wave**: the real forma binary has still never run here
  (no cargo on this VM); every forma number in the tree is
  REPORTED from the harvest, and the first real install on
  the founder's box is still the acceptance test.
- Nothing pushed, nothing installed on the founder's box.
  Manifest 0.3.0; dist/forma-panel.zip rebuilt (27 entries,
  top folder somacomarchy.forma/).

## Container registration — v0.3.1 (2026-12-03, SOM-DOC-11054/11056)

The panel now carries a `chat-surface.json` registration and a
`Content.qml`, so the container can host it. The chat fields
are the SOM-DOC-11018 §1 registration this surface has carried
in `bin/forma-chat`'s header since v0.2.0 — surface `forma`,
adapter `bin/forma-chat context`, modes [surface], threadKey
`forma`, proposalKinds pipe-script / run / geometry — now in
the file the fleet reads. The container section declares
content `Content.qml`, capabilities detach + duplicate +
artifacts + chat (the adapter answers the hub's block shape —
verified against surfacelib's `run_adapter`: `bin/forma-chat
context` emits `{block, …}` with no arguments), the full
SOM-DOC-11058 key map (11 keys), and three artifacts in this
panel's state dir (stateKey `forma`): the install receipt
(`install.json`), the chat thread (`chat-thread.jsonl`), and
the run receipts (`runs/*.receipt.json`).

The contained seat renders the engine's standing from the
panel's own probe (install + pin, worker state, Tessera lane,
receipt counts, last verdicts) and carries the one server
act — `bin/forma-server-ctl` start/stop, bound to
Ctrl+Shift+S. The Script and Chat seats stay in the
standalone panel in v1. QML rendering UNVERIFIED until the
box.

## Kernel lane — v0.4.0 (2026-12-03, SOM-DOC-10902/10905)

Forma gains a second derivation lane: the OpenGeometry kernel
beside forma, mirroring the kernel-beside-Blender topology —
one input derives through both engines, each lane emits its
own measured receipt, and the run receipt carries both plus
the agreement verdict.

**The seam.** `kernel-lane/` holds our bridge crate
(`forma-og-bridge`, MIT): one recipe JSON on stdin, one
receipt JSON on stdout, a GLB at the recipe's path. It links
the kernel as a **pinned Cargo git dependency**
(`opengeometry` 3.0.1 at 61c05b1, MPL-2.0 — founder ruling
2026-11-21, SOM-DOC-10902 §2/§5: WRAP, DON'T FORK; depended
on unmodified, never vendored; the bridge modifies no kernel
file, so it is a Larger Work under MPL-2.0 §3.3). The GLB
writer is ours (the kernel's exchange surface is STEP/IFC-out
only). `bin/forma-kernel-install` mirrors `bin/forma-install`:
copies the crate into the state dir's `kernel-src/`, verifies
the shipped Cargo.lock names the pin before building and the
built tree's lock after, lays the binary into `bin/`, smoke-
tests a unit box (volume must derive to 1.0), and writes
`kernel-install.json`. The translator — the per-class binding
layer SOM-DOC-10902 §7 named — lives in `bin/forma-run`:
v1 speaks the box family only (`box` base with `at=`/`z0=`,
`shell(t, open_top)` as the first op, `cut(box(...))`,
`mat`/`color` noted and passed over). Everything else is
**refused for the kernel lane with the reason**: `bevel`
(the kernel's modifying set is boolean-only — no chamfer/
fillet op exists to translate to), non-box bases and cutters
(a kernel cylinder is analytic; forma's is a 32-segment
polyhedron — representation divergence, not a translation),
`add`/`intersect`, transforms, multi-statement scripts,
non-literal arguments, shell on a compound shape.

**The exercise (the comparison IS the admission test).**
Run on this VM, 2026-12-03, through the shipped code path
(`bin/forma-run eval --kernel`): forma 0.4.0 at pin ead121e,
built and installed by `bin/forma-install` into a scratch
state dir (the real binary — see the grade note below), and
the real bridge built by `bin/forma-kernel-install` into a
second scratch state dir (build 3m06s, receipt written,
smoke passed).

| shape | forma vol | kernel vol | Δvol | Δbbox | verdict |
|---|---|---|---|---|---|
| `box(2, 1, 0.5)` | 1.0 | 1.0 | 0 | 0 | PASS |
| `box \| bevel(vertical, 0.1, segs=1)` | 0.99 | — | — | — | REFUSED — no kernel equivalent |
| `box(z0=0) \| shell(0.05, open_top=true)` | 0.23050000000000015 | 0.23049999999999993 | −2.2e-16 | 0 | PASS |
| `box \| cut(box(0.4, 1.2, 0.6))` | 0.8000000000000002 | 0.8000000000000002 | 0 | 0 | PASS |

Forma's own numbers match the analytic values for all four
shapes (chamfer 0.99; shell cavity 1.9·0.9·0.45 → 0.2305;
slot 0.8), so the table grades two engines against geometry,
not against each other's say-so. Forma's shell on a box is a
bbox-scaled cavity subtraction (their ops.rs, read at the
pin); for an axis-aligned box that is exactly outer − inset
cuboid, which is the recipe the bridge executes — the
−2.2e-16 delta is the FP residue of two exact computations,
not an approximation band. PASS band as built: |Δvol| ≤
1e-6 relative, |Δbbox| ≤ 1e-6 absolute, forma watertight,
kernel valid + closed; anything outside is DIVERGED with the
failed checks named. GLB bytes are reported, not graded
(forma 2216 / 3948 / 3940 / 3512; kernel 1460 / — / 6268 /
2184 — different writers; the kernel tessellates its cavity
at 1e-3 deflection and carries more triangles).

**Panel.** Script tab gains "Eval + Kernel lane"; the run
output appends the comparison (both volumes, Δ, verdict, or
the lane's status + reason). `bin/forma-probe` reports the
lane's standing (`kernel:` block, receipt + binary, the
State tab's verdicts gain the install line). The chat
adapter's closed emissions are unchanged: the kernel block
rides in the run receipt it already files, and the adapter's
verdict lines still come from forma's own stdout.

**Grades, honestly.**
- Two-engine exercise: PROVEN on this VM for the battery
  above, through the shipped verbs, real binaries both
  lanes. This supersedes the earlier sections' "forma
  exercise UNVERIFIED" for these shapes: the real forma
  0.4.0 has now run here, via this plugin's own install
  verb. (Forma's wider language — cylinders, lofts, threads
  — remains REPORTED from the harvest, and the kernel lane
  refuses it by design.)
- Suite: 84/84 on final bytes (54 prior + 30 kernel-lane:
  translator scope/refusals, the comparison envelope +
  receipt, install + pin-tamper refusal, probe standing),
  fake-toolchain grade as before; fresh-clone tally in the
  ship record.
- QML rendering: UNVERIFIED until the founder's box, as
  every wave before this one. The panel change is one
  button + one formatting helper over the envelope.
- Blender lane: untouched by this build.

## Blender lane asset — v0.4.1 (2026-12-03)

The founder's Blender test (2026-12-03 ~02:07 PT) had every
piece except a shipped lane: forma runs already wrote their
GLB, Blender was on the box (Preflight's heal lane installed
it), and the assembly scene existed only as a file handed to
the founder in chat. The chat surface's geometry proposals
state what the headless Blender lane WOULD invoke
(SOM-DOC-11018); v0.4.1 ships the lane itself as a tree
asset, so an installed forma carries it:

- **`blender-lane/forma_blender_assemble.py`** — the scene:
  import the GLB into an empty factory scene, frame a camera
  on the combined bounding box, one sun + a dim world,
  Cycles 960×960 at 32 samples, and exactly one `ASSEMBLED`
  line with the imported mesh stats. `blender-lane/README.md`
  is the seam's record.
- **`bin/forma-blender`** — the thin verb over it, in
  forma-run's envelope discipline (one JSON object, exit 0
  whenever an envelope prints, 2 on usage). GLB resolution:
  a fresh eval through the sibling forma-run (`--script` /
  `--script-file`), an explicit `--glb`, or the newest run's
  GLB (kernel-lane GLBs excluded — they are the other lane's
  artifacts). `--out` defaults to the GLB's path with a .png
  suffix. The envelope carries both sides: forma's measures
  read from the run's persisted receipt (the kernel block's
  forma measures when present, else the eval stdout's
  Observation) and Blender's ASSEMBLED counts. Failures are
  named, never silent: no GLB, eval failure carried from
  forma-run, Blender failure with its exit, and Blender
  absent — named as the box's software, never installed by
  this plugin (system software is Preflight's heal lane).
  Test seam: FORMA_BLENDER_BIN.
- **The panel is unchanged.** It still never executes this
  lane; the geometry card's wouldInvoke is now a shipped
  fact instead of a description. Running the lane is a
  terminal act — this verb, or the fleet CLI's
  `somacomarchy forma --blender` (CLI v0.2.8).

**Naming.** The harvest codename for the kernel's source
project no longer appears on any product surface in this
tree (README.md, kernel-lane/README.md swept); the lane's
public name is the geometry lane, which is the CLI flag's
name (`--geometry`).

**Grades, honestly.**
- Suite: the Blender-lane suite (tests/test_forma_blender.py,
  13 tests) fakes Blender (this VM has none) and drives real
  evals through the real forma-run with the shape-true
  measures fake: GLB resolution (fresh eval / explicit /
  newest, kernel GLBs excluded), receipt measures from both
  receipt shapes, the ASSEMBLED parse, and every named
  refusal. Full-suite tally in the ship record.
- Real Blender assembly: UNVERIFIED here — it is the
  founder's box exercise, the test this lane was shipped
  for. QML rendering: untouched, still the box's grade.

## Tessera health check first — v0.4.2 (2026-12-03)

Founder order (2026-12-03 ~03:52 PT): "forma needs to do
its connection health check to tessera first." Before this
build, forma-chat discovered a dead lane by failing to fetch
a model — the lane's state was inferred from a downstream
symptom, and the probe reported only the Tessera lane's
*presence* (binary / plugin / state dir), never its serving
health. Now the check is explicit, first, and shared:

- **The contract.** One `GET /health` on the bound
  conversation's serve port (the tessera state dir's port
  file, 8080 when absent); success = HTTP 200 — the fleet's
  probe contract, the one conversation-probe runs and
  preflight 0.4.1 tightened to. The model is read
  (`GET /v1/models`) only after health answers.
- **One lane block, three carriers, same words.**
  `{"state": "serving" | "down", "port", "model", "reason",
  "remedy"}` — emitted by `bin/forma-chat` (as
  `tessera_lane()`), by `bin/forma-probe` (the new top-level
  `tessera` block), and rendered by the panel from the probe
  (Probe.qml views + a Chat-tab lane line). Down reasons are
  a closed set: `lane not standing: …` (no port recorded,
  nothing answers), `no serve process: …` (port recorded,
  connection refused), `health not answering: …` (timeout or
  a non-200 answer). The remedy names the route that raises
  the lane: the Conversation panel, whose serve state starts
  the Tessera server.
- **The ask path.** `forma-chat ask` runs the check before
  any turn is attempted — one check per send act, no retry.
  Down refuses: a single error event carrying the lane block
  and the message "forma-chat: the Tessera lane is down —
  <reason>. Raise it from the Conversation panel: its serve
  state starts the Tessera server, then send again." No
  model call is attempted and no thread record is written.
  Serving proceeds as before, with the lane block riding the
  meta and done events and the persisted thread record. A
  lane that answers health but reports no model refuses
  separately, naming that state. The panel's Chat-tab send
  path is this same verb, so the panel inherits the check;
  the fleet CLI's forma paths call forma-chat and inherit
  it too — no second check was forked anywhere.
- **Probe seam found by the parity fixture:** the probe's
  first port-file read used bash `read`, which reports
  failure on a port file with no trailing newline and reset
  the port to 8080 — probe and chat disagreed on the port
  until the read became a plain `cat` + numeric guard. The
  parity tests now assert state, reason, remedy and port
  equal between probe and chat, serving and down.

**Grades, honestly.**
- Suite: chat tests gain the health-first ordering (the
  lane's first inbound call is `/health`), the lane block on
  meta/done/record, serving parity, down parity verbatim,
  and the health-failing lane (HTTP 500) refusing with zero
  model calls — no POST, `/v1/models` never read. Probe
  tests gain the not-standing block. Full-suite tally in
  the ship record.
- QML rendering: UNVERIFIED until the founder's box, as
  every wave before this one. The panel change is one
  status line over the probe's block.

## Panel load fix + QML load gate — v0.4.3 (2026-12-03)

- **The defect (founder's box journal, 2026-12-03 04:08
  PT).** `WARN scene: qs:///.../Panel.qml[75:34]: Invalid
  property assignment: string expected`, repeated at every
  shell reload: Panel.qml declared
  `property string noticeIsError: false` — a bool value on a
  string-typed property. The shell refused to instantiate
  the panel; every door (toggle, own door, CLI open) knocked
  on a panel that did not exist. Fleet-wide grep for the
  pattern (a string/int/real property initialized to
  true/false) hit forma only.
- **The fix.** The declaration is now
  `property bool noticeIsError: false` — the type its value
  and every use demand. Usage audit: the one assignment
  (`showResult(text, isError)`, Panel.qml) is fed a literal
  true/false by all seven callers; the one read is a ternary
  styling condition (`noticeIsError ? "#c0392b" : …`). No
  other behavior changed.
- **The gate (the class closed, not the instance).**
  `tests/qml_load_gate.py` loads Panel.qml, Service.qml and
  Content.qml under a real Qt6 runtime — the fleet qml-rig's
  venv, stubs and registered types, the surfaces' own
  processes running against a fixture HOME — captures every
  Qt warning, and fails on any invalid-assignment warning
  or any surface that errors or fails to create.
  `tests/test_forma_qml_gate.py` drives it from the suite
  (stated skip when no rig is reachable, the fleet
  discipline). Fail-then-pass, both runs taken this build:
  on the pre-fix bytes the gate exits 1 with Panel.qml
  `created: false` and the error
  `Panel.qml:75:34: Invalid property assignment: string
  expected` — the journal's line, reproduced offscreen; on
  the fixed bytes it exits 0, all three surfaces created,
  zero invalid assignments (the only warnings are the rig
  stub's own non-bindable Color notices, recorded, not
  graded).
- **Grades, honestly.** Suite tally in the ship record.
  QML rendering beyond load — layout, look, feel — remains
  UNVERIFIED until the founder's box, as every wave before;
  what this build proves is that the panel now INSTANTIATES
  under a real Qt runtime, which is the act that was
  failing.

## Talk check — v0.4.4 (2026-12-03)

Founder order (2026-12-03 ~04:19 PT): "incorporate the
connection checks and log check — so forma needs to
confirm it can talk to qwen." The v0.4.2 lane check graded
serving on health + a named model; a lane whose serve
process answers `/health` while its model is wedged —
still loading, stuck mid-generation, answering nothing —
graded serving and the ask then failed downstream, the
exact inference-from-a-symptom shape 0.4.2 removed for the
down case. The check is now a talk check:

- **The state machine, three states.** `down` — health
  fails, the 0.4.2 closed reason set, unchanged, and the
  0.4.2 refusal stands verbatim. `unreachable-model` —
  health answers, and either no model is named
  (`GET /v1/models` reported none — nothing to talk to;
  this subsumes 0.4.2's separate no-model refusal in
  forma-chat, which is gone) or the talk exchange fails.
  `serving` — ONLY when the talk exchange returns an
  answer. The block gains one field, `log`, in every
  state; state/reason/remedy words are unchanged where
  they already existed.
- **The talk check.** After health answers and a model is
  named: ONE `POST /v1/chat/completions` — the lane's own
  chat path, the endpoint a real turn takes — carrying
  `TALK_PROMPT` ("Reply with one word: ready") at
  `TALK_MAX_TOKENS` 32 under `TALK_TIMEOUT` 10s, the
  constants named once in bin/forma-chat and carried in
  bin/forma-probe's own words. Non-streaming; an answer is
  the message content, or the reasoning channel a
  reasoning model answers on (the ask path's own
  fallback), non-empty after stripping. Failures map to
  one reason template — "model unreachable: POST
  /v1/chat/completions on port N {timed out after 10s |
  answered HTTP X | returned an empty answer | was
  refused | failed (…)}". Cost discipline: one exchange
  per send act and one per probe invocation, never on a
  timer, never retried inside an act — the fixtures count
  the stub's POSTs to prove it (chat 1, probe 1).
- **The log check.** The lane's own serve log —
  `serve.log` in the tessera state dir, the file
  tessera-serve writes the server's stdout/stderr to —
  read as a bounded tail (last 200 lines): lines carrying
  "error" (any case) are counted, the latest quoted
  (rstripped, 200-char cap). The block's `log` field is
  `{"errors": K, "latest": <line or null>}`, or null when
  the lane has written no log — no log is no evidence,
  never a verdict. Log errors NEVER override a serving
  verdict: serving with log warnings is stated as exactly
  that (the panel's lane line shows the count and the
  latest line beside "talk check passed"). When the talk
  check fails, the latest error line joins the refusal:
  "…cannot be talked to — <reason>. Latest serve log
  error: <line>. Raise it from the Conversation panel…".
- **Surfaces.** forma-chat's gate runs the full check
  before a turn (middle state refuses as above; the lane
  block rides meta/done/record as before). forma-probe
  computes the identical block — same constants, same
  templates, curl + jq in place of urllib — and the
  fixtures assert FULL-block equality (state, port,
  model, reason, remedy, log) between probe and chat in
  all four states, where 0.4.2 asserted selected fields.
  The panel's Chat-tab lane line shows the talk verdict:
  serving carries "talk check passed (one minimal
  exchange answered)" plus the log-warnings rider when
  the log carries errors; the middle state renders as
  "model unreachable — <reason>" with the latest log
  error quoted. Probe.qml gains the views
  (tesseraUnreachable, tesseraLog, tesseraLogErrors,
  tesseraLogLatest). No second check was forked: the
  fleet CLI's forma paths still inherit through
  forma-chat.

**Grades, honestly.**
- Suite: chat tests gain the four talk fixtures — (a)
  health+models+talk answer → serving, exactly one talk
  POST before the turn, full-block probe parity; (b)
  health answers, talk hangs → unreachable-model with
  the timeout reason verbatim from both implementations,
  the log's latest error quoted in the refusal, one talk
  attempt per act, no thread record; (c) talk answers,
  serve log carries 2 error lines → serving with the log
  field populated, verdict not overridden; (d) health
  down → the 0.4.2 refusal unchanged, full-block parity.
  Two 0.4.2 tests moved with the contract: the serving
  lane expectation gains `"log": None`, and the ask-body
  indices shift past the talk exchange that now precedes
  each turn. Full-suite tally in the ship record.
- The talk timeout fixture costs real seconds (the stub
  hangs; chat and probe each wait out the 10s bound) —
  that is the price of proving a timeout with the shipped
  constant rather than a test-only one.
- QML rendering: UNVERIFIED until the founder's box, as
  every wave before; the QML load gate still passes on
  the edited panel (the suite carries it).

## The SEE block — v0.4.5 (2026-12-03)

Founder, ~04:33 PT, comparing the panel to the upstream
project: "how do i interact — and see". The gap, from the
tree: the Script tab had Render and Draw buttons and
forma-run produced the PNG per run, but no Image element
existed anywhere in Panel.qml — a render landed as a file
in runs/ and the operator never saw the model. Upstream's
whole interaction is script → render → LOOK; the panel
closed the first two steps and left the third open.

- **The envelope names the image.** bin/forma-run's result
  (and therefore the persisted receipt, which is the
  envelope) now carries the produced image at the top
  level: `render` = the PNG path on a render run, `draw` =
  the SVG path on a draw run — copied from the outputs
  list, present only when the artifact exists on disk, and
  absent on eval runs and failures. The panel consumes
  THIS field; it never reconstructs a runs/ path from the
  stamp.
- **The block.** Under the run summary on the Script tab:
  the current run's image inline in a dark-matte frame
  (#0b0e0d), PreserveAspectFit, scaled to the pane,
  captioned with the file's basename — the run's stamp.
  runProcess's three terminal branches (unreadable, failed,
  ok) all feed finishRunImage(), so a run can never finish
  leaving an earlier model's picture standing; starting a
  run clears the SEE state. A finished run with no image
  shows the honest empty state: "no render for this run —
  press Render". An image the panel cannot load (an SVG
  where the shell's Qt has no SVG plugin, a vanished file)
  falls back to naming the file in the runs folder instead
  of standing in for it (Image.Error → runImageError).
- **Cache discipline.** The Image source is
  `file://<path>?run=<nonce>` with the nonce bumped on
  every finished run, and `cache: false` on the element:
  two locks on the same door, so this run can never be
  shown an earlier run's pixels — the fleet's stale-build
  lesson applied to pictures. There is no runs list in the
  panel, so there is nothing to switch between yet; the
  block tracks the current run only, as the summary above
  it does.

**Grades, honestly.**
- Envelope: new RunTests pin the contract — render names
  `render` (== the outputs PNG path, on disk, and present
  in the persisted receipt), draw names `draw`, eval names
  neither, a failed render names none.
- Binding: structural tests pin the source binding (the
  Image, its nonce-carrying source expression, cache off,
  finishRunImage reading r.render before r.draw, the
  stamp basename caption, the empty state's words).
- Rig: tests/qml_render_check.py loads the panel under
  the fleet qml-rig, switches to the Script tab (the
  operator's seat when a run completes), drives the real
  finishRunImage() with a fixture envelope naming a
  Qt-painted fixture PNG, and observes the end state:
  block hidden before, visible after; path, stamp and
  nonce exact; the Image at Ready with `?run=1` in its
  source. One rig quirk recorded: visibility bindings in
  an inactive tab's subtree do not re-evaluate in this rig
  until the tab activates — the same shape the shipped
  runSummary TextEdit has always had; the stored properties
  are the truth and the block renders from them when
  shown. The QML load gate passes on the edited panel.
- QML rendering on the real shell: UNVERIFIED until the
  founder's box, as every wave before.

## The budget clamp + the server's own words — v0.4.6 (2026-12-03)

Founder box evidence, 2026-12-03 ~04:34 PT (forma
0.4.4): the lane check read "serving · model
qwen3-0.6b", the talk check passed, and the operator's
first real ask failed verbatim: "forma-chat: the model
did not answer (HTTP Error 400: Bad Request)." Two
defects in one line: the ask could be refused for a
budget the lane never agreed to, and the refusal threw
away the server's explanation.

**The discriminator, proven.** The talk exchange and
the ask take the same POST /v1/chat/completions; they
differ in exactly one load-bearing field — max_tokens
(32 vs the panel setting's 8192) — plus the ask's
message weight. The lane's own report names the limit
it enforces: the model card on GET /v1/models carries
`max_model_len` (tessera FEATURE-MAP §"GET /v1/models",
exercised live: card fields id, object, created,
owned_by, root, max_model_len, resident, bytes,
load_seconds, loads; the fleet's own tessera-ask has
always sent 2048 against this server). forma-chat read
that card for the id and discarded the limit. The stub
fixtures below reproduce the box's shape exactly: a
lane that 400s with a JSON error body when max_tokens
exceeds its stated cap passes the 32-token talk check
and refuses the 8192 ask.

**The fix (bin/forma-chat).**
- `fetch_model_card` returns the whole first card;
  `tessera_lane` reads the id off it (the check's words
  and block are unchanged — the talk check is 0.4.4's,
  untouched) and stashes the card for the ask through an
  optional detail dict. No second fetch.
- `model_capacity(card)`: the smallest positive limit
  among the known spellings (`max_model_len`,
  `max_tokens`, `max_output_tokens`,
  `max_completion_tokens`, `max_context_length`,
  `context_length`, `context_window`, `n_ctx`), on the
  card or one level into its `meta` / `limits` objects.
  None when the lane reports no limit.
- The ask's effective budget is `min(setting,
  capacity)` when a capacity is reported, else the
  setting whole — computed BEFORE the send from the
  lane's own report. The setting remains the operator's
  ceiling; there is no retry at a smaller budget. The
  budget `{setting, effective, capacity}` rides the
  meta and done events and the persisted thread record;
  the panel keeps the last ask's budget from the meta
  event and the Chat max tokens caption states the
  effective budget beside the setting when they differ
  ("the lane reports a capacity of N for this model, so
  asks send M; your setting stays the ceiling").
- The server's own words: `server_error_text` pulls
  the explanation out of an error body (an OpenAI-shaped
  error object's message, then a string error, then a
  message / detail field, then the body itself, capped
  at 300 chars). The streamed path's `_StreamRefused`
  now carries status + words instead of discarding the
  body; the whole-path fallback catches HTTPError ahead
  of the generic OSError and formats the refusal through
  `http_error_line` — "the model did not answer (HTTP
  400: <the server's words>)." A 400 still refuses the
  act; it just refuses in the server's words.

**Grades, honestly.**
- Suite: three new chat fixtures — (a) capped lane
  reporting `max_model_len: 1024`, 400ing above it: the
  ask succeeds, the turn body carries max_tokens 1024
  (the talk body still 32), meta/done/record carry
  budget {8192, 1024, 1024}, and full-block probe parity
  on the lane block still holds; (b) no-capacity lane:
  budget {8192, 8192, null}, the turn goes out at 8192 —
  prior behavior stands; (c) silent-cap lane (refuses
  above 1024, reports nothing): the refusal line
  contains the server's sentence verbatim and not the
  bare "Bad Request", exactly 3 POSTs (talk + both ask
  transports, none at a reduced budget), no thread
  record. Full-suite tally in the ship record.
- The box's live /v1/models payload was not re-read
  from this VM (no lane stands here); `max_model_len`
  rests on the tessera FEATURE-MAP's live exercise,
  recorded above. If the box's server validates
  prompt + budget against the window rather than the
  budget alone, a clamped ask could still 400 — and
  will now say so in the server's own words instead of
  a bare reason phrase.
- QML rendering: UNVERIFIED until the founder's box, as
  every wave before; the QML load gate passes on the
  edited panel (the suite carries it).

## The install state is data — v0.4.7 (2026-12-03)

Root, established by the Preflight state crew's recon:
Preflight could not read the Forma panel's install state
because the state did not exist on disk. bin/forma-install
wrote install.json only at the END of a successful build;
a failed build persisted nothing; the panel's "installing
forma at the pinned commit" banner was an in-memory string
gated on the process object. Any surface that wanted the
state — Preflight above all — was guessing from the
receipt's absence.

- **The marker pair (both install verbs).**
  bin/forma-install writes `install-inflight.json` in the
  state dir — `{startedAt, pin, pid, act: "engine"}` —
  BEFORE the clone/build starts (after the tool checks and
  the state dir's mkdir; a new act first removes the prior
  failure record). On success the marker is removed as the
  receipt lands. On ANY failure past that point, fail()
  converts the marker into `install-failed.json` —
  `{failedAt, pin, error}` — which stays until the next
  install act starts. A failure BEFORE the marker (no jq,
  no git, no cargo) has no state to persist into and stays
  stdout-only: cargo missing still grades absent, never
  failed. bin/forma-kernel-install carries the same
  discipline with its own pair
  (kernel-install-inflight.json / kernel-install-failed.json,
  act: "kernel"); its pre-marker refusal is the unpinned
  lock, verified before the act starts.
- **The probe reports it.** The `install` block gains
  `state` ∈ {absent, installing, installed, failed} +
  `since` (the marker's startedAt / the failure's
  failedAt / the receipt's builtAt) + `error` (the failure
  record's line, else null); the `kernel` block gains the
  same three. Precedence: marker > receipt > failure — a
  refresh in flight over a standing install reads
  "installing", and a failed FIRST install reads "failed",
  not "absent". Additive only: every prior field keeps its
  meaning (installed still requires the receipt + binary +
  a live `forma version`). Facts only: a marker whose pid
  is long gone still reports "installing" with its
  startedAt — staleness GRADING is the consumer's act
  (Preflight's half of this wave), never the probe's. The
  State tab's verdicts gain the in-flight and failed lines,
  and the footprint names the four marker/failure files.
- **The panel reads the same state.** Probe.qml gains
  installState / installInFlight / installFailed /
  installSince / installError (+ the kernel views). The
  Server tab seats two boxes beside "Forma is not
  installed": "Forma is installing" (visible whenever the
  marker stands — a panel REOPENED mid-install lands here
  from the file, whoever started the build) and "Forma
  install failed" (the record's error line verbatim, the
  retry in the operator's hand); the header line reads
  "installing since <time>" / "install failed" ahead of
  "not installed". The not-installed box yields to both.
- **A second root, found in the same fence:** the Install
  button never started the verb. installProcess declared
  no command and root.install() set `running` on the
  command-less Process — the banner was the act's only
  product, which is why a box could sit at "installing"
  forever with no build running and nothing on disk.
  root.install() now binds
  `installProcess.command = [root.installPath]` first
  (the ctl()/runForma() pattern), pinned by a structural
  test.
- Fixtures: a cargo wrapper that snapshots the state dir
  mid-build proves the marker precedes the build and names
  the act; a refusing cargo proves the failure record
  (error line, marker gone, no receipt); a failed refresh
  keeps the prior receipt; probe fixtures cover absent /
  installed (since = builtAt) / installing / stale marker
  (still installing, its age is the since) / failed (error
  verbatim) / marker-outranks-receipt; kernel fixtures
  cover the same cycle plus the pre-marker boundary (an
  unpinned lock persists nothing) and a smoke failure
  converting after the marker. Suite green in tree and
  from a fresh clone (tallies in the ship commit); the
  QML load gate stays green on the edited panel.
- QML rendering: UNVERIFIED until the founder's box, as
  every wave before. The panel-reopen behavior is proven
  at the data layer (the probe reads files, not a panel
  instance) and pinned structurally in the panel source.

## Streamed docs + the verdict line's one channel — v0.4.8 (2026-12-03)

Founder box evidence, 2026-12-03 ~04:40 PT (forma
0.4.4): two state-reading defects in one sitting. The
Docs tab rendered its buttons and the "README.md — from
the installed tree" label over an EMPTY body. And the
State tab contradicted itself in adjacent lines:
"Plugin update state: Could not check — the check verb
returned no readable result", the Update panel button
greyed, and directly below, "verdict: already current
(0.4.4)".

**Defect 1 — the blank Docs tab.** The fleet Docs
audit drove the real Panel.qml in the qml-rig and
proved the loader chain sound there: `cat` ->
wait-for-end StdioCollector -> docText -> TextEdit
filled with the full README (9,121 chars) and
rendered. The rig's collector is a reimplementation,
so the device blank lives in the REAL Quickshell side
of that chain — the one delivery the rig cannot
reproduce is the single large read. Root, as far as
the evidence reaches: the docs seat trusted one
9 KB delivery to survive a wait-for-end collector
intact, and — independently, by construction — the
seat had NO failure channel at all: cat's stderr was
uncollected, its exit unchecked, an empty result
indistinguishable from an empty document, so whatever
the device did, the surface's only possible answer
was silence. The fix removes the giant read instead
of debugging the collector from here:

- New verb bin/forma-doc: reads ONE of the closed
  shipped-doc set (README.md, BUILD.md,
  docs/HARVEST-VERDICT.md — nothing outside the tree
  is reachable) and streams it as JSON-lines records
  in the forma-chat event discipline: begin, chunk
  (at most 1024 chars, line-boundary splits, a longer
  line hard-split), done {bytes, chunks}; a missing
  or unreadable file is ONE error record naming the
  file and the OS error. Records carry the read's
  sequence number.
- Panel: docProcess is a SplitParser feeding
  onDocEvent; chunks append only when their seq is
  the current read's, so a reselect can never
  interleave two documents. A reselect while a read
  is in flight QUEUES (docPending) and starts when
  the running read actually ends — the panel never
  kill-and-restarts in one breath (a running=false ->
  true toggle in the same breath dropped the start
  outright under the rig's Process, whose running
  flag clears only when the kill lands; the pending
  shape is safe on both implementations). An error
  record lands its named reason in the tab; a done
  with zero bytes shows "<name> is empty in the
  installed tree"; a stream that ends with neither
  record is named by the stream-end guard. No path
  leaves the tab silently blank.

**Defect 2 — the self-contradicting State tab.**
Two roots, both proven:

- (a) The check verb could die without printing.
  bin/forma-update-check's contract is one JSON
  object on stdout on every path, but the clone
  fallback's shutil.rmtree / os.makedirs were
  unguarded: an OSError there raised out of check()
  and the process exited 1 with ZERO stdout bytes
  (reproduced against the pre-fix bytes: a state
  dir under a regular file gives an 18-line stderr
  traceback and empty stdout; the panel's synthetic
  "no readable result" was the only report that
  evidence allowed). Fixed: the clear/create steps
  degrade into the (False, action, error) result,
  and main() wraps check() so ANY unexpected failure
  still prints exactly one JSON object — state
  unknown, the failure named — and persists it.
  The panel also keeps the verb's stderr tail
  (updateCheckDetail) beside a failed check, so
  when the generic line does appear, its evidence
  rides with it.
- (b) The verdict line had two channels and no
  precedence. The identity line read the session
  check; the verdict TextEdit fell back to
  probe.cfgLastVerdict — the persisted lastVerdict
  written by bin/forma-update (an earlier APPLY
  act) — so a fresh failed check never displaced a
  stale currency claim. Fixed: verdictLine() is the
  one channel. A check run this session outranks
  the persisted verdict: state unknown -> the line
  says the check could not run, with its reason,
  and claims no currency; a read check -> the apply
  verdict if one followed, else the check's own
  gloss ("check — Up to date (0.4.4)"). The
  persisted verdict shows only before any check
  this session, under a readout that labels it the
  last check this panel ran. The Update button's
  enablement already followed the session check
  and is unchanged.

**Fixtures.** tests/test_forma_state_docs.py +
tests/qml_state_docs_check.py (rig-driven, the
gate's stated-skip discipline when no rig is
reachable; the rig scenarios run against a fixture
tree whose probe carries the box's exact persisted
state — updateState current, lastVerdict "verdict:
already current (0.4.4)"):

- forma-doc: the tree's README streams and
  reassembles byte-exact with every chunk within
  the bound and the done record's bytes/chunks
  agreeing; an unknown name and a missing file each
  produce exactly one named error record; an empty
  file produces begin/done with zero chunks.
- Update-check hardening: clone_or_pull against a
  parent under a regular file degrades instead of
  raising; the full box branch (primary fetch dead
  + clone parent uncreatable) prints exactly one
  JSON object, state unknown, reason naming the
  failure, exit 0.
- Rig scenarios (7): docs (a >9,000-char fixture
  README lands EXACTLY — head and tail markers —
  and BUILD.md and the harvest verdict load
  exactly); docs-missing (the named could-not-be-
  read state); docs-empty (the named empty state);
  docs-reselect (two loadDoc calls back to back end
  on the last selection's exact body — this
  scenario convicted the kill-and-restart shape
  during the build); state-current (verdictLine
  speaks in the check's own words, no persisted
  line leaks in); state-garbage (could-not-run
  verdict, no "already current" anywhere despite
  the probe's persisted verdict); state-stderr.
- Named rig seam (state-stderr): rig_types'
  Process reads only standard output and never
  delivers stderr to a collector, so that scenario
  drives the check with a stderr-dying verb and
  then sets updateCheckDetail the way the real
  shell's stderr collector delivers it, asserting
  the composition. The delivery itself is
  real-Quickshell behavior — the same class of rig
  limit the Docs audit named for StdioCollector.
- The QML load gate stays green on the edited
  panel. Suite green in tree and from a fresh
  clone (tallies in the ship commit).
- QML rendering: UNVERIFIED until the founder's
  box, as every wave before.

## Harness-kit adoption — v0.4.9 (2026-12-03)

The fleet Test Harness Discipline (SOM-DOC-11070,
founder standing order 2026-12-03 ~05:00 PT) lands its
reference application here. The discipline's H2 rule —
a press must provably reach its verb — was convicted
on this panel (v0.4.7's second root: the Install button
set running on a command-less Process), and until this
version the suite's actuation evidence was the
structural assertion that the binding text exists. That
assertion is the floor, not the proof.

- tests/test_harness_kit.py generalizes the install
  actuation test onto the shared kit
  (qml-rig/harness_kit.py): the floor through
  kit.assert_command_bound; the proof through kit.drive
  — the real Panel.qml loaded under the rig from a
  fixture copy of this tree whose bin/forma-install is
  a stub, install() invoked on the root, the stub's
  side-effect file asserted on disk via
  kit.assert_side_effect.
- The negative control rides in the same file: a
  fixture copy with the command binding stripped (the
  pre-v0.4.7 shape) driven identically must actuate
  NOTHING — no side effect. H6's pair, carried as a
  test: absence on the broken shape, presence on the
  shipped one.
- No panel code changes in this version; the change is
  the suite's evidence standard. Suite tallies and the
  fresh-clone proof ride the ship commit.
- QML rendering: UNVERIFIED until the founder's box,
  as every wave before (H9 — rig proof stated as rig
  proof).

## The Blender lane joins the chat — v0.5.0 (2026-12-03)

The founder's order (2026-12-03 ~05:09 PT): "we should
tie blender to tessera model — and the python blender
gateway." Until this version the geometry loop was
split: the chat's geometry proposals (SOM-DOC-11018)
were design cards stating what the Blender lane WOULD
invoke, and the lane itself (bin/forma-blender + the
Python gateway asset) was reachable only from the CLI
and the Script tab. The model now has the gateway as
its hands — behind the operator's tap, which is the
whole design.

- The consent gate is unchanged in kind and extended in
  reach: the model proposes, the operator's tap
  executes, the model never executes anything itself
  (the 11018 discipline, verbatim). A geometry proposal
  may now carry a pipe script of its own
  (_validate_proposal: a present, non-blank string is
  kept; anything else is no script). The card offers its
  "Assemble in Blender" press ONLY when a script is
  actually there; a card without one says so on its face
  and offers no press.
- bin/forma-chat gains the verb `assemble <record-id>
  <index>` — no --script: the proposal carries the
  script, which is what makes the card executable at
  all. The tap runs the two shipped lanes, consumed as
  they stand (no new geometry machinery): stage 1,
  bin/forma-run eval on the proposal's script (the
  engine receipt, persisted in runs/ like any panel
  run); stage 2, bin/forma-blender --glb on the derived
  GLB (the Python gateway assembles it; its envelope
  carries Blender's own counts). run still refuses
  geometry by kind — the refusal now names the Assemble
  tap as the kind's execution path.
- The run's receipt gains the proposal's thread
  reference before the gateway runs (a top-level
  "proposal" object on runs/<stamp>.receipt.json:
  {record, index, ask, label, kind, surface, via}) —
  which proposal, which ask produced it. The annotation
  is best-effort like forma-run's own receipt write;
  the thread note is the act's own record.
- The outcome lands IN THE THREAD as a typed note
  (body: assembledFor/index, action "assemble", receipt,
  glb, png, forma measures, blender counts). Its text:
  "assembled in Blender (chat proposal tap) — <label>",
  the engine's verdict line ("forma (engine receipt):
  volume <v> · watertight <yes/no> · <n> verts / <m>
  faces" — only the clauses the receipt states), the
  gateway's line ("blender (gateway): ASSEMBLED · <k>
  mesh · <n> verts / <m> faces"), then the deltas named
  the way the box run read them: "faces agree: 144 =
  144" / "faces differ: forma X · blender Y · Δ ±N",
  and for verts "forma A (welded) · blender B (split at
  seams) · Δ ±N" when they differ. A count one side did
  not report gets no delta line.
- The render shows through the 0.4.5 image discipline:
  the note body carries the gateway envelope's own png
  field — the one image path, never a reconstructed
  runs/ path — the thread delegate renders it inline
  (file:// + path + "?run=" + chatImageNonce, cache off,
  a failed load falls back to naming the file), and the
  action result feeds the same path into the Script
  tab's SEE block (finishAssembleImage reads r.png,
  the envelope's named field only).
- Failure at any stage lands in the thread as its
  named refusal (body: assembleRefusedFor/index, stage,
  reason): "assembly refused at the engine stage — …" /
  "assembly refused at the gateway stage — …", with
  Blender's absence named ("Blender absent: …") when
  the gateway's error says the binary is not there or
  cannot be started. A refusal never marks the proposal
  assembled — thread_items annotates `assembled` from
  success notes only — so the tap stays pressable after
  a fix; a second tap after success refuses ("already
  assembled; its receipt is in the thread").
- The model's own instructions move with the lane: the
  system prompt's geometry form gains the "script"
  field and the kinds text now says the Assemble tap is
  the person's, that its receipt returns as a system
  note, and that no assembly may be claimed before one
  does. wouldInvoke's wording drops "not built into
  this plugin" — the lane is built in; it executes only
  on the tap.
- Fixtures (tests/test_forma_chat.py AssembleTests):
  the stub lane (FakeTessera) serves a reply with two
  geometry proposals, one scripted, one not; the stub
  gateway is the suite's fake blender behind
  FORMA_BLENDER_BIN. Proven: tap → both lanes driven
  (the gateway's argv log carries the shipped scene
  asset) → thread record with both counts, agreeing
  deltas, the image field (a real file on disk), and
  the receipt's proposal reference (record/index/ask);
  no-script card → no execution at either lane, no
  note; gateway failure (FAKE_BLENDER_FAIL) → named
  gateway refusal, no success-dressed note, proposal
  unmarked, retry after the fix assembles; engine
  failure (FORMA_FAKE_FAIL) → named engine refusal,
  gateway never reached; Blender absent (seam pointed
  at nothing) → "Blender absent" in the thread.
- The press itself is proven in the rig
  (tests/test_forma_assemble_actuation.py, the H2 pair
  on the harness kit): floor — the assemble binding is
  in the shipped QML; proof — Panel.qml driven from a
  fixture copy with a stub forma-chat, assembleProposal
  invoked, the stub's argv record on disk reads
  "assemble rec-fixture 0"; negative control — the
  binding stripped, the same drive actuates nothing.
  The QML load gate stays green on the edited panel.
- Named for v2, not built: assembling a KERNEL-lane
  derivation from a chat card (the gateway fed by the
  bridge's GLB, with the two-engine agreement verdict in
  the note); placement/scene direction on the card (the
  gateway's scene is the shipped asset's fixed frame
  today); an assembly's re-render at a chosen size.
- QML rendering: UNVERIFIED until the founder's box,
  as every wave before (H9 — rig proof stated as rig
  proof). Suite tallies and the fresh-clone proof ride
  the ship commit.

## Widgetized facts — v0.5.1 (2026-12-03, SOM-DOC-11054 §11)

Founder (2026-12-03 ~05:27 PT): widgetize the panel —
its facts as widgets, the render widget showing the
picture itself in a module, and the previous inputs as a
list widget. (Sequencing: this tranche was built while
v0.5.0 was in flight in the same tree; it ships after it
as 0.5.1, per the note f9d2b15 left for it.)

```mermaid
flowchart LR
    PROBE["bin/forma-probe<br/>tessera / install / latestRun blocks"] --> DECL["chat-surface.json<br/>container.widgets (5)"]
    DECL --> STRIP["container strip + board cards<br/>containerlib resolves, grades ride"]
    PROBE --> W1["widgets/latest-render.qml<br/>the picture itself"]
    PROBE --> W2["widgets/recent-runs.qml<br/>the list, read-only"]
```

DECLARATIONS (chat-surface.json `container.widgets`, the
fleet grammar — W2's closed types, W4's source grammar,
read by containerlib exactly as the board reads its own):

- `lane` — state, `verb:somacomarchy.forma/forma-probe:tessera.state`.
  Gloss: "Tessera lane state — whether the local model
  can be talked to". The face is the lane's own word
  (serving / unreachable-model / down).
- `install` — state, `verb:...:install.state`. The face
  is the 0.4.7 state word (absent / installing /
  installed / failed) — a failed install reads "failed"
  on the widget, the error line itself stays the
  probe's/panel's.
- `latest-run` — state, `verb:...:latestRun.verdict`.
  The newest receipt's verdict sentence; no runs grades
  absent, "none recorded" (W5).
- `latest-render` — file form, `widgets/latest-render.qml`.
- `recent-runs` — file form, `widgets/recent-runs.qml`.

THE PROBE'S RUNS BLOCKS (additive): `latestRun`
{stamp, at, subcommand, ok, ms, verdict, render, draw,
script, receipt}, `recentRuns` (the same objects,
newest first), `runsBound` (8). Read from every runs
root the run lane writes — the runsDir setting's folder,
the output root ~/Forma/runs, the state dir's runs/ —
merged newest-first BY RECEIPT NAME (a stamp is its
time; mtime scrambles same-tick writes and copies),
deduped by name, so the blocks stay true across the
runs-root move. The verdict sentence is the verdicts
section's own; `script` is the run script's first line
(80-char cap) read from the receipt's named script file;
`render`/`draw` are the envelope's own fields, never a
reconstructed path. An unparseable receipt is skipped.

THE RENDER MODULE (founder's sharpening: "the widget
can show the images in a module"): latest-render.qml is
a content widget, not a face — card hosts render the
picture itself. It polls the probe (its own tree's,
resolved from the file's URL — the panel's seam) and
shows latestRun's render (or draw) file in an Image,
cache off, the run's stamp riding the source as the
cache-bust, so a new run's picture replaces the old one
in place. An image the host cannot load falls back to
naming the file. Face hosts read its title/detail (the
verdict line).

THE LIST (founder's addition: "the previous inputs can
be in a list widget to be rerun"): recent-runs.qml
renders recentRuns as rows — time, verdict line, script
summary, newest first — with the bound stated on its
footer. READ-ONLY, named here and on the widget's own
face: the widget language's list form (the W10 file
form) carries no per-item action channel back to the
panel, so no rerun action is declared and nothing in
the file executes a run. Rerun belongs to the panel
(the in-panel history list is a separate crew's build);
if a per-item action form is ever specced into §11, the
declaration gains the rerun as a REFERENCE to the
panel's run act — never a widget-side execution.

FIXTURES (tests/test_forma_widgets.py): the probe
blocks (null on fresh state; newest-first; the
output-root merge; the bound at 10 receipts; a failed
run's verdict verbatim); the declarations through
containerlib (shape clean, sources checked against this
tree, file entries present); resolution against a
fixture probe state through a fixture plugins dir (lane
down in its own words, install failed reading "failed",
the latest verdict on the face, no-run grading absent);
and the rig (harness-kit drive, fixture tree copy with a
stub probe): the render module's Image reaches Ready on
a fixture PNG with the verdict as its detail, an
unloadable render names its file, the list renders
three rows newest-first with the failed run's row
carrying its script summary. QML rendering on the
founder's box stays UNVERIFIED, as every wave.

## The run preview window — v0.5.2 (2026-12-03)

Panel-details item 1 (founder, 2026-12-03 ~05:25 PT: "we
need to update the panel for a lot of details — auto open
in preview window — etc."). Until this version a finished
run's render existed in exactly one seat: the Script tab's
SEE block, in the tab, at the tab's size — the operator
still had to go and look at the panel to see the model.
Now the run comes to the operator.

- A second FloatingWindow owned by the panel (not a tab
  swap — the operator keeps their place): the run's render
  large, the verdict line, the script that made it, the
  artifact names, and two acts — Open runs folder (xdg-open
  on the artifacts' own directory, read from the envelope's
  paths) and Close (Esc too). It opens on completion of a
  run the operator triggered from this panel:
  finishRunPreview is called ONLY from runProcess's three
  terminal branches, so probe/check refreshes and other
  background acts can never pop it. A failed or unreadable
  run still builds its state — verdict plus the named
  no-image state — never a blank frame.
- One state, two seats: finishRunPreview builds the
  preview state from the same envelope finishRunImage
  reads, so window and tab cannot disagree about a run.
  The image is the envelope's named file only — render,
  else draw, else an assembly's png (the Blender tie-in's
  shape, whose counts the verdict line also carries when
  present) — with the SEE block's cache discipline (per-run
  nonce in the source, cache: false).
- The verdict line's measures are the envelope's own:
  bin/forma-run now names the run's measures at the top
  level (volume / watertight / verts / faces, parsed from
  the run's stdout by the same parser the kernel lane
  grades against; present only when the stdout carried
  them — an eval's --json Observation does), so the
  persisted receipt carries them and no consumer
  reconstructs numbers from the raw stdout tail. The
  panel's fallback is the kernel block's forma measures;
  a run with neither shows its head line and artifacts.
- The setting is forma-state's previewAutoOpen (bool,
  default true), seated as the Preview checkbox beside the
  other Server settings: "Preview: auto-open on run". Off
  leaves the render in the Script tab only (v0.4.5
  behavior); the state is still built, and the Preview
  press beside the SEE block opens the window for the
  latest run on demand.
- The panel keeps its own record of the window's openness
  (root.previewOpen, set by the open acts, cleared by the
  window's visible change however the shell closed it).
  Rig seam, named: the qml-rig's FloatingWindow stub is a
  real QtQuick Window whose visible property does not flip
  under the offscreen platform (proven by direct
  setProperty), so tests/qml_preview_check.py grades the
  panel-side record plus the window's full content state;
  the window's actual appearance is the real shell's
  behavior — QML rendering UNVERIFIED until the founder's
  box, as every wave before.
- Fixtures: tests/test_forma_preview.py — the setting's
  default/round-trip/refusal, forma-run's measures field
  (an Observation-shaped fake eval; absent, never invented,
  when the stdout carries none), structural pins on the
  wiring, and four rig scenarios (image at Ready with the
  verdict matching the receipt; no-image named state with
  the verdict intact; setting-off suppression + demand
  open; close + demand reopen). The fake-forma fixture
  gains an opt-in Observation stdout (FORMA_FAKE_OBSERVATION,
  default off — no existing fixture changes shape).

## Run history with rerun — v0.5.3 (2026-12-03)

Panel-details item 2 (founder, 2026-12-03 ~05:28 PT).
The runs folder has always kept every run's receipt;
until this version the panel showed only the latest.
The history was on disk and unreachable from the
surface that made it.

- bin/forma-history (new, read-only): reduces the runs
  root's persisted receipts — resolved exactly as
  bin/forma-run resolves the root — to rows {stamp, at,
  subcommand, ok, ms, verdict, script, image, kernel,
  receipt}, newest first, bounded (default 20). The
  verdict line is the preview's composition from the
  envelope's own fields (head + measures + kernel
  verdict). The script is read back from the file the
  receipt names (bounded); a run whose script file is
  gone keeps its row with script null — its verdict is
  still history; it simply cannot rerun. A receipt that
  does not parse is counted in "unreadable" and skipped,
  never dressed as a run; an absent runs root is an
  empty history, not an error.
- The Script tab's Previous runs section lists the rows
  (time + verdict in mono, the script's first line
  beneath), refreshes on panel open, after every run the
  panel finishes, and on its own Refresh press; the
  empty state is named ("no previous runs yet — ...").
- Rerun: the press puts the row's stored script in the
  editor (the operator sees exactly what is about to
  run) and executes it through the panel's own runForma
  with the row's subcommand and kernel flag — the rerun
  reproduces the original act as a NEW run: new stamp,
  new receipt, new artifacts; the listed run's files are
  never touched (augment-only). The finished rerun rides
  runProcess's terminal branches, so the SEE block, the
  preview window (auto-open setting included), and the
  history list all treat it as any operator-triggered
  run. The press is disabled while a run is in flight or
  when the row has no script.
- Fixtures: tests/test_forma_history.py — the verb
  against planted receipts (order, verdict composition,
  kernel flag, failed runs, missing script, unreadable
  counting, empty/absent root, limit), structural pins,
  and the H2 actuation proof through the shared harness
  kit: stub forma-history + stub forma-run in a fixture
  tree, loadHistory() + rerunRun() driven on the real
  Panel.qml's root, the stub verb's argv asserted on
  disk with the stored script inside it; a scriptless
  row actuates nothing.

## The visual pass — v0.5.4 (2026-12-03)

Panel-details item 3 (founder, 2026-12-03 ~05:28 PT:
"we can make the panel a lot prettier"). LCARS-HEX
grammar under the standing visual law, LOOKS ONLY:
no control, binding, or behavior changed — the suite
pins the panel's function and Process inventories
identical to the pre-paint bytes (tests/
test_forma_visual.py), and the whole fleet suite
re-ran green on the painted tree.

- One shared hex mark (component HexMark, a drawn
  hexagon): seated beside every tab on the rail and in
  every section label. Gold #C9A227 ONLY where gold is
  lawful — the active tab's seat (selected) and the
  header hex (live, pre-existing); section labels are
  matte by construction (active: false). The pass added
  no other gold site; the suite counts the literal's
  occurrences (the fourth is the chat proposal's
  pending marker — in-flight gold, pre-existing, the
  chat crew's).
- Every section (18 GroupBoxes) carries a subdued dark
  matte surface (#12181d, border #2a3238) under a
  hex-headed label; the GroupBox title properties stay
  — the label is their painted form.
- Mono for data: the run output and the preview
  verdict join the script editor, the artifacts, and
  the history rows in monospace; prose stays
  proportional.
- Evidence: rig renders of every tab + the preview
  window, before (v0.5.3 bytes) and after, produced by
  tests/qml_tab_render.py against a fixture install +
  receipts and READ before shipping — every tab
  renders the same content and controls with the motif
  carried; no tab renders worse. Archived at
  qml-rig/renders/forma-0.5.3-before-*.png and
  forma-0.5.4-after-*.png. The rig's stub Controls
  chrome (light buttons) is the rig's theme, not the
  panel's paint; the shell's real rendering stays
  UNVERIFIED until the founder's box, as every wave.

## The token meter — v0.5.6 (2026-12-03)

Founder, 2026-12-03 ~06:11 PT: "can it calc the token
size in real time in a widget and show it". The window
arithmetic the ask already does (v0.4.6/v0.4.10) becomes
visible BEFORE the send, in the panel and as a widget —
computed by the same code, never a second estimator.
Version note: 0.5.5 is held by the runs-folder crew's
unpushed build (per the 8744015 landing note), so the
meter ships as 0.5.6, on top of that crew's Infomarchy
phase-4 commit — whose window-pressure projection reads
the same budget this section's estimate verb prices.

- ONE ARITHMETIC. bin/forma-chat's inline budget block
  is extracted into compute_budget(messages, capacity,
  setting) -> (budget, overflow); verb_ask and the new
  estimate verb both call it. forma-chat estimate
  [--script TEXT] [--port N] [draft...] assembles the
  messages an ask WOULD send (the panel's script, the
  thread at the standing history depth, the draft as
  the ask — empty prices the surface as it stands) and
  prints one JSON object: {surface, promptEstimate,
  threadEstimate, capacity, effective, setting,
  headroom, overflow, floor, margin, model, port,
  answering}. The lane is read lightly — health + the
  model card, GETs only; the talk check is a send and
  stays the ask's. A lane that cannot be read, or a
  card stating no window, yields capacity null: the
  unknown is reported as null, never invented.
- THE METER. A mono caption directly under the Chat
  tab's ask row (objectName chatMeter), fed by
  estimateProcess running the estimate verb: "token
  meter: prompt ~N of M window · ~K left for the
  answer". It reprices on the draft's text-changed
  signal (350 ms debounce), on script edits, on the
  settings spinboxes, on probe landings (the probe's
  20 s cadence is the standing refresh), on open, and
  after each completed ask. The estimate runs only
  once a probe has landed — no landed verdict, no
  price; the landing itself schedules the first one.
  (That gate is also what keeps the panel from calling
  forma-chat autonomously in a probe-less fixture,
  which the Assemble actuation proof's negative
  control measures.) Overflow — the pre-send
  refusal, made visible early — states itself in words
  with the ask's own numbers and paints in the chat's
  existing failure red #c0392b (no new gold; the gold
  count stays 4). A landed estimate that no longer
  describes the draft reads "· remeasuring…". A down
  lane outranks the numbers: the meter names the lane
  state and shows none.
- THE WIDGET. bin/forma-probe gains the additive
  tokenPressure block {promptEstimate, capacity,
  headroom} — forma-chat estimate with no draft,
  reduced; nulls ride through honestly, and any
  failure of the read leaves the whole block null.
  The registration declares token-pressure (count,
  verb:somacomarchy.forma/forma-probe:tokenPressure.headroom):
  the headroom is the pressure's bottom line, and with
  no stated window the count reading grades unknown —
  the named unknown, not a number.
- Fixtures: tests/test_forma_chat.py
  EstimateAgreementTests (the estimate's numbers equal
  the ask's recorded budget EXACTLY for identical
  inputs, and the estimate sends nothing — zero POSTs,
  not even the talk check; draft growth and thread
  growth both move the estimate),
  EstimateOverflowTests (overflow stated pre-send with
  the ask's numbers on the 768 window),
  EstimateUnknownTests (lane down -> capacity null),
  EstimateNoCapacityTests (card without a window ->
  null, setting whole); tests/test_forma_widgets.py
  TestProbeTokenPressure (the block, no-lane and
  stated-window) + the declaration/resolution rows
  (no-lane resolves token-pressure to the unknown
  reading); tests/test_forma_meter.py structural pins
  + tests/qml_meter_check.py rig scenarios (standing
  numbers + the draft reprice through the field's own
  signal, overflow face + red, no-capacity wording,
  lane-down naming with no numbers). The visual pass's
  behavior inventory (tests/test_forma_visual.py) is
  re-pinned at this landing: +4 meter functions,
  +estimateProcess — a behavior addition, stated as
  one, not smuggled under the paint's pin.
