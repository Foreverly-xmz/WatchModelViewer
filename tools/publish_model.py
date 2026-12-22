#!/usr/bin/env python3
"""
publish_model.py: turn a Blockbench OBJ export into a watch-ready model and publish it.

Why a custom format?
    SceneKit on watchOS cannot load OBJ, glTF or USDZ files by itself (the Model I/O
    framework that does that on iPhone and Mac does not exist on the watch). So this
    script reads Blockbench's OBJ + MTL + PNG files and writes ONE small JSON file
    ("*.watchmodel.json") that holds the triangles, the texture coordinates and the
    PNG textures. The watch app turns that JSON straight into SceneKit geometry, with
    nearest-neighbor texture filtering so pixel art stays sharp.

    It only uses the Python standard library, so there is nothing to install.

Usage (run from anywhere):
    python3 tools/publish_model.py convert path/to/model.obj  -o out.watchmodel.json
    python3 tools/publish_model.py publish path/to/model.obj  [--name "My Model"] [--no-push]

    "path/to/model.obj" can also be the folder Blockbench exported into.

What "publish" does:
    1. Converts the model.
    2. Copies it into  published/models/<name>-<hash>.watchmodel.json
    3. Rewrites        published/latest.json   (the manifest the watch checks)
    4. git commit + git push of the published/ folder only (skip with --no-push).
"""

from __future__ import annotations

import argparse
import base64
import datetime as _dt
import hashlib
import json
import math
import re
import subprocess
import sys
from pathlib import Path

FORMAT_NAME = "watchmodel"
FORMAT_VERSION = 1
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"

# Rough performance budget for an Apple Watch. Blockbench models are usually a few
# hundred triangles, so these only trigger for unusual models.
WARN_TRIANGLES = 20_000
WARN_TEXTURE_PIXELS = 1024
KEEP_OLD_MODELS = 5  # how many previous model files to keep in published/models

REPO_ROOT = Path(__file__).resolve().parent.parent
PUBLISHED_DIR = REPO_ROOT / "published"


class ConvertError(Exception):
    """A problem with the input files, explained in plain words."""


# --------------------------------------------------------------------------------------
# Reading the Blockbench export
# --------------------------------------------------------------------------------------

def find_obj(path: Path) -> Path:
    """Accept either the .obj file itself or the folder Blockbench exported into."""
    if path.is_file():
        if path.suffix.lower() != ".obj":
            raise ConvertError(
                f"{path.name} is not an .obj file. In Blockbench use "
                "File > Export > Export OBJ Model, then pass the .obj file here.")
        return path
    if path.is_dir():
        objs = sorted(path.glob("*.obj"))
        if len(objs) == 1:
            return objs[0]
        if not objs:
            raise ConvertError(f"No .obj file found in {path}.")
        raise ConvertError(f"Several .obj files in {path}; pass the one you want.")
    raise ConvertError(f"{path} does not exist.")


def read_png_size(data: bytes) -> tuple[int, int]:
    # The PNG header stores width and height as big-endian ints at bytes 16..24.
    return int.from_bytes(data[16:20], "big"), int.from_bytes(data[20:24], "big")


def parse_mtl(mtl_path: Path) -> dict[str, dict]:
    """Return {material name: {"texture": Path|None, "color": [r,g,b,a]}}."""
    materials: dict[str, dict] = {}
    current = None
    for raw in mtl_path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        key, _, rest = line.partition(" ")
        rest = rest.strip()
        if key == "newmtl":
            current = {"texture": None, "color": [1.0, 1.0, 1.0, 1.0]}
            materials[rest] = current
        elif current is None:
            continue
        elif key == "map_Kd":
            # Options like "-s 1 1 1" can come before the file name; the name is last.
            tex = rest.split()[-1] if rest.startswith("-") else rest
            current["texture"] = (mtl_path.parent / tex).resolve()
        elif key == "Kd":
            parts = [float(x) for x in rest.split()[:3]]
            current["color"][:3] = parts
        elif key in ("d", "Tr"):
            value = float(rest.split()[0])
            current["color"][3] = value if key == "d" else 1.0 - value
    return materials


