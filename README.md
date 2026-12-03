# Forma — an Omarchy plugin

The Omarchy panel for forma, the pure-Rust headless 3D modeling engine: install it pinned, run it, and chat with the local model about the geometry, all from one panel.

> **Credit: the engine is WrongNebula's.** The Forma geometry engine is by WrongNebula (@WrongNebula), github.com/wrong-nebula/forma, MIT. This panel is a Somacomarchy wrap around his engine: install, receipts, chat, and lanes are the wrap; the geometry is his.

## Install

```bash
omarchy plugin add https://github.com/SoMaCoSF/omarchy-forma --enable
```

- **Plugin:** `somacomarchy.forma`
- **Version:** 0.5.4
- **Status:** built

QML rendering is unverified until a device install; the panel logic is covered by the test suites in `tests/`, run green from this repo against a fake toolchain. The panel’s first Install runs the pin-verified cargo build of forma itself on your machine.

---
<!-- SOM-DOC-11015-v1.0.0 -->
<!-- Ghost Catalog: SOM-DOC-11015 | Forma panel somacomarchy.forma | SoMaCoSF -->

# Forma — somacomarchy.forma

The Omarchy panel for [forma](https://github.com/wrong-nebula/forma)
(wrong-nebula, MIT): a pure-Rust headless 3D polyhedral modeling
engine built for AI agents — a declarative pipe language
(`box | bevel | shell | cut`), strict manifold booleans, and a
built-in studio renderer, in a ~1.2 MB binary instead of a
headless-Blender stack.

## What the panel does

- **Installs forma, pinned.** One button clones the repo at the
  pinned commit (`ead121e`, v0.4.0) into the plugin's state dir
  and builds it with cargo. Nothing lands system-wide. Refresh
  re-pins and rebuilds; if the installed pin ever drifts, the
  panel says so and offers the refresh.
- **Runs scripts.** Forma's core is a one-shot CLI, so the
  panel is a launcher: paste a Forma-Pipe script, run Eval
  (.glb + JSON spatial diff), Render (.png) or Draw (.svg).
  The script and its artifacts are kept together in the
  runs folder (`~/Forma/runs` by default — the Runs folder
  setting on the Server tab moves it), and every run reports a typed result —
  a failure shows its exit code and stderr, never silence.
- **Sees the run — inline, then in a preview window.** A
  finished run's render shows in the Script tab under its
  receipt (v0.4.5), and since v0.5.2 it also opens in the
  panel's own preview window: the render large, the verdict
  line (volume, watertight, verts/faces — from the run
  envelope's own measures, which `bin/forma-run` names at
  the top level), the script that made it, and the artifact
  names, with Open runs folder and Close. Auto-open fires
  once per run you trigger from the panel, never for probe
  or check refreshes; the **Preview: auto-open on run**
  setting (Server tab, default on) gates it, and a Preview
  press beside the Script tab's render opens the window for
  the latest run whenever you ask. A run with no image
  shows its verdict beside a named empty state — never a
  blank frame.
- **Remembers the runs — and reruns them.** The Script
  tab's Previous runs list shows the runs folder's
  receipts, newest first: each run's time, its verdict
  line, and the script it ran, reduced by
  `bin/forma-history` from the persisted receipts. Every
  row carries a Rerun press: the stored script executes
  as a NEW run (new receipt, new artifacts — the listed
  run is never overwritten), with its original subcommand
  and kernel flag, and lands in the SEE block, the preview
  window, and the list like any run you trigger.
- **Derives through a second engine — the kernel lane.**
  The OpenGeometry kernel (SOM-DOC-10902) sits beside forma the way it sits beside a
  host in the kernel-beside-host topology (SOM-DOC-10905):
  **Eval + Kernel lane** translates the script to a kernel
  recipe (v1: the box family — `box | shell | cut(box)`),
  derives it through the kernel behind the forma-og-bridge
  process boundary, and the run output + receipt carry both
  lanes' measurements and the agreement verdict. Anything
  outside v1 — `bevel`, cylinder cutters, unions, transforms —
  is refused for the kernel lane with the reason, never
  silently approximated. The kernel is MPL-2.0, pinned at
  61c05b1, wrapped unmodified as a Cargo git dependency
  (WRAP, DON'T FORK); `kernel-lane/README.md` is the seam's
  full record, and BUILD.md (v0.4.0) holds the two-engine
  battery that admitted the lane.
- **Assembles in Blender — the Blender lane.** The tree
  ships the lane's scene as an asset
  (`blender-lane/forma_blender_assemble.py`) behind
  `bin/forma-blender`: a forma GLB — from a fresh eval, an
  explicit path, or the newest run — is imported by the
  box's headless Blender, framed, and rendered, and the
  envelope carries forma's measured receipt beside
  Blender's own `ASSEMBLED` mesh count, the receipt that
  the GLB seam carried the geometry whole. Blender is the
  box's software, never this plugin's: the verb names its
  absence and stops. Running the lane is a terminal act —
  `bin/forma-blender`, or the fleet CLI's
  `somacomarchy forma --blender` — or, since v0.5.0, the
  chat geometry card's Assemble tap (below); the panel
  executes it no other way.
- **Owns the forma-server lifecycle.** forma ships an opt-in
  HTTP worker (`GET /health`, `GET /spec`, `POST /v1/eval`,
  `POST /v1/process`). Start/Stop live here; it binds loopback
  only. The CLI and the `forma-mcp` stdio server (installed
  alongside, for agent clients) do not need it.
- **Reports GPU/CUDA honestly — as status.** Forma is a
  zero-GPU engine: its studio renderer is CPU by design, so
  forma needs no CUDA and this plugin installs none. The panel
  shows the GPU/driver, whether a CUDA toolkit is on PATH, and
  whether the Tessera lane is present, because CUDA on an
  Omarchy box is installed and owned by `somacomarchy.tessera`.
  If a future forma ever needs CUDA, that lane is the route.
- **Chats, surface-aware (SOM-DOC-11018).** The panel carries
  the fleet's native chat call on the forma surface: a
  thread-aware chat with the local Tessera model where every
  ask is assembled from this panel's own state — the current
  script and the latest run receipts — and the model's typed
  proposals (a script for the editor, a forma run, a geometry
  design card toward the headless Blender lane) execute only
  on your tap, through this plugin's own verbs. A geometry
  proposal that carries a pipe script offers an Assemble
  tap: your tap evaluates the script through the engine and
  assembles the derived GLB through the Blender gateway,
  and the ASSEMBLED receipt — both lanes' counts, the
  deltas, the render — lands in the thread; a card without
  a script only states what the lane would invoke. Before
  any ask, the chat
  confirms it can actually TALK to the Tessera lane's
  model FIRST: one `GET /health` on the serve port (the
  fleet's probe contract), the model from `GET /v1/models`,
  then one bounded minimal exchange through the lane's own
  chat path — the lane grades serving only when that
  exchange answers. A down lane refuses the send with its
  named state (lane not standing / no serve process /
  health not answering); health up but the model
  untalkable is the middle state `unreachable-model`,
  refused with its reason; and the route that raises the
  lane is named either way: the Conversation panel, whose
  serve state starts the Tessera server. The serve log's
  recent error lines ride the verdict as a log field —
  beside a serving verdict, never overriding it, and
  quoted in a middle-state refusal. The probe reports the
  same lane block in the same words, so probe, chat and
  panel never disagree.
- **Organized in tabs (SOM-DOC-11039).** Server (the engine:
  install, forma-server, server settings), Script (the editor
  and runs), Chat (the chat call and its settings), State
  (this panel's own truth), Docs (the shipped docs, read
  in-panel). The panel reopens on the tab you left it on.
- **Updates itself — the panel, not the engine.** The State
  tab carries the fleet update contract (SOM-DOC-11016):
  Check reads this panel's repo manifest and reports current
  / available / ahead / unknown; Update (enabled only on
  available) snapshots the installed panel to the state dir,
  clones its own repo, copies it over, rescans and enables,
  and ends with one verdict line. That is a different act
  from Install/Refresh on the Server tab, which rebuilds the
  forma ENGINE at its pin and never changes this panel —
  the two are labeled separately everywhere they appear.

## Settings are panel controls

Server port (default 8791, clear of the Tessera server's 8080),
server workers, strict-by-default for runs, render size,
autostart-server, expanded window, and the runs folder —
all changed in the panel
and persisted by the panel itself (`bin/forma-state`). No file
editing, ever.

## Layout

Machine state lives in `~/.local/state/omarchy/forma/`: the pinned
checkout (`src/`), the built binaries (`bin/`), the install
receipt (`install.json`), panel settings (`ui-state.json`),
the server pidfile/log, and the
kernel lane's own pieces — the bridge crate's build tree
(`kernel-src/`), its binary (`bin/forma-og-bridge`), its
install receipt (`kernel-install.json`). Run records — the
operator's work product — live in the runs folder instead:
`~/Forma/runs` by default (the Runs folder setting moves
it), holding each run's script, artifacts and receipt,
each compared run's kernel GLB (`<stamp>.kernel.glb`), and
the Blender lane's renders beside their GLB (`<stamp>.png`,
or the `--out` path).

## Verbs (bin/)

| Verb | Does |
|---|---|
| `forma-install` | clone at pin + cargo build + receipt (JSON result) |
| `forma-probe` | one JSON status object for the panel |
| `forma-server-ctl` | `start` / `stop` / `status` / `autostart` for forma-server |
| `forma-run` | one CLI run (eval/render/draw) with a typed JSON envelope; `--kernel` adds the second-lane derivation + agreement verdict |
| `forma-history` | the previous runs reduced from the runs folder's receipts: time, verdict line, script, image — one JSON object (read-only) |
| `forma-kernel-install` | build the kernel lane's bridge (kernel-lane/) at the verified pin + smoke + receipt (JSON result) |
| `forma-blender` | assemble one forma GLB in the box's headless Blender via the shipped scene asset (blender-lane/) — one JSON envelope: forma's receipt + Blender's ASSEMBLED line + the PNG |
| `forma-state` | the panel's settings store (`get` / `set`) |
| `forma-chat` | the native chat call on this surface (`ask` / `thread` / proposal taps) |
| `forma-update-check` | the PLUGIN update check: one typed JSON state (SOM-DOC-11016) |
| `forma-update` | the PLUGIN update apply: snapshot → clone → copy → rescan/enable → one `verdict:` line |

## Tests

`python3 -m unittest discover -s tests -v` — the verbs and
the update contract, using a fake toolchain (fake
git/cargo/forma) in place of the real Rust build and a local
bare remote for the plugin's own repo. The kernel lane's
suite (`tests/test_forma_kernel.py`) fakes forma and the
bridge the same way; the REAL two-engine exercise (real
forma 0.4.0 + the real kernel bridge, run on the VM) is
recorded in BUILD.md's v0.4.0 section. The Blender lane's
suite (`tests/test_forma_blender.py`) fakes Blender the
same way — the real assembly is the founder's box grade.
QML device rendering
is UNVERIFIED; see BUILD.md for the full grading.
