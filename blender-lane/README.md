# forma-blender scene — the Blender lane

Forma's third surface for a derived solid: **Blender itself**,
in the kernel-beside-host topology (SOM-DOC-10905) — the host
assembles what the lanes derived, and its own mesh count is
the receipt that the GLB seam carried the geometry whole.

```
runs/<stamp>.glb ──► bin/forma-blender
                         │ blender --background --python
                         ▼
              forma_blender_assemble.py ──► headless Blender
                         │   (import GLB · frame camera ·
                         │    sun + world · Cycles render)
                         ▼
              ASSEMBLED line: meshes · verts · faces · PNG
```

## The seam

- **One asset, one verb.** `forma_blender_assemble.py` is the
  whole scene: it imports the GLB into an empty factory scene,
  frames a camera on the combined bounding box, lights it
  (one sun, a dim world), renders 960×960 Cycles at 32 samples,
  and prints exactly one `ASSEMBLED` line with the imported
  mesh stats. `bin/forma-blender` is the thin wrapper that
  resolves the GLB (a fresh eval, an explicit path, or the
  newest run's), finds the run's receipt, invokes Blender, and
  prints one typed JSON envelope carrying both sides: forma's
  measured receipt and Blender's ASSEMBLED line.
- **Blender is the box's software, never this plugin's.**
  The lane names its absence and stops (`blender` not on
  PATH); installing system software is Preflight's heal lane,
  not a plugin verb's.
- **The panel never executes this lane.** The chat surface's
  geometry proposals still only *state* what the lane would
  invoke (SOM-DOC-11018); running it is a terminal act —
  `bin/forma-blender`, or the fleet CLI's
  `somacomarchy forma --blender`.