def parse_obj(obj_path: Path):
    """Parse the OBJ into positions/uvs/normals and faces grouped by material."""
    positions: list[tuple[float, float, float]] = []
    uvs: list[tuple[float, float]] = []
    normals: list[tuple[float, float, float]] = []
    faces_by_material: dict[str, list[list[tuple[int, int | None, int | None]]]] = {}
    mtllibs: list[str] = []
    current_material = "default"

    def resolve(index: str, count: int) -> int:
        i = int(index)
        return i - 1 if i > 0 else count + i  # OBJ is 1-based; negative = relative

    for line_no, raw in enumerate(obj_path.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split()
        key = parts[0]
        try:
            if key == "v":
                positions.append((float(parts[1]), float(parts[2]), float(parts[3])))
            elif key == "vt":
                uvs.append((float(parts[1]), float(parts[2]) if len(parts) > 2 else 0.0))
            elif key == "vn":
                normals.append((float(parts[1]), float(parts[2]), float(parts[3])))
            elif key == "usemtl":
                current_material = " ".join(parts[1:])
            elif key == "mtllib":
                mtllibs.append(" ".join(parts[1:]))
            elif key == "f":
                corners = []
                for token in parts[1:]:
                    bits = token.split("/")
                    v = resolve(bits[0], len(positions))
                    t = resolve(bits[1], len(uvs)) if len(bits) > 1 and bits[1] else None
                    n = resolve(bits[2], len(normals)) if len(bits) > 2 and bits[2] else None
                    corners.append((v, t, n))
                if len(corners) >= 3:
                    faces_by_material.setdefault(current_material, []).append(corners)
        except (ValueError, IndexError) as exc:
            raise ConvertError(f"{obj_path.name} line {line_no} could not be read: {raw!r}") from exc

    if not faces_by_material:
        raise ConvertError(f"{obj_path.name} has no faces. Was the model empty when exported?")
    return positions, uvs, normals, faces_by_material, mtllibs


def face_normal(a, b, c):
    ux, uy, uz = (b[i] - a[i] for i in range(3))
    vx, vy, vz = (c[i] - a[i] for i in range(3))
    nx, ny, nz = uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx
    length = math.sqrt(nx * nx + ny * ny + nz * nz) or 1.0
    return (nx / length, ny / length, nz / length)


# --------------------------------------------------------------------------------------
# Conversion
# --------------------------------------------------------------------------------------

def convert(obj_input: Path, name: str | None = None) -> tuple[dict, list[str]]:
    """Return (watch model dict, list of warnings)."""
    warnings: list[str] = []
    obj_path = find_obj(obj_input)
    positions, uvs, normals, faces_by_material, mtllibs = parse_obj(obj_path)

    # Materials come from the .mtl file(s) next to the .obj.
    mtl_materials: dict[str, dict] = {}
    mtl_candidates = [obj_path.parent / m for m in mtllibs] or [obj_path.with_suffix(".mtl")]
    for mtl in mtl_candidates:
        if mtl.exists():
            mtl_materials.update(parse_mtl(mtl))
        else:
            warnings.append(f"Material file {mtl.name} not found; colors will be plain white.")

    out_positions: list[float] = []
    out_normals: list[float] = []
    out_uvs: list[float] = []
    vertex_lookup: dict[tuple, int] = {}
    out_materials: list[dict] = []
    out_parts: list[dict] = []
    triangle_count = 0
    texture_cache: dict[Path, str] = {}

    for material_name, faces in faces_by_material.items():
        info = mtl_materials.get(material_name, {"texture": None, "color": [1, 1, 1, 1]})
        material = {"name": material_name, "color": [round(c, 4) for c in info["color"]]}

        tex_path: Path | None = info["texture"]
        if tex_path is not None:
            if not tex_path.exists():
                warnings.append(f"Texture {tex_path.name} for material '{material_name}' is missing.")
            else:
                data = tex_path.read_bytes()
                if not data.startswith(PNG_SIGNATURE):
                    raise ConvertError(f"{tex_path.name} is not a PNG. Blockbench textures should be PNG files.")
                w, h = read_png_size(data)
                if max(w, h) > WARN_TEXTURE_PIXELS:
                    warnings.append(f"Texture {tex_path.name} is {w}x{h}; large textures use more watch memory.")
                if tex_path not in texture_cache:
                    texture_cache[tex_path] = base64.b64encode(data).decode("ascii")
                material["texturePNG"] = texture_cache[tex_path]
        out_materials.append(material)

        indices: list[int] = []
        for corners in faces:
            # Polygons with more than 3 corners (Blockbench writes quads) are split
            # into a fan of triangles: (0,1,2), (0,2,3), ...
            flat = face_normal(*(positions[c[0]] for c in corners[:3]))
            corner_ids = []
            for v, t, n in corners:
                p = positions[v]
                uv = uvs[t] if t is not None else (0.0, 0.0)
                nrm = normals[n] if n is not None else flat
                # OBJ puts v=0 at the BOTTOM of the image; SceneKit puts it at the TOP.
                key = (p, (uv[0], 1.0 - uv[1]), nrm)
                idx = vertex_lookup.get(key)
                if idx is None:
                    idx = len(vertex_lookup)
                    vertex_lookup[key] = idx
                    out_positions.extend(round(x, 5) for x in p)
                    out_uvs.extend(round(x, 6) for x in key[1])
                    out_normals.extend(round(x, 4) for x in nrm)
                corner_ids.append(idx)
            for i in range(1, len(corner_ids) - 1):
                indices.extend((corner_ids[0], corner_ids[i], corner_ids[i + 1]))
                triangle_count += 1
        out_parts.append({"material": len(out_materials) - 1, "indices": indices})

    if triangle_count > WARN_TRIANGLES:
        warnings.append(f"{triangle_count} triangles is a lot for a watch; it may feel slow.")
    if not uvs and any(m.get("texturePNG") for m in out_materials):
        warnings.append("The model has textures but no texture coordinates (vt lines).")

    model = {
        "format": FORMAT_NAME,
        "formatVersion": FORMAT_VERSION,
        "name": name or obj_path.stem,
        "stats": {"vertices": len(vertex_lookup), "triangles": triangle_count},
        "positions": out_positions,
        "normals": out_normals,
        "uvs": out_uvs,
        "materials": out_materials,
        "parts": out_parts,
    }
    return model, warnings


def model_bytes(model: dict) -> bytes:
    # Compact JSON: no spaces. Keeps downloads small.
    return json.dumps(model, separators=(",", ":")).encode("utf-8")


# --------------------------------------------------------------------------------------
# Publishing
# --------------------------------------------------------------------------------------

def slugify(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-") or "model"


def run_git(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", str(REPO_ROOT), *args], capture_output=True, text=True)


def publish(obj_input: Path, name: str | None, push: bool) -> int:
    model, warnings = convert(obj_input, name)
    for w in warnings:
        print(f"warning: {w}")
    data = model_bytes(model)
    digest = hashlib.sha256(data).hexdigest()

    models_dir = PUBLISHED_DIR / "models"
    models_dir.mkdir(parents=True, exist_ok=True)
    manifest_path = PUBLISHED_DIR / "latest.json"

    # The version is the content hash, so publishing the same model twice is a no-op
    # and the watch will not download it again.
    version = digest[:16]
    if manifest_path.exists():
        old = json.loads(manifest_path.read_text())
        if old.get("version") == version:
            print("This exact model is already published. Nothing to do.")
            return 0

    file_name = f"{slugify(model['name'])}-{version}.watchmodel.json"
    (models_dir / file_name).write_bytes(data)

    manifest = {
        "name": model["name"],
        "version": version,
        "publishedAt": _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        # Relative to latest.json, so the same files work on any host.
        "url": f"models/{file_name}",
        "size": len(data),
        "sha256": digest,
    }
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n")

    # Keep the newest few model files and delete older ones so the repo stays small.
    old_files = sorted(models_dir.glob("*.watchmodel.json"), key=lambda p: p.stat().st_mtime, reverse=True)
    for stale in old_files[KEEP_OLD_MODELS:]:
        stale.unlink()

    print(f"Converted '{model['name']}': {model['stats']['triangles']} triangles, "
          f"{len(data) / 1024:.1f} KB -> published/models/{file_name}")

    if not push:
        print("Skipped upload (--no-push). Run without --no-push to send it to GitHub.")
        return 0

    if run_git("rev-parse", "--is-inside-work-tree").returncode != 0:
        print("error: this folder is not a git repository yet. See README > 'Hosting setup'.")
        return 1
    if not run_git("remote").stdout.strip():
        print("error: no GitHub remote is set. See README > 'Hosting setup'.")
        return 1

    # Only the published/ folder is committed, so half-finished code is never swept in.
    steps = [
        ("add", "--all", "--", "published"),
        ("commit", "-m", f"Publish model: {model['name']} ({version})", "--", "published"),
        ("push",),
    ]
    for step in steps:
        result = run_git(*step)
        if result.returncode != 0:
            print(f"error: git {step[0]} failed:\n{result.stdout}{result.stderr}")
            return 1
    print("Uploaded. Open the app on your watch to see it (GitHub can take up to ~5 minutes).")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Convert and publish Blockbench models for the watch.")
    sub = parser.add_subparsers(dest="command", required=True)

    c = sub.add_parser("convert", help="convert only, write a .watchmodel.json file")
    c.add_argument("input", type=Path, help="Blockbench .obj file or its export folder")
    c.add_argument("-o", "--output", type=Path, help="output file (default: next to the .obj)")
    c.add_argument("--name", help="display name (default: file name)")

    p = sub.add_parser("publish", help="convert, update latest.json and push to GitHub")
    p.add_argument("input", type=Path, help="Blockbench .obj file or its export folder")
    p.add_argument("--name", help="display name (default: file name)")
    p.add_argument("--no-push", action="store_true", help="update files locally but do not git push")

    args = parser.parse_args(argv)
    try:
        if args.command == "convert":
            model, warnings = convert(args.input, args.name)
            for w in warnings:
                print(f"warning: {w}")
            out = args.output or find_obj(args.input).with_suffix(".watchmodel.json")
            out.write_bytes(model_bytes(model))
            print(f"Wrote {out} ({model['stats']['triangles']} triangles)")
            return 0
        return publish(args.input, args.name, push=not args.no_push)
    except ConvertError as exc:
        print(f"error: {exc}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
