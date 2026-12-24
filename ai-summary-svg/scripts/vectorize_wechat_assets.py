#!/usr/bin/env python3
"""Replace inline raster images with deterministic pure-vector paths.

The runtime renderer only uses the Python standard library. The vector path
manifest is generated ahead of time by ``build_vector_assets.py`` from the
checked-in PNG/JPEG assets in ``assets/``.
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import re
from pathlib import Path


DEFAULT_MANIFEST = Path(__file__).resolve().parent.parent / "assets" / "wechat-vectors.json"
IMAGE_DATA_RE = re.compile(
    r"""data:image/(?:png|jpe?g);base64,([A-Za-z0-9+/=\s]+)""", re.I
)
IMAGE_TAG_RE = re.compile(r"<image\b[^>]*?(?:/>|></image>)", re.I | re.S)
ATTR_RE = re.compile(r"""([A-Za-z_:][\w:.-]*)="([^"]*)\"""")


def _fmt(value: float, digits: int = 4) -> str:
    text = f"{value:.{digits}f}".rstrip("0").rstrip(".")
    if text.startswith("0."):
        text = text[1:]
    elif text.startswith("-0."):
        text = "-" + text[2:]
    return text or "0"


def load_vector_manifest(path: Path | None = None) -> dict[str, dict]:
    manifest_path = path or DEFAULT_MANIFEST
    if not manifest_path.exists():
        raise FileNotFoundError(
            f"缺少纯矢量素材清单：{manifest_path}；请运行 scripts/build_vector_assets.py"
        )
    records = json.loads(manifest_path.read_text(encoding="utf-8"))
    if not isinstance(records, dict) or not records:
        raise ValueError(f"无效的纯矢量素材清单：{manifest_path}")
    return records


def _image_attrs(tag: str) -> dict[str, str]:
    return {name: value for name, value in ATTR_RE.findall(tag)}


def _alignment(value: str, axis: str, span: float, target: float) -> float:
    options = ("Min", "Mid", "Max")
    token = None
    for option in options:
        if option in value:
            token = option
            break
    token = token or "Mid"
    if token == "Min":
        return 0.0
    if token == "Max":
        return target - span
    return (target - span) / 2


def _vector_group(tag: str, record: dict) -> str:
    attrs = _image_attrs(tag)
    x = float(attrs.get("x", 0) or 0)
    y = float(attrs.get("y", 0) or 0)
    width = float(attrs.get("width", 0) or 0)
    height = float(attrs.get("height", 0) or 0)
    source_width = float(record.get("width") or 1)
    source_height = float(record.get("height") or 1)
    if width <= 0 or height <= 0:
        return ""
    ratio = attrs.get("preserveAspectRatio", "xMidYMid meet")
    if "slice" in ratio:
        scale = max(width / source_width, height / source_height)
    else:
        scale = min(width / source_width, height / source_height)
    scaled_width = source_width * scale
    scaled_height = source_height * scale
    tx = x + _alignment(ratio, "x", scaled_width, width)
    ty = y + _alignment(ratio, "y", scaled_height, height)
    body = record.get("body", "").strip()
    if not body:
        raise ValueError(f"矢量素材 {record.get('name', '?')} 内容为空")
    return (
        f'<g transform="translate({_fmt(tx)} {_fmt(ty)}) '
        f'scale({_fmt(scale, 6)})">{body}</g>'
    )


def vectorize_svg_images(
    svg_text: str,
    manifest: dict[str, dict] | None = None,
    *,
    manifest_path: Path | None = None,
) -> tuple[str, dict]:
    """Replace every embedded raster ``<image>`` with matching vector paths."""

    vectors = manifest if manifest is not None else load_vector_manifest(manifest_path)
    replaced: list[str] = []
    missing: list[str] = []

    def replace(match: re.Match[str]) -> str:
        tag = match.group(0)
        data_match = IMAGE_DATA_RE.search(tag)
        if not data_match:
            missing.append("external-image")
            return tag
        try:
            raw = base64.b64decode(re.sub(r"\s+", "", data_match.group(1)))
        except Exception as error:
            raise ValueError(f"无法解码内嵌图片：{error}") from error
        digest = hashlib.sha256(raw).hexdigest()
        record = vectors.get(digest)
        if not record:
            name = record_name = "unknown"
            preview = re.search(
                r"""data:image/(png|jpe?g);base64,""", tag, re.I
            )
            if preview:
                name = f"{preview.group(1)}:{digest[:12]}"
            missing.append(name)
            return tag
        replaced.append(str(record.get("name") or digest[:12]))
        return _vector_group(tag, record)

    updated = IMAGE_TAG_RE.sub(replace, svg_text)
    if missing:
        raise ValueError(
            "以下内嵌图片不在纯矢量清单中，请先运行 scripts/build_vector_assets.py："
            + ", ".join(sorted(set(missing)))
        )
    report = {
        "replaced_images": len(replaced),
        "unique_assets": len(set(replaced)),
        "assets": sorted(set(replaced)),
        "remaining_images": len(IMAGE_TAG_RE.findall(updated)),
        "bytes_before": len(svg_text.encode("utf-8")),
        "bytes_after": len(updated.encode("utf-8")),
    }
    return updated, report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--manifest", type=Path)
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()
    svg, report = vectorize_svg_images(
        args.input.read_text(encoding="utf-8"), manifest_path=args.manifest
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(svg, encoding="utf-8")
    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(
            json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
        )
    print(json.dumps(report, ensure_ascii=False))


if __name__ == "__main__":
    main()
