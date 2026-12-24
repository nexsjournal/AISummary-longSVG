#!/usr/bin/env python3
"""Conservatively simulate WeChat's inline SVG/HTML save-time cleaning."""

from __future__ import annotations

import argparse
import json
import re
import xml.etree.ElementTree as ET
from pathlib import Path


SVG_NS = "http://www.w3.org/2000/svg"
XLINK_NS = "http://www.w3.org/1999/xlink"
ET.register_namespace("", SVG_NS)
ET.register_namespace("xlink", XLINK_NS)

ALLOWED_SVG_TAGS = {
    "svg",
    "g",
    "rect",
    "circle",
    "ellipse",
    "line",
    "polygon",
    "polyline",
    "path",
    "text",
    "tspan",
    "animate",
    "animateTransform",
}
ALLOWED_SVG_ATTRS = {
    "xmlns",
    "xmlns:xlink",
    "viewBox",
    "preserveAspectRatio",
    "overflow",
    "style",
    "width",
    "height",
    "x",
    "y",
    "x1",
    "y1",
    "x2",
    "y2",
    "cx",
    "cy",
    "r",
    "rx",
    "ry",
    "d",
    "points",
    "fill",
    "stroke",
    "stroke-width",
    "stroke-linecap",
    "stroke-linejoin",
    "stroke-dasharray",
    "stroke-dashoffset",
    "opacity",
    "transform",
    "font-family",
    "font-size",
    "font-weight",
    "letter-spacing",
    "text-anchor",
    "attributeName",
    "type",
    "values",
    "keyTimes",
    "keySplines",
    "calcMode",
    "dur",
    "begin",
    "repeatCount",
    "restart",
}
FORBIDDEN_ATTRS = {
    "id",
    "class",
    "href",
    "xlink:href",
    "clip-path",
    "mask",
    "filter",
}
FORBIDDEN_STYLE = re.compile(
    r"position\s*:\s*(?:fixed|absolute|sticky)|display\s*:\s*grid|"
    r"(?:url|var)\s*\(",
    re.I,
)
FORBIDDEN_HTML_TAGS = {
    "script",
    "style",
    "iframe",
    "object",
    "embed",
    "image",
    "foreignobject",
    "clippath",
    "mask",
    "filter",
    "lineargradient",
    "radialgradient",
    "pattern",
}


