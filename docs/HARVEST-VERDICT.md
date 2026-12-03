<!-- Ghost Catalog: SOM-DOC-11039 | somacomarchy.forma | SoMaCoSF -->
# The forma harvest verdict, in brief

This is the summary the Forma panel relies on. The full
record is SOM-DOC-11014 (~/workspace/harvest/forma/HARVEST.md);
this file is the named excerpt the Docs seat ships (Panel
Standard DC1), kept short on purpose — where this brief and
the full record disagree, the full record governs.

## What forma is

wrong-nebula/forma: a pure-Rust headless 3D modeling engine
built for agents — a declarative pipe DSL (Forma-Pipe)
evaluated transactionally by a double-precision polyhedral
mesh kernel with strict watertight-manifold CSG. One-shot
CLI (eval / render / draw), a 4-tool MCP server (forma-mcp,
stdio), an opt-in HTTP worker (forma-server). Exports GLB,
faceted STEP, 3MF, STL, OBJ, dimensioned SVG, and zero-GPU
4-view PNG renders.

License: MIT, (c) 2026 wrong-nebula, verified at the pin
this plugin installs: ead121e73d28bb0b7fd02a2b6e63fa5e076fb8.

It is NOT an analytic B-rep kernel: no STEP/IFC import, no
analytic cylinders or NURBS (its own docs say so). Its STEP
export is faceted.

## Q1 — should rederive connect to it?

Verdict: CONNECT, as a complement lane — not as the kernel
of record. The per-class translator gains a second target:
mesh-grade classes emit Forma-Pipe and forma's eval diff
(spatial diff: watertight / genus / volume / bbox) lands as
a witness receipt. Faceted geometry would lower the fidelity
Route B rests on (analytic AP214 receipts), so OpenGeometry
remains the derivation kernel of record for analytic and
IFC-grade classes.

## Q2 — should halls be built in it?

Verdict: YES, as the geometry authoring layer. The hall
stack had gates, a BOM, and a presentation viewer but no
geometry authoring; forma fills that gap — extrude2d/shell
for the envelope, pattern placement for rack rows, on/align
relational placement, clearance and section checks as gate
evidence — joining at the GLB seam into the existing viewer,
replacing nothing else.

## The honest grade

Exercise is UNVERIFIED: the cloned tree was never run on the
build VM (no cargo there), so every performance number in
the harvest is REPORTED (the author's own benches), never an
estate claim. The first real install — this panel's Install,
on the operator's box — is the acceptance test, and this
panel's run receipts are the first estate-side measurements.
