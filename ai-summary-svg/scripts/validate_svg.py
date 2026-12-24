#!/usr/bin/env python3
"""Validate generated annual-review SVGs against the WeChat-safe contract."""

from __future__ import annotations

import argparse
import json
import xml.etree.ElementTree as ET
from pathlib import Path


FORBIDDEN_TAGS = {
    "script",
    "style",
    "filter",
    "linearGradient",
    "radialGradient",
    "mask",
    "clipPath",
    "pattern",
}
ALLOWED_ANIMATED_ATTRIBUTES = {
    "opacity",
    "transform",
    "stroke-dashoffset",
    "width",
    "height",
    "y",
}


def local_name(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def validate_svg(path: Path, target_kb: int) -> dict:
    errors = []
    warnings = []
    try:
        root = ET.parse(path).getroot()
    except ET.ParseError as error:
        return {"path": str(path), "ok": False, "errors": [f"XML parse error: {error}"], "warnings": []}

    view_box = root.attrib.get("viewBox", "").split()
    if len(view_box) != 4:
        errors.append("Missing or invalid viewBox")
        width = height = 0
    else:
        width = int(float(view_box[2]))
        height = int(float(view_box[3]))
        if width != 1080:
            errors.append(f"Expected width 1080, got {width}")
        if height % 1920:
            errors.append(f"Height {height} is not divisible by 1920")

    tag_counts = {}
    animate_count = 0
    transform_count = 0
    image_count = 0
    for element in root.iter():
        tag = local_name(element.tag)
        tag_counts[tag] = tag_counts.get(tag, 0) + 1
        if tag in FORBIDDEN_TAGS:
            errors.append(f"Forbidden element <{tag}>")
        if "id" in element.attrib:
            errors.append(f"Element <{tag}> contains a forbidden id attribute")
        for name in element.attrib:
            if name.lower().startswith("on"):
                errors.append(f"Element <{tag}> contains an event attribute {name}")
        if tag == "animate":
            animate_count += 1
            attribute = element.attrib.get("attributeName")
            if attribute not in ALLOWED_ANIMATED_ATTRIBUTES:
                errors.append(f"Forbidden animated attribute: {attribute}")
        if tag == "animateTransform":
            transform_count += 1
        if tag == "image":
            image_count += 1
            href = element.attrib.get("href") or element.attrib.get("{http://www.w3.org/1999/xlink}href", "")
            if not href.startswith("data:image/"):
                errors.append("Image must use an embedded data:image URI")

    errors = sorted(set(errors))
    if path.name.startswith("wechat-") and image_count:
        errors.append(
            f"WeChat vector artifact must not contain <image>; found {image_count}"
        )
        errors = sorted(set(errors))
    size_kb = round(path.stat().st_size / 1024, 1)
    if size_kb > target_kb:
        errors.append(f"SVG size {size_kb} KB exceeds target {target_kb} KB")
    elif size_kb > target_kb * 0.9:
        warnings.append(f"SVG size {size_kb} KB is close to target {target_kb} KB")

    return {
        "path": str(path),
        "ok": not errors,
        "size_kb": size_kb,
        "width": width,
        "height": height,
        "screens": height // 1920 if height else 0,
        "animate_count": animate_count,
        "animate_transform_count": transform_count,
        "image_count": image_count,
        "text_count": tag_counts.get("text", 0),
        "errors": errors,
        "warnings": warnings,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", help="Generated style-library directory or a single SVG")
    parser.add_argument("--target-kb", type=int, default=640)
    args = parser.parse_args()
    root = Path(args.root).resolve()
    if root.is_file():
        paths = [root]
    elif (root / "long.svg").exists():
        paths = [
            path
            for name in (
                "long.svg",
                "timeline-long.svg",
                "static-long.svg",
                "wechat-auto-slideshow.svg",
                "wechat-growing.svg",
                "wechat-grow-canvas.svg",
                "wechat-growing-long.svg",
            )
            if (path := root / name).exists()
        ]
    else:
        paths = (
            sorted(root.glob("*/long.svg"))
            + sorted(root.glob("*/timeline-long.svg"))
            + sorted(root.glob("*/static-long.svg"))
            + sorted(root.glob("*/wechat-auto-slideshow.svg"))
            + sorted(root.glob("*/wechat-growing.svg"))
            + sorted(root.glob("*/wechat-grow-canvas.svg"))
            + sorted(root.glob("*/wechat-growing-long.svg"))
        )
    if not paths:
        raise SystemExit(f"No generated SVG found under {root}")
    reports = [validate_svg(path, args.target_kb) for path in paths]
    print(json.dumps(reports, ensure_ascii=False, indent=2))
    if not all(report["ok"] for report in reports):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