def _local_name(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def _sanitize_style(style: str) -> tuple[str, int]:
    kept = []
    dropped = 0
    for declaration in style.split(";"):
        item = declaration.strip()
        if not item:
            continue
        if FORBIDDEN_STYLE.search(item) or re.search(
            r"(?:^|:)\s*(?:url|var)\s*\(", item, re.I
        ):
            dropped += 1
            continue
        kept.append(item)
    return ";".join(kept), dropped


def sanitize_wechat_svg(svg_text: str) -> tuple[str, dict]:
    root = ET.fromstring(svg_text)
    dropped_tags: dict[str, int] = {}
    dropped_attrs: dict[str, int] = {}
    stripped_styles = 0
    kept_tags: dict[str, int] = {}
    kept_attrs: dict[str, int] = {}

    def clean(element: ET.Element) -> None:
        nonlocal stripped_styles
        for child in list(element):
            tag = _local_name(child.tag)
            if tag not in ALLOWED_SVG_TAGS:
                dropped_tags[tag] = dropped_tags.get(tag, 0) + 1
                element.remove(child)
                continue
            clean(child)
        attrs_to_remove = []
        for name, value in list(element.attrib.items()):
            tag = _local_name(element.tag)
            allowed = name in ALLOWED_SVG_ATTRS and not name.lower().startswith("on")
            if not allowed:
                attrs_to_remove.append(name)
                dropped_attrs[name] = dropped_attrs.get(name, 0) + 1
                continue
            if name == "style":
                cleaned, dropped = _sanitize_style(value)
                stripped_styles += dropped
                if cleaned != value:
                    element.set(name, cleaned)
            kept_attrs[name] = kept_attrs.get(name, 0) + 1
        for name in attrs_to_remove:
            del element.attrib[name]
        tag = _local_name(element.tag)
        kept_tags[tag] = kept_tags.get(tag, 0) + 1

    clean(root)
    serialized = ET.tostring(root, encoding="unicode")
    report = {
        "kept_tags": kept_tags,
        "kept_attributes": kept_attrs,
        "dropped_tags": dropped_tags,
        "dropped_attributes": dropped_attrs,
        "dropped_style_declarations": stripped_styles,
        "kept_animate": kept_tags.get("animate", 0),
        "kept_animate_transform": kept_tags.get("animateTransform", 0),
        "kept_text": kept_tags.get("text", 0),
        "kept_path": kept_tags.get("path", 0),
    }
    return serialized, report


def _sanitize_html_attrs(raw_attrs: str) -> tuple[str, list[str], int]:
    kept = []
    dropped = []
    stripped_styles = 0
    for match in re.finditer(r'\s+([A-Za-z_:][\w:.-]*)="([^"]*)"', raw_attrs):
        name, value = match.group(1), match.group(2)
        if (
            name.lower() in FORBIDDEN_ATTRS
            or name.lower().startswith("on")
            or name.lower().startswith("data-")
        ):
            dropped.append(name)
            continue
        if name == "style":
            cleaned, count = _sanitize_style(value)
            stripped_styles += count
            value = cleaned
        kept.append(f'{name}="{value}"')
    tail = "/" if raw_attrs.rstrip().endswith("/") else ""
    return (" " + " ".join(kept) if kept else "") + tail, dropped, stripped_styles


def sanitize_wechat_fragment(fragment: str) -> tuple[str, dict]:
    svg_reports = []
    svg_chunks: list[str] = []
    dropped_html_tags: dict[str, int] = {}
    dropped_html_attrs: dict[str, int] = {}
    stripped_styles = 0

    def sanitize_svg_match(match: re.Match[str]) -> str:
        sanitized, report = sanitize_wechat_svg(match.group(0))
        svg_reports.append(report)
        token = f"\x00WXSVG{len(svg_chunks)}\x00"
        svg_chunks.append(sanitized)
        return token

    text = re.sub(
        r"<svg\b[^>]*>.*?</svg>",
        sanitize_svg_match,
        fragment,
        flags=re.S | re.I,
    )

    def drop_block(match: re.Match[str]) -> str:
        tag = match.group(1).lower()
        dropped_html_tags[tag] = dropped_html_tags.get(tag, 0) + 1
        return ""

    text = re.sub(
        r"<(" + "|".join(sorted(FORBIDDEN_HTML_TAGS)) + r")\b[^>]*>.*?</\1\s*>",
        drop_block,
        text,
        flags=re.S | re.I,
    )

    def sanitize_tag(match: re.Match[str]) -> str:
        nonlocal stripped_styles
        closing, tag, raw_attrs = match.group(1), match.group(2), match.group(3)
        if tag.lower() in FORBIDDEN_HTML_TAGS:
            dropped_html_tags[tag.lower()] = (
                dropped_html_tags.get(tag.lower(), 0) + 1
            )
            return ""
        if closing == "</":
            return f"</{tag}>"
        attrs, dropped, count = _sanitize_html_attrs(raw_attrs or "")
        stripped_styles += count
        for name in dropped:
            dropped_html_attrs[name] = dropped_html_attrs.get(name, 0) + 1
        return f"<{tag}{attrs}>"

    text = re.sub(
        r"(</?)([A-Za-z][A-Za-z0-9:_-]*)(\s[^<>]*?)?\s*/?>",
        sanitize_tag,
        text,
    )
    for index, sanitized in enumerate(svg_chunks):
        text = text.replace(f"\x00WXSVG{index}\x00", sanitized)
    report = {
        "svg_count": len(svg_reports),
        "svg_reports": svg_reports,
        "dropped_html_tags": dropped_html_tags,
        "dropped_html_attributes": dropped_html_attrs,
        "dropped_style_declarations": stripped_styles
        + sum(item["dropped_style_declarations"] for item in svg_reports),
        "kept_animate": sum(item["kept_animate"] for item in svg_reports),
        "kept_animate_transform": sum(
            item["kept_animate_transform"] for item in svg_reports
        ),
        "kept_text": sum(item["kept_text"] for item in svg_reports),
        "kept_path": sum(item["kept_path"] for item in svg_reports),
    }
    return text, report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path, help="SVG file or inline-SVG HTML fragment")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()
    source = args.input.read_text(encoding="utf-8")
    if re.match(r"\s*<svg\b", source):
        sanitized, report = sanitize_wechat_svg(source)
    else:
        sanitized, report = sanitize_wechat_fragment(source)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(sanitized, encoding="utf-8")
    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(
            json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
        )
    print(json.dumps(report, ensure_ascii=False))


if __name__ == "__main__":
    main()
