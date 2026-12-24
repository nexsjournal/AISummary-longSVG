#!/usr/bin/env python3
"""Regenerate assets/wechat-vectors.json from the project's raster assets.

This is a maintainer-only tool: normal rendering and validation stay standard
library only. It uses the project's existing Pillow + vtracer development
environment to trace transparent stickers and the two scene images into compact
flat-color paths that survive WeChat's SVG save-time sanitizer.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from pathlib import Path
from tempfile import TemporaryDirectory


ASSET_DIR = Path(__file__).resolve().parent.parent / "assets"
OUTPUT = ASSET_DIR / "wechat-vectors.json"


def _compact_body(svg: str) -> str:
    match = re.search(r"<svg[^>]*>(.*)</svg>", svg, flags=re.S)
    body = match.group(1) if match else svg
    body = re.sub(r"\s+", " ", body).strip()
    body = re.sub(r">\s+<", "><", body)
    return body


def _trace_asset(path: Path, *, max_dim: int = 480, quality: str = "balanced") -> dict:
    try:
        from PIL import Image
        import vtracer
    except ImportError as error:
        raise SystemExit(
            "生成纯矢量素材清单需要开发环境中的 Pillow 与 vtracer："
            f"{error}"
        ) from error

    image = Image.open(path)
    with TemporaryDirectory() as temp:
        temp_dir = Path(temp)
        source = temp_dir / "input.png"
        output = temp_dir / "output.svg"
        if path.suffix.lower() == ".png":
            rgba = image.convert("RGBA")
            if max(rgba.size) > max_dim:
                rgba.thumbnail((max_dim, max_dim), Image.Resampling.LANCZOS)
            flat = Image.new("RGB", rgba.size, (255, 0, 255))
            src = rgba.load()
            dst = flat.load()
            for y in range(rgba.height):
                for x in range(rgba.width):
                    r, g, b, alpha = src[x, y]
                    if alpha >= 110:
                        dst[x, y] = (r, g, b)
            flat.save(source)
            vtracer.convert_image_to_svg_py(
                str(source),
                str(output),
                colormode="color",
                hierarchical="cutout",
                mode="spline",
                filter_speckle=22 if quality == "compact" else 18,
                color_precision=3,
                layer_difference=58 if quality == "compact" else 52,
                corner_threshold=60,
                length_threshold=9.0 if quality == "compact" else 7.5,
                max_iterations=10,
                splice_threshold=45,
                path_precision=0,
            )
            body = _compact_body(output.read_text(encoding="utf-8"))

            def drop_magenta(match: re.Match[str]) -> str:
                fill = re.search(r'fill="#([0-9A-Fa-f]{6})"', match.group(0))
                if not fill:
                    return match.group(0)
                r, g, b = bytes.fromhex(fill.group(1))
                if r >= 235 and g <= 35 and b >= 235:
                    return ""
                return match.group(0)

            body = re.sub(r"<path\b[^>]*/>", drop_magenta, body)
        else:
            rgb = image.convert("RGB")
            scene_limit = max(max_dim, 720)
            if max(rgb.size) > scene_limit:
                rgb.thumbnail((scene_limit, scene_limit), Image.Resampling.LANCZOS)
            rgb.save(source)
            is_cover = path.name == "parasol-cover.jpg"
            vtracer.convert_image_to_svg_py(
                str(source),
                str(output),
                colormode="color",
                hierarchical="cutout",
                mode="spline",
                filter_speckle=26,
                color_precision=4,
                layer_difference=48 if is_cover else 54,
                corner_threshold=60,
                length_threshold=8.5,
                max_iterations=10,
                splice_threshold=45,
                path_precision=0,
            )
            body = _compact_body(output.read_text(encoding="utf-8"))
    width, height = image.size
    if path.suffix.lower() == ".png" and max(image.size) > max_dim:
        scale = max_dim / max(image.size)
        width, height = round(width * scale), round(height * scale)
    elif path.suffix.lower() != ".png" and max(image.size) > max(max_dim, 720):
        scale = max(max_dim, 720) / max(image.size)
        width, height = round(width * scale), round(height * scale)
    return {"name": path.name, "width": width, "height": height, "body": body}


def build_manifest(
    asset_dir: Path = ASSET_DIR,
    output: Path = OUTPUT,
    *,
    quality: str = "balanced",
    max_dim: int = 480,
) -> dict:
    records: dict[str, dict] = {}
    for path in sorted(asset_dir.iterdir()):
        if path.suffix.lower() not in {".png", ".jpg", ".jpeg"}:
            continue
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        records[digest] = _trace_asset(path, max_dim=max_dim, quality=quality)
    output.write_text(
        json.dumps(records, ensure_ascii=False, separators=(",", ":")),
        encoding="utf-8",
    )
    return {
        "assets": len(records),
        "output": str(output),
        "bytes": output.stat().st_size,
        "size_kb": round(output.stat().st_size / 1024, 1),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", type=Path, default=ASSET_DIR)
    parser.add_argument("--output", type=Path, default=OUTPUT)
    parser.add_argument("--quality", choices=["balanced", "compact"], default="balanced")
    parser.add_argument("--max-dim", type=int, default=480)
    args = parser.parse_args()
    report = build_manifest(
        args.assets, args.output, quality=args.quality, max_dim=args.max_dim
    )
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
