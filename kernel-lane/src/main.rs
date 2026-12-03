// forma-og-bridge — the Forma kernel lane.
//! Reads ONE recipe (JSON on stdin) describing a box-family solid in
//! forma coordinates (Z-up, metres, boxes named by size + centre),
//! derives it through the OpenGeometry kernel (MPL-2.0, pinned at
//! 61c05b1, unmodified — a larger work calling a library), and
//! prints ONE JSON receipt: validity, volume, area, bbox, the
//! tessellation counts, and the GLB it wrote.
//!
//! Recipe:
//!   {"glb": "/path/out.glb" | null,
//!    "base": {"size": [sx, sy, sz], "center": [cx, cy, cz]},
//!    "ops": [
//!      {"op": "cut",   "size": [..], "center": [..]},
//!      {"op": "shell", "t": 0.05, "open_top": true,
//!       "size": [..], "center": [..]}   // the plain box being shelled
//!    ]}
//! The translator (bin/forma-run) guarantees a shell op names the
//! plain base box it applies to; the bridge refuses a shell whose
//! named box is not the current solid's bbox, rather than shelling
//! the wrong shape.
//!
//! Receipt (stdout, one line):
//!   {"ok": true, "volume": .., "area": .., "bbox": {"min": [..],
//!    "max": [..]}, "valid": true, "closed": true,
//!    "body_type": "Solid", "verts": N, "faces": M,
//!    "glb_bytes": N | null,
//!    "kernel": {"crate": "opengeometry", "version": "3.0.1",
//!               "pin": "61c05b1…"}}
//!   {"ok": false, "error": "…"}

use opengeometry::brep::{Accuracy, BrepEnvelope, Frame3};
use opengeometry::operations::modifying::boolean::{boolean_brep, BooleanOp};
use opengeometry::primitives::cuboid;
use opengeometry::query::validity;
use opengeometry::tessellation::{measure, tessellate};
use serde::Deserialize;
use std::io::Read;

const PIN: &str = "61c05b12790a534dbb3c7a8a94fd4f9d98ffac07";

fn acc() -> Accuracy {
    // The harvest probe's accuracy set (SOM-DOC-10902 §6).
    Accuracy {
        geometric: 1e-8,
        intersection: 1e-9,
        tessellation: 1e-3,
        exchange: 1e-6,
    }
}

#[derive(Deserialize)]
struct BoxSpec {
    size: [f64; 3],
    center: [f64; 3],
}

#[derive(Deserialize)]
#[serde(tag = "op")]
enum Op {
    #[serde(rename = "cut")]
    Cut(BoxSpec),
    #[serde(rename = "shell")]
    Shell {
        t: f64,
        open_top: bool,
        size: [f64; 3],
        center: [f64; 3],
    },
}

#[derive(Deserialize)]
struct Recipe {
    glb: Option<String>,
    base: BoxSpec,
    #[serde(default)]
    ops: Vec<Op>,
}

fn make_box(id: &str, spec: &BoxSpec) -> Result<BrepEnvelope, String> {
    let origin = [
        spec.center[0] - spec.size[0] / 2.0,
        spec.center[1] - spec.size[1] / 2.0,
        spec.center[2] - spec.size[2] / 2.0,
    ];
    cuboid(
        id.to_string(),
        Frame3 {
            origin,
            x: [1.0, 0.0, 0.0],
            y: [0.0, 1.0, 0.0],
            z: [0.0, 0.0, 1.0],
        },
        spec.size,
        acc(),
    )
    .map_err(|e| format!("cuboid {id}: {e:?}"))
}

fn subtract(a: &BrepEnvelope, b: &BrepEnvelope, id: &str) -> Result<BrepEnvelope, String> {
    boolean_brep(a, b, BooleanOp::Subtraction, id.to_string())
        .map(|r| r.brep)
        .map_err(|e| format!("boolean subtraction {id}: {e:?}"))
}

