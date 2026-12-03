# forma-og-bridge — the kernel lane

Forma's second derivation lane: the OpenGeometry kernel
(harvested with Ploterr, SOM-DOC-10902) sitting **beside** forma
the way it sits beside Blender in the kernel-beside-host
topology (SOM-DOC-10905) — records in, a receipted derivation
out, the host none the wiser about the kernel's internals.

```
Forma-Pipe script ──► bin/forma-run (translator, v1 box family)
                         │ recipe JSON (stdin)
                         ▼
                    forma-og-bridge ──► OpenGeometry kernel
                         │                (cuboid / boolean /
                         │                 validity / measure /
                         │                 tessellate)
                         ▼
              receipt JSON: volume · area · bbox · valid ·
              closed · tessellation counts · GLB
```

Forma keeps its native engine and its receipts. A run made with
`forma-run eval --kernel` derives the same script through both
engines; the run receipt carries **both** lanes' measurements
and the agreement verdict. The exercise that admitted this lane
is the comparison itself — the battery and its agreement table
are recorded in the plugin's BUILD.md (v0.4.0 section).

## The seam

- **Process boundary.** The bridge is a one-shot binary: one
  recipe JSON on stdin, one receipt JSON on stdout, a GLB file
  at the path the recipe names. No linking into the panel's
  Python verbs, no service. (The estate's rederive bridge is
  the precedent: a pinned process boundary.)
- **The translator is the binding layer** (SOM-DOC-10902 §7
  named this seam: a per-class translator from the record to a
  kernel recipe). It lives in `bin/forma-run` and speaks v1 of
  the box family only:
  - `box(sx, sy, sz)` base, with `at=(x,y,z)` / `z0=` placement
  - `shell(t, open_top=…)` as the first op (forma's shell on a
    box is a bbox-scaled cavity subtraction; for an axis-aligned
    box that is exactly outer − inset cuboid, which is the
    recipe the bridge executes — proven, not assumed: see the
    battery in BUILD.md)
  - `cut(box(...))` (also spelled `sub` / `diff`), box cutters
    only, `at=` placement
  - `mat(...)` / `color(...)` are noted and passed over — they
    carry no geometry
- **Refusals are the contract's other half.** Anything outside
  v1 is refused for the kernel lane, with the reason, never
  silently approximated:
  - `bevel(...)` — the kernel's modifying set is boolean-only;
    there is no chamfer/fillet op to translate to
  - non-box bases and non-box cutters (a kernel cylinder is
    analytic; forma's is a 32-segment polyhedron — a
    representation divergence, not a translation)
  - `add` / `intersect`, transforms, patterns, multi-statement
    scripts, non-literal arguments, shell on a compound shape

## License route

The kernel is **MPL-2.0**, verified at the pin (LICENSE.md at
61c05b1 is the full MPL-2.0 text; the crate manifest declares
`license = "MPL-2.0"`; holder of record: the OpenGeometry
contributors / OpenGeometry-io). Founder ruling 2026-11-21
(SOM-DOC-10902 §2, §5) accepts MPL-2.0 for this kernel as a
**pinned Cargo git dependency**: posture WRAP, DON'T FORK —
depend on it unmodified, never vendor, never modify their
files. This crate does exactly that:

- `opengeometry = { git = "https://github.com/OpenGeometry-io/OpenGeometry.git", rev = "61c05b12790a534dbb3c7a8a94fd4f9d98ffac07" }`
  (crate version 3.0.1; `Cargo.lock` committed, and
  `bin/forma-kernel-install` verifies the lock still names the
  pin before it trusts the build)
- The bridge's own code is MIT, a Larger Work under MPL-2.0
  §3.3: it links the kernel as a library and modifies no
  kernel file, so no MPL file carries any obligation into
  this crate.
- The GLB writer is ours: the kernel's exchange surface is
  STEP/IFC-out only with no importer (SOM-DOC-10902 §7), so
  the bridge tessellates and writes binary glTF itself.

## Install

`bin/forma-kernel-install` (mirrors `bin/forma-install`):
copies this crate into the plugin state dir's `kernel-src/`,
builds it with cargo (Rust 1.88.0, per `rust-toolchain.toml`),
lays `forma-og-bridge` into the state dir's `bin/`, verifies
the lock pin, smoke-tests a unit box, and writes
`kernel-install.json`. Nothing lands system-wide.