fn run(recipe: &Recipe) -> Result<serde_json::Value, String> {
    let mut solid = make_box("base", &recipe.base)?;
    let mut current = recipe.base.size;
    let mut current_center = recipe.base.center;
    let mut plain_box = true;

    for (i, op) in recipe.ops.iter().enumerate() {
        match op {
            Op::Cut(spec) => {
                let cutter = make_box(&format!("cutter-{i}"), spec)?;
                solid = subtract(&solid, &cutter, &format!("cut-{i}"))?;
                plain_box = false;
            }
            Op::Shell {
                t,
                open_top,
                size,
                center,
            } => {
                if !plain_box {
                    return Err(format!(
                        "shell op {i}: the current solid is not the plain base box \
                         (translator contract broken) — refusing to shell a compound shape"
                    ));
                }
                if *size != current || *center != current_center {
                    return Err(format!(
                        "shell op {i}: named box does not match the current solid — refusing"
                    ));
                }
                // Inner cavity: inset by t on every walled side. An
                // open top extends the cavity past the top face so
                // the subtraction leaves no top wall (and no
                // coplanar top face).
                // Cavity height: closed shell insets both z faces;
                // an open top insets only the bottom — the cavity
                // spans [min_z + t, max_z].
                let inner_size = [
                    size[0] - 2.0 * t,
                    size[1] - 2.0 * t,
                    if *open_top {
                        size[2] - t
                    } else {
                        size[2] - 2.0 * t
                    },
                ];
                if inner_size.iter().any(|s| *s <= 0.0) {
                    return Err(format!(
                        "shell op {i}: wall thickness {t} consumes the whole solid"
                    ));
                }
                let inner_center = [
                    center[0],
                    center[1],
                    if *open_top {
                        // cavity spans [min_z + t, max_z]
                        center[2] - size[2] / 2.0 + t + inner_size[2] / 2.0
                    } else {
                        center[2]
                    },
                ];
                let inner = make_box(
                    &format!("shell-cavity-{i}"),
                    &BoxSpec {
                        size: inner_size,
                        center: inner_center,
                    },
                )?;
                solid = subtract(&solid, &inner, &format!("shell-{i}"))?;
                plain_box = false;
                current = inner_size;
                current_center = inner_center;
            }
        }
    }

    let v = validity(&solid);
    if !v.valid {
        return Err(format!("derived solid is not valid: {:?}", v.error));
    }
    let m = measure(&solid, 0.001).map_err(|e| format!("measure: {e:?}"))?;
    let tess = tessellate(&solid, 0.001, 1_000_000)
        .map_err(|e| format!("tessellate: {e:?}"))?;

    let mut min = [f64::INFINITY; 3];
    let mut max = [f64::NEG_INFINITY; 3];
    for p in tess.positions.chunks_exact(3) {
        for a in 0..3 {
            min[a] = min[a].min(p[a]);
            max[a] = max[a].max(p[a]);
        }
    }
    let verts = tess.positions.len() / 3;
    let faces = tess.indices.len() / 3;

    let glb_bytes = match &recipe.glb {
        Some(path) => {
            let bytes = write_glb(&tess.positions, &tess.normals, &tess.indices, &min, &max);
            std::fs::write(path, &bytes).map_err(|e| format!("write glb {path}: {e}"))?;
            Some(bytes.len())
        }
        None => None,
    };

    Ok(serde_json::json!({
        "ok": true,
        "volume": m.volume,
        "area": m.area,
        "bbox": {"min": min, "max": max},
        "valid": v.valid,
        "closed": v.closed,
        "body_type": v.body_type.map(|b| format!("{b:?}")).unwrap_or_else(|| "None".to_string()),
        "verts": verts,
        "faces": faces,
        "glb_bytes": glb_bytes,
        "kernel": {
            "crate": "opengeometry",
            "version": "3.0.1",
            "pin": PIN,
        },
    }))
}

/// Minimal binary glTF 2.0: one mesh, one primitive, POSITION +
/// NORMAL + indices, no material. Our own writer — the kernel's
/// exchange surface is STEP/IFC-out only (SOM-DOC-10902 §7).
fn write_glb(positions: &[f64], normals: &[f32], indices: &[u32], min: &[f64; 3], max: &[f64; 3]) -> Vec<u8> {
    let pos32: Vec<f32> = positions.iter().map(|p| *p as f32).collect();
    let mut bin: Vec<u8> = Vec::new();
    let pos_off = 0;
    bin.extend_from_slice(cast_slice(&pos32));
    let nrm_off = bin.len();
    bin.extend_from_slice(cast_slice(normals));
    while bin.len() % 4 != 0 {
        bin.push(0);
    }
    let idx_off = bin.len();
    bin.extend_from_slice(cast_slice(indices));
    while bin.len() % 4 != 0 {
        bin.push(0);
    }

    let n_verts = pos32.len() / 3;
    let json = serde_json::json!({
        "asset": {"version": "2.0", "generator": "forma-og-bridge (OpenGeometry kernel lane)"},
        "scene": 0,
        "scenes": [{"nodes": [0]}],
        "nodes": [{"mesh": 0}],
        "meshes": [{"primitives": [{
            "attributes": {"POSITION": 0, "NORMAL": 1},
            "indices": 2,
            "mode": 4
        }]}],
        "accessors": [
            {"bufferView": 0, "componentType": 5126, "count": n_verts, "type": "VEC3",
             "min": [min[0], min[1], min[2]], "max": [max[0], max[1], max[2]]},
            {"bufferView": 1, "componentType": 5126, "count": n_verts, "type": "VEC3"},
            {"bufferView": 2, "componentType": 5125, "count": indices.len(), "type": "SCALAR"}
        ],
        "bufferViews": [
            {"buffer": 0, "byteOffset": pos_off, "byteLength": pos32.len() * 4, "target": 34962},
            {"buffer": 0, "byteOffset": nrm_off, "byteLength": normals.len() * 4, "target": 34962},
            {"buffer": 0, "byteOffset": idx_off, "byteLength": indices.len() * 4, "target": 34963}
        ],
        "buffers": [{"byteLength": bin.len()}]
    });
    let mut json_bytes = serde_json::to_vec(&json).unwrap();
    while json_bytes.len() % 4 != 0 {
        json_bytes.push(b' ');
    }

    let total = 12 + 8 + json_bytes.len() + 8 + bin.len();
    let mut out = Vec::with_capacity(total);
    out.extend_from_slice(b"glTF");
    out.extend_from_slice(&2u32.to_le_bytes());
    out.extend_from_slice(&(total as u32).to_le_bytes());
    out.extend_from_slice(&(json_bytes.len() as u32).to_le_bytes());
    out.extend_from_slice(b"JSON");
    out.extend_from_slice(&json_bytes);
    out.extend_from_slice(&(bin.len() as u32).to_le_bytes());
    out.extend_from_slice(b"BIN\0");
    out.extend_from_slice(&bin);
    out
}

fn cast_slice<T: Copy>(v: &[T]) -> &[u8] {
    unsafe { std::slice::from_raw_parts(v.as_ptr() as *const u8, std::mem::size_of_val(v)) }
}

fn main() {
    let mut input = String::new();
    let result = std::io::stdin()
        .read_to_string(&mut input)
        .map_err(|e| format!("read stdin: {e}"))
        .and_then(|_| {
            serde_json::from_str::<Recipe>(&input)
                .map_err(|e| format!("recipe JSON: {e}"))
        })
        .and_then(|recipe| run(&recipe));
    match result {
        Ok(value) => println!("{value}"),
        Err(e) => println!("{}", serde_json::json!({"ok": false, "error": e})),
    }
}
